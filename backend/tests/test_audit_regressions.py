"""One test for each defect found by the final audit (FINAL_AUDIT.md). Each one failed before its correction."""

from __future__ import annotations

import json
import time

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings
from app.engines.detection.image_engine import analyze_image
from app.engines.detection.text_engine import Pipeline
from app.engines.redaction.image import FILL, encode, redact_pixels
from app.engines.redaction.text import redact_text
from app.engines.verification.image import region_is_flat
from app.models.schemas import BoundingBox, Mode, RedactionRegion, RedactionStyle, TextSpan
from app.models.schemas import Category as C
from app.services.image.loader import load_image
from app.services.jobs import JobManager
from tests.conftest import FONT, Fake, render, to_bytes
from tests.test_text_detection import found as judged


def found(text, **kw):
    return [(category, value) for category, value, _ in judged(text, **kw)]


@pytest.mark.parametrize(("text", "value"), [
    ('auth: { user: "robot", pass: "Walnut!9106" }', "Walnut!9106"),
    ("docker login -u deploy -p Tiger$2667 registry.example.com", "Tiger$2667"),
    ("mysql -u root -pTulip5521 shop", "Tulip5521"),
    ("cu" + "rl -u admin:Tulip5521 https://x.example.com", "Tulip5521"),
    ("backup --password Tulip5521 --verbose", "Tulip5521"),
    ("Authorization: Basic dXNlcjpUdWxpcC01NTIx", "dXNlcjpUdWxpcC01NTIx"),
    ("كلمة المرور: Tulip-5521", "Tulip-5521"),
    ("Sure, password:\nWalnut$9710\nthanks", "Walnut$9710"),
    ("Router admin / password Walnut%2413", "Walnut%2413"),
    ("the password is Walnut$9710.", "Walnut$9710"),
])
def test_passwords_in_code_commands_and_arabic(text, value):
    assert (C.PASSWORD, value) in found(text)


@pytest.mark.parametrize("text", [
    "docker run -p 8080:80 nginx", "tests pass: 12 failed: 3", "pass: the ball", "mysql -u root -p shop",
    "Version 10.2.3.4 is out", '"integrity": "sha512-47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFUabcd=="',
    'password = getpass("Password: ")', "password:\n  valueFrom: vault1", "Password strength improved in 2025",
    "tool --token $TOKEN --password \"$PASSWORD\"",
])
def test_command_rules_stay_quiet(text):
    assert found(text) == []


def test_french_salary_and_column_of_secrets():
    context = Pipeline(ner=False, vision=False)
    assert (C.SALARY, "48 500 €") in found("Salaire brut annuel : 48 500 €", pipeline=context)
    secret = "x7Qm" * 5 + "Z9"
    assert C.API_KEY in {c for c, _ in found(f"Key name   Secret\nbackup     {secret}", pipeline=context)}


def test_identity_number_in_a_sentence():
    assert (C.ID_NUMBER, "12BF34567") in found("My passport number is 12BF34567 and it expires soon")
    assert found("A passport number is required to travel") == []


def test_iban_digits_are_not_a_card():
    iban = "ES59 9330 6728 8533 7194 1236"  # its last 16 digits pass the Luhn check
    assert found(f"Account {iban}") == [(C.IBAN, iban)]


def test_list_of_tokens_stays_separate_and_fast():
    tokens = [Fake.GITHUB[:-5] + f"{i:05d}" for i in range(4000)]
    t0 = time.perf_counter()
    assert len(found("\n".join(tokens))) == len(tokens)  # they were merged into a few blocks, in 264 seconds
    assert time.perf_counter() - t0 < 15


def test_many_passwords_and_open_key_blocks_are_fast():
    t0 = time.perf_counter()
    assert len(found("\n".join(f"password: Tulip-{i:05d}" for i in range(6000)))) == 6000
    assert found("-----BEGIN PRIVATE KEY\n" * 6000)
    assert time.perf_counter() - t0 < 15


def test_placeholder_of_an_already_protected_text_is_not_reused():
    text = "[PERSON_001] wrote. Sarah Martin asked again."
    start = text.index("Sarah")
    out, counts = redact_text(text, [TextSpan(start=start, end=start + 12, category=C.PERSON_NAME)])
    assert out == "[PERSON_001] wrote. [PERSON_002] asked again."
    assert counts == {"PERSON": 1}


