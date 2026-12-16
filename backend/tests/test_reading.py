"""Arabic reading, and the reasons not to trust an empty result."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.detectors.document import document_from_text
from app.detectors.ocr.arabic import arabic_reader
from app.detectors.ocr.base import OcrLine
from app.engines.detection.image_engine import analyze_image
from app.engines.detection.reading import describe, limits
from app.engines.detection.text_engine import Pipeline, detect_text, mask_pattern
from app.engines.risk.score import score
from app.models.schemas import Category as C
from app.models.schemas import DetectionOptions, EngineStatus, Mode
from tests.conftest import needs_models, render, to_bytes

NOTE = Path(__file__).parent / "data/arabic_note.png"  # synthetic text, drawn by a browser
OK = [EngineStatus(name="ocr", status="ok", duration_ms=1)]


def line(text: str, confidence: float = 0.98) -> OcrLine:
    return OcrLine(text, (0, 0, 100, 20), confidence, ())


@pytest.mark.parametrize(("lines", "engines", "expected"), [
    ([line("Weekly build finished")], OK, []),
    ([], OK, ["no_text"]),
    ([line("", 0.2)] * 4, OK, ["unsupported_language"]),
    ([line("Отчёт за неделю")], OK, ["unsupported_language"]),
    ([line("Wcekiy bu1ld", 0.5)], OK, ["low_confidence"]),
    ([line("Weekly build")] * 3 + [line("", 0.2)] * 2, OK, ["incomplete"]),
    ([line("Weekly build")], [EngineStatus(name="ner", status="failed", duration_ms=1)], ["incomplete"]),
    ([line("Weekly build")], [EngineStatus(name="faces", status="unavailable", duration_ms=1)], ["detector_unavailable"]),
])
def test_limits(lines, engines, expected):
    assert limits(lines, engines) == expected


def test_an_unread_picture_is_not_scored_as_clean():
    assert score([], OK).score == 0
    assert score([], OK, limits=["low_confidence"]).score > 0
    assert score([], OK, limits=["unsupported_language"]).notes


def test_reading_holds_no_text():
    assert "secret" not in describe([line("secret words"), line("كلمة")]).model_dump_json()
    assert describe([line("secret words"), line("كلمة")]).scripts == ["latin", "arabic"]


def test_options_are_added_to_the_policy(policy):
    extended = policy.extended(DetectionOptions(keywords=["Bluebird"], labels=["Badge no"], identifiers=["EMP-####"]))
    text = "Project Bluebird\nBadge no : Q-77\nEMP-0042 EMP-00421"
    judged, _ = detect_text(document_from_text(text), extended, Pipeline.for_mode(Mode.FAST), [])
    found = {text[j.span.start : j.span.end]: j.span.category for j in judged}
    assert found["Bluebird"] is C.CUSTOM_KEYWORD and found["Q-77"] is C.CUSTOM_KEYWORD and found["EMP-0042"] is C.REFERENCE
    assert "EMP-00421" not in found
    assert not policy.keywords and not policy.identifiers


@pytest.mark.parametrize("mask", ["EMP", "ab", " ####", "#" * 41])
def test_bad_masks_are_refused(mask):
    with pytest.raises(ValidationError):
        DetectionOptions(identifiers=[mask])


def test_mask_is_not_a_regular_expression():
    assert "\\(" in mask_pattern("(#+)") and "\\+" in mask_pattern("(#+)")


@needs_models
def test_options_reach_the_stream(client: TestClient):
    data = to_bytes(render(["Dossier ZX-4417 du client"]))
    body = {"options": json.dumps({"identifiers": ["ZX-####"], "script": "latin"})}
    lines = client.post("/api/v1/images/analyze/stream", files={"file": ("a.png", data)}, data=body).text.splitlines()
    result = json.loads(lines[-1])["result"]
    assert [d["entity"] for d in result["detections"]] == ["Your identifier"]
    assert "ZX-4417" not in lines[-1]
    bad = client.post("/api/v1/images/analyze", files={"file": ("a.png", data)}, data={"options": '{"script":"klingon"}'})
    assert bad.status_code == 422


@needs_models
def test_the_reported_notepad_window(policy):
    """Two labelled passwords and a key, in letters only: nothing was found by version 0.1.0."""
    analysis, _ = analyze_image(NOTE.with_name("notepad_note.png").read_bytes(), policy, Mode.FAST)
    assert sorted(d.category for d in analysis.detections) == [C.API_KEY, C.PASSWORD, C.PASSWORD]


@needs_models
@pytest.mark.skipif(not arabic_reader.available(), reason="the Arabic model is a separate download")
def test_arabic_screenshot(policy, no_network):
    analysis, doc = analyze_image(NOTE.read_bytes(), policy, Mode.FAST)
    values = {d.entity for d in analysis.detections}
    assert {"Password", "Tunisian identity card (CIN)"} <= values, values
    assert "Jasmin#77" in doc.text and "09612345" in doc.text and "الوطنية" in doc.text
    assert "arabic" in analysis.reading.scripts and analysis.limits in ([], ["detector_unavailable"])
    assert all(d.bounding_box.y < 225 for d in analysis.detections)
    latin, _ = analyze_image(NOTE.read_bytes(), policy, Mode.FAST, options=DetectionOptions(script="latin"))
    assert "arabic" not in latin.reading.scripts and latin.limits  # it says that it could not read the picture
