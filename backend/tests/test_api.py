from __future__ import annotations

import json
import logging
from unittest.mock import ANY

import pytest

from app.core.config import settings
from tests.conftest import Fake, needs_models, render, to_bytes

API = "/api/v1"


def upload(data, name="shot.png"):
    return {"file": (name, data, "image/png")}


class TestLocalGuard:
    def test_token_required(self, client):
        assert client.get(f"{API}/policies", headers={"x-pm-token": "wrong"}).status_code == 403
        assert client.get(f"{API}/policies").status_code == 200

    @pytest.mark.parametrize("headers", [
        {"origin": "https://evil.example"}, {"origin": "null"}, {"host": "evil.example:8765"},
        {"origin": "http://localhost:9999"}, {"sec-fetch-site": "cross-site"},
    ])
    def test_cross_site_is_refused(self, client, headers):
        for path in ("session", "policies", "stats"):
            assert client.get(f"{API}/{path}", headers=headers).status_code == 403

    def test_same_origin_and_headers(self, client):
        r = client.get(f"{API}/health", headers={"origin": "http://127.0.0.1:8765"})
        assert r.status_code == 200 and "access-control-allow-origin" not in r.headers
        assert "default-src 'self'" in r.headers["content-security-policy"] and r.headers["cache-control"] == "no-store"

    def test_websocket_needs_token_and_origin(self, client):
        from starlette.websockets import WebSocketDisconnect

        url = "ws://127.0.0.1:8765/api/v1/live"
        with client.websocket_connect(url) as ws:  # the handshake itself is accepted: the token decides
            ws.send_json({"token": "wrong"})
            with pytest.raises(WebSocketDisconnect):
                ws.receive_json()
        with (pytest.raises(WebSocketDisconnect),
              client.websocket_connect(url, headers={"origin": "https://evil.example"}) as ws):
            ws.receive_json()


class TestErrors:
    def test_validation_error_does_not_echo_input(self, client):
        r = client.post(f"{API}/text/analyze", json={"text": {"a": Fake.PASSWORD}})
        assert r.status_code == 422 and Fake.PASSWORD not in r.text and "text" in r.json()["message"]

    def test_bad_files(self, client):
        assert client.post(f"{API}/images/analyze", files=upload(b"")).status_code == 422
        assert client.post(f"{API}/images/analyze", files=upload(b"MZ fake")).status_code == 415
        assert client.post(f"{API}/images/analyze", files=upload(b"x" * (settings.max_image_bytes + 3_000_000))).status_code == 413
        assert client.post(f"{API}/images/redact", files=upload(b"x"), data={"options": "{bad"}).status_code == 422
        assert client.post(f"{API}/videos/analyze", content=b"definitely not a video").status_code == 415
        assert client.post(f"{API}/videos/analyze", content=b"").status_code == 422

    def test_unknown_resources(self, client):
        assert client.get(f"{API}/jobs/{'0' * 32}").status_code == 404
        assert client.get(f"{API}/jobs/..%2F..%2Fetc").status_code == 404
        r = client.post(f"{API}/text/analyze", json={"text": "a", "policy_id": "nope"})
        assert r.status_code == 404 and r.json()["code"] == "not_found"

    def test_text_limit(self, client):
        assert client.post(f"{API}/text/analyze", json={"text": "a" * (settings.max_text_chars + 1)}).status_code == 413


class TestPolicies:
    def test_lifecycle(self, client):
        body = {"id": "acme", "name": "Acme", "keywords": ["Bluebird"], "severities": {"EMAIL": "HIGH"}}
        assert client.post(f"{API}/policies", json=body).status_code == 200
        r = client.post(f"{API}/text/analyze", json={"text": "Bluebird launch", "policy_id": "acme", "mode": "fast"})
        assert r.json()["detections"][0]["category"] == "CUSTOM_KEYWORD"
        assert client.delete(f"{API}/policies/acme").status_code == 204
        assert client.delete(f"{API}/policies/acme").status_code == 404

    def test_builtin_is_protected_and_fields_are_checked(self, client):
        assert client.post(f"{API}/policies", json={"id": "default", "name": "x"}).status_code == 409
        assert client.delete(f"{API}/policies/developer").status_code == 409
        for bad in ({"id": "../x", "name": "x"}, {"id": "a", "name": "x", "evil": 1}, {"id": "a", "name": "x", "severities": {"EMAIL": "MAX"}}):
            assert client.post(f"{API}/policies", json=bad).status_code == 422


