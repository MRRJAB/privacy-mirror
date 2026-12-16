"""Real OCR, NER, face and code models on synthetic pictures. Nothing is mocked unless a failure is simulated."""

from __future__ import annotations

import io
import struct
import zlib

import numpy as np
import pytest
import zxingcpp
from PIL import Image, PngImagePlugin

from app.core.cancel import CancelToken
from app.core.errors import AnalysisTimeout, Cancelled, InvalidFile, TooLarge, UnsupportedFile
from app.engines.detection import image_engine
from app.engines.detection.image_engine import analyze_image
from app.engines.redaction.image import FILL, encode, redact_pixels
from app.engines.verification.image import TOLERANCE, verify_image
from app.models.schemas import Category as C
from app.models.schemas import Mode, RedactionRegion, RedactionStyle, VerificationRequest
from app.services.image.loader import load_image
from app.services.metadata.inspect import inspect
from tests.conftest import Fake, needs_models, render, synthetic_face, to_bytes

pytestmark = [pytest.mark.models, needs_models]

LINES = [f"DATABASE_URL={Fake.DB}", f"GITHUB_TOKEN={Fake.GITHUB}", f"IBAN {Fake.IBAN}", "Reviewed by Sarah Martin",
         "Weekly build finished in 42 seconds"]


def protect(data, analysis, style=RedactionStyle.OPAQUE, fmt="png"):
    regions = [RedactionRegion(bounding_box=d.bounding_box, category=d.category) for d in analysis.detections]
    return encode(redact_pixels(load_image(data).pixels, regions, style, 3), fmt), regions


@pytest.mark.parametrize(("fg", "bg", "size"), [("#111827", "#ffffff", 18), ("#c9d1d9", "#0d1117", 16), ("#111827", "#ffffff", 11)])
def test_detect_protect_verify(policy, no_network, fg, bg, size):
    data = to_bytes(render(LINES, fg=fg, bg=bg, size=size))
    analysis, _ = analyze_image(data, policy, Mode.INTELLIGENT)
    assert {C.CONNECTION_STRING, C.ACCESS_TOKEN, C.IBAN, C.PERSON_NAME} <= {d.category for d in analysis.detections}
    assert all(d.bounding_box.y < 180 for d in analysis.detections), "the harmless last line must stay visible"
    output, regions = protect(data, analysis)
    report = verify_image(output, VerificationRequest(regions=regions), policy)
    assert [c.status for c in report.checks] == ["pass"] * 4, report.checks
    assert report.risk.score == 0


@pytest.mark.parametrize("fmt", ["png", "jpeg", "webp"])
def test_original_pixels_are_gone(policy, fmt):
    data = to_bytes(render(LINES))
    analysis, _ = analyze_image(data, policy, Mode.FAST)
    output, regions = protect(data, analysis, fmt=fmt)
    pixels = load_image(output).pixels
    for r in regions:
        b = r.bounding_box
        roi = pixels[b.y : b.y + b.height, b.x : b.x + b.width].astype(int)
        assert np.abs(roi - np.array(FILL)).max() <= TOLERANCE  # the mask colour, up to lossy rounding
    assert inspect(output) == []

    # Stronger: the file does not depend at all on what the masks hide. Other content gives the same bytes.
    other = load_image(data).pixels.copy()
    for r in regions:
        b = r.bounding_box
        other[b.y : b.y + b.height, b.x : b.x + b.width] = np.random.default_rng(1).integers(0, 256, (b.height, b.width, 3))
    assert encode(redact_pixels(other, regions, RedactionStyle.OPAQUE, 3), fmt) == output


def test_verification_reports_an_unmasked_secret(policy):
    data = to_bytes(render(LINES))
    analysis, _ = analyze_image(data, policy, Mode.FAST)
    regions = [RedactionRegion(bounding_box=d.bounding_box) for d in analysis.detections]
    status = {c.name: c.status for c in verify_image(data, VerificationRequest(regions=regions), policy).checks}
    assert status["masked_regions"] == "fail" and status["readable_content"] == "warn"