def region(x, y, w, h):
    return RedactionRegion(bounding_box=BoundingBox(x=x, y=y, width=w, height=h), category=C.PASSWORD)


def test_label_check_rejects_original_pixels():
    page = np.asarray(render(["password Tulip-5521 and more text"], width=500))
    whole = region(20, 15, 400, 34)
    labelled = redact_pixels(page, [whole], RedactionStyle.LABEL, 0)
    for fmt in ("png", "jpeg", "webp"):
        assert region_is_flat(load_image(encode(labelled, fmt)).pixels, whole, True), fmt
    half = redact_pixels(page, [region(20, 15, 250, 34)], RedactionStyle.LABEL, 0)
    assert not region_is_flat(half, whole, True)


def test_masks_outside_the_picture_are_handled(client):
    data = to_bytes(render(["hello"]))
    for box in ({"x": -50, "y": -50, "width": 80, "height": 80}, {"x": 99999, "y": 5, "width": 10, "height": 10}):
        regions = [{"bounding_box": box}]
        safe = client.post("/api/v1/images/redact", files={"file": data}, data={"options": json.dumps({"regions": regions})})
        assert safe.status_code == 200
        report = client.post("/api/v1/images/verify", files={"file": safe.content},
                             data={"options": json.dumps({"regions": regions, "mode": "fast"})}).json()
        assert report["checks"][0]["status"] == "pass"


@pytest.mark.models
def test_pale_text_on_transparency_is_found(policy):
    im = Image.new("RGBA", (900, 120), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20, 40), f"GITHUB_TOKEN={Fake.GITHUB}", font=ImageFont.truetype(str(FONT), 22), fill=(240, 240, 240, 255))
    analysis, _ = analyze_image(to_bytes(im), policy, Mode.FAST)
    assert [d.category for d in analysis.detections] == [C.ACCESS_TOKEN]


@pytest.mark.models
@pytest.mark.parametrize("turns", [1, 2, 3])
def test_turned_picture_is_read_and_masked_at_the_right_place(policy, turns):
    upright = np.asarray(render([f"GITHUB_TOKEN={Fake.GITHUB}", "Deploy notes for the week"], size=20, width=900))
    turned = np.rot90(upright, turns)
    analysis, _ = analyze_image(to_bytes(Image.fromarray(turned)), policy, Mode.FAST)
    assert [d.category for d in analysis.detections] == [C.ACCESS_TOKEN]
    masked = redact_pixels(turned, [RedactionRegion(bounding_box=d.bounding_box) for d in analysis.detections], RedactionStyle.OPAQUE, 3)
    back = np.rot90(masked, -turns)
    token = back[22:46, 30 + 12 * 14 : 30 + 12 * 50]  # the characters of the token, in the upright picture
    assert (token == FILL).all(axis=2).mean() > 0.97
    assert (back[60:] == upright[60:]).all()  # the harmless line was not touched


def test_forgotten_video_is_deleted_without_opening_another():
    object.__setattr__(settings, "job_ttl_s", 1)
    try:
        manager = JobManager()
        job_id, source = manager.create()
        source.write_bytes(b"original video")
        manager._jobs[job_id].job.state = "analyzed"
        deadline = time.monotonic() + 8
        while source.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not source.exists()
        manager.shutdown()
    finally:
        object.__setattr__(settings, "job_ttl_s", 1800)


def test_oversized_upload_without_length_gets_the_real_reason(client):
    def endless():
        for _ in range(40):
            yield b"x" * 1_000_000

    r = client.post("/api/v1/images/analyze", content=endless(), headers={"content-type": "multipart/form-data; boundary=zz"})
    assert (r.status_code, r.json()["code"]) == (413, "too_large")


def test_mask_covers_the_first_letter_whatever_the_font():
    """ "DB_PASSWORD=Orchid#4821" is one OCR word: the place of "O" depends on the font."""
    from app.detectors.ocr.base import OcrLine, OcrWord
    from app.detectors.ocr.layout import char_boxes

    text, width = "MWMW_PASSWORD=Orchid#4821", 250.0
    box = (0.0, 0.0, width, 20.0)
    at, boxes = text.index("O", 12), char_boxes(OcrLine(text, box, 0.9, (OcrWord(text, box, 0.9),)))
    assert boxes[at][0] <= at * width / len(text)  # fixed width: a terminal, an editor
    assert boxes[0][0] == 0 and abs(boxes[-1][2] - width) < 0.01  # never larger than the word itself