@needs_models
@pytest.mark.models
class TestFlows:
    TEXT = f"Client: Sarah Martin\nIBAN: {Fake.IBAN}\nAPI Key: {Fake.STRIPE}\nSarah Martin agreed."

    def test_text_firewall(self, client):
        a = client.post(f"{API}/text/analyze", json={"text": self.TEXT}).json()
        spans = [{k: d[k] for k in ("start", "end", "category")} for d in a["detections"]]
        r = client.post(f"{API}/text/redact", json={"text": self.TEXT, "spans": spans}).json()
        lines = r["text"].split("\n")
        assert lines[1] == "IBAN: [BANK_ACCOUNT_001]" and lines[2] == "API Key: [SECRET_001]"
        name = lines[0].removeprefix("Client: ")
        assert name in ("[PERSON_001]", "[CLIENT_001]") and lines[3] == f"{name} agreed."
        assert r["residual"] == [] and r["risk"]["score"] == 0

    def test_image_flow_with_special_file_name(self, client, caplog):
        data = to_bytes(render([f"GITHUB_TOKEN={Fake.GITHUB}", f"IBAN {Fake.IBAN}"]))
        with caplog.at_level(logging.DEBUG):
            with client.stream("POST", f"{API}/images/analyze/stream", files=upload(data, "é ../; rm -rf $(x).png")) as r:
                events = [json.loads(line) for line in r.iter_lines()]
            kinds = [e["type"] for e in events]
            assert kinds[-1] == "result" and "text_regions" in kinds and kinds.count("error") == 0
            result = events[-1]["result"]
            regions = [{"bounding_box": d["bounding_box"], "category": d["category"]} for d in result["detections"]]
            out = client.post(f"{API}/images/redact", files=upload(data), data={"options": json.dumps({"regions": regions})})
            assert out.headers["content-type"] == "image/png"
            report = client.post(f"{API}/images/verify", files=upload(out.content),
                                 data={"options": json.dumps({"regions": regions})}).json()
        assert all(c["status"] == "pass" for c in report["checks"])
        assert Fake.GITHUB not in caplog.text and Fake.IBAN not in caplog.text

    def test_stream_reports_errors(self, client):
        with client.stream("POST", f"{API}/images/analyze/stream", files=upload(b"broken")) as r:
            assert json.loads(list(r.iter_lines())[-1])["code"] == "unsupported_file"

    def test_extract_text(self, client):
        r = client.post(f"{API}/images/extract-text", files=upload(to_bytes(render(["Quarterly summary"]))))
        assert r.json() == {"text": "Quarterly summary", "lines": 1, "items": ANY}

    def test_stats_hold_no_value(self, client):
        client.post(f"{API}/text/analyze", json={"text": self.TEXT})
        body = client.get(f"{API}/stats")
        assert body.json()["by_category"]["IBAN"] >= 1
        raw = (settings.data_dir / "privacy_mirror.sqlite3").read_bytes()
        for secret in (b"Sarah", Fake.IBAN.encode(), Fake.STRIPE.encode()):
            assert secret not in raw and secret not in body.content
        assert client.delete(f"{API}/stats").status_code == 204
        assert client.get(f"{API}/stats").json()["analyses"] == 0


def test_risk_endpoint(client):
    r = client.post(f"{API}/risk", json={"remaining": [{"severity": "CRITICAL", "confidence": 1}]}).json()
    assert r["score"] == 65 and r["level"] == "CRITICAL"


def test_capabilities(client):
    body = client.get(f"{API}/capabilities").json()
    assert {"ocr", "ner", "faces", "llm", "video"} <= {c["name"] for c in body["capabilities"]}