def test_blur_is_never_reported_as_safe(policy):
    data = to_bytes(render(LINES))
    analysis, _ = analyze_image(data, policy, Mode.FAST)
    output, regions = protect(data, analysis, RedactionStyle.BLUR)
    report = verify_image(output, VerificationRequest(regions=regions, style=RedactionStyle.BLUR), policy)
    assert report.checks[0].status == "warn"


def test_coordinates_follow_resolution_and_rotation(policy):
    base = render([f"token {Fake.GITHUB}"], size=20)
    reference = None
    for factor in (1.0, 1.5, 2.0):
        im = base.resize((round(base.width * factor), round(base.height * factor)), Image.Resampling.LANCZOS)
        [d] = analyze_image(to_bytes(im), policy, Mode.FAST)[0].detections
        box = np.array([d.bounding_box.x, d.bounding_box.y, d.bounding_box.width, d.bounding_box.height]) / factor
        reference = box if reference is None else reference
        assert np.abs(box - reference).max() < 10
    # Phone pictures are stored sideways with an EXIF flag: boxes must refer to the upright picture.
    exif = Image.Exif()
    exif[0x0112] = 6
    sideways = base.transpose(Image.Transpose.ROTATE_90)
    analysis, _ = analyze_image(to_bytes(sideways, "JPEG", quality=95, exif=exif), policy, Mode.FAST)
    [d] = analysis.detections
    assert (analysis.width, analysis.height) == base.size
    assert abs(d.bounding_box.x - reference[0]) < 10


def test_slightly_tilted_screenshot(policy):
    im = render([f"GITHUB_TOKEN={Fake.GITHUB}", f"IBAN {Fake.IBAN}"], size=20).rotate(3, expand=True, fillcolor="#fff")
    data = to_bytes(im)
    analysis, _ = analyze_image(data, policy, Mode.FAST)
    assert {d.category for d in analysis.detections} == {C.ACCESS_TOKEN, C.IBAN}
    output, regions = protect(data, analysis)
    assert not verify_image(output, VerificationRequest(regions=regions, mode=Mode.FAST), policy).residual


def test_face_and_codes(policy):
    canvas = Image.new("RGB", (1100, 500), "#f1f5f9")
    canvas.paste(synthetic_face(), (40, 60))
    code = zxingcpp.create_barcode("WIFI:T:WPA;S:home;P:" + Fake.PASSWORD + ";;", zxingcpp.BarcodeFormat.QRCode)
    qr = Image.fromarray(np.array(zxingcpp.write_barcode_to_image(code, scale=6))).convert("RGB")
    canvas.paste(qr, (560, 120))
    analysis, _ = analyze_image(to_bytes(canvas), policy, Mode.INTELLIGENT)
    by = {d.category: d for d in analysis.detections}
    assert C.FACE in by and by[C.FACE].bounding_box.x < 400
    assert by[C.QR_CODE].severity == "CRITICAL" and Fake.PASSWORD not in analysis.model_dump_json()


def test_no_finding_on_harmless_picture(policy):
    data = to_bytes(render(["Weather forecast for the weekend", "Sunny, 24 degrees, light wind", "Open settings"]))
    analysis, _ = analyze_image(data, policy, Mode.INTELLIGENT)
    assert analysis.detections == [] and analysis.risk.score == 0


def test_report_never_contains_values(policy):
    dump = analyze_image(to_bytes(render(LINES)), policy, Mode.INTELLIGENT)[0].model_dump_json()
    for value in (Fake.DB, Fake.GITHUB, Fake.IBAN, "Sarah", "Tr0ub4dor"):
        assert value not in dump


# --- failures -------------------------------------------------------------------------------------------------------
def test_ocr_failure_is_visible(policy, monkeypatch):
    class Broken:
        def read(self, image):
            raise RuntimeError(Fake.PASSWORD)

    monkeypatch.setattr(image_engine, "ocr_engine", Broken())
    analysis, _ = analyze_image(to_bytes(render(LINES)), policy, Mode.FAST)
    ocr = next(e for e in analysis.engines if e.name == "ocr")
    assert ocr.status == "failed" and analysis.risk.score >= 40 and Fake.PASSWORD not in analysis.model_dump_json()


def test_missing_models_degrade_visibly(policy, monkeypatch, tmp_path):
    from app.detectors.pii import ner
    from app.detectors.vision import faces

    monkeypatch.setattr(ner, "available", lambda: False)
    monkeypatch.setattr(ner, "_model", None)
    monkeypatch.setattr(faces, "available", lambda: False)
    analysis, _ = analyze_image(to_bytes(render(LINES)), policy, Mode.INTELLIGENT)
    status = {e.name: e.status for e in analysis.engines}
    assert status["ner"] == status["faces"] == "unavailable"
    assert C.ACCESS_TOKEN in {d.category for d in analysis.detections} and analysis.risk.coverage_penalty == 16


def test_cancel_and_timeout(policy):
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):
        analyze_image(to_bytes(render(LINES)), policy, Mode.FAST, token)
    with pytest.raises(AnalysisTimeout):
        analyze_image(to_bytes(render(LINES)), policy, Mode.FAST, CancelToken(0.001))


# --- untrusted files ------------------------------------------------------------------------------------------------
def bomb() -> bytes:
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 60000, 60000, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0" * 1000)) + chunk(b"IEND", b""))


@pytest.mark.parametrize(("data", "error"), [
    (b"", InvalidFile), (b"not an image at all", UnsupportedFile), (bomb(), TooLarge),
    (to_bytes(Image.new("RGB", (4, 4))), InvalidFile), (to_bytes(render(LINES))[:3000], InvalidFile),
    (to_bytes(Image.new("RGB", (50, 50)), "GIF"), UnsupportedFile), (b"<svg onload=alert(1)>", UnsupportedFile),
])
def test_bad_files_are_refused(data, error):
    with pytest.raises(error):
        load_image(data)


def test_colour_hidden_under_transparency_is_destroyed():
    im = Image.new("RGBA", (60, 60), (200, 10, 10, 0))  # invisible red
    assert (load_image(to_bytes(im)).pixels == 255).all()


# --- metadata -------------------------------------------------------------------------------------------------------
def jpeg_with_everything() -> bytes:
    exif = Image.Exif()
    exif[0x010F], exif[0x0110], exif[0x013B] = "PhoneMaker", "Model X", "Ana Diaz"
    exif.get_ifd(0x8825).update({1: "N", 2: (48.0, 51.0, 24.0), 3: "E", 4: (2.0, 21.0, 3.0)})
    return to_bytes(Image.new("RGB", (80, 60), "#888"), "JPEG", exif=exif, comment=b"internal note",
                    xmp=b"<x:xmpmeta xmlns:x='adobe:ns:meta/'/>")


def test_metadata_is_listed_without_values_then_removed():
    data = jpeg_with_everything() + b"trailing secret bytes"
    items = inspect(data)
    assert {"GPS", "DEVICE", "AUTHOR", "COMMENT", "XMP", "TRAILING_DATA"} <= {i.category for i in items}
    assert "Ana Diaz" not in str(items) and "internal note" not in str(items)
    for fmt in ("png", "jpeg", "webp"):
        clean = encode(load_image(data).pixels, fmt)
        assert inspect(clean) == [] and b"Ana Diaz" not in clean and b"trailing secret" not in clean


def test_png_text_and_trailing_data():
    info = PngImagePlugin.PngInfo()
    info.add_text("Author", "Ana Diaz")
    info.add_text("Software", "Snipper")
    data = to_bytes(Image.new("RGB", (30, 30)), pnginfo=info) + b"old pixels"
    assert {"AUTHOR", "DEVICE", "TRAILING_DATA"} == {i.category for i in inspect(data)}


def test_webp_and_truncated_containers_do_not_crash():
    exif = Image.Exif()
    exif[0x013B] = "Ana"
    data = to_bytes(Image.new("RGB", (30, 30)), "WEBP", exif=exif)
    assert "AUTHOR" in {i.category for i in inspect(data)}
    buffer = io.BytesIO(jpeg_with_everything())
    assert inspect(buffer.getvalue()[:-2])
