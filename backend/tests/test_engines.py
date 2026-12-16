from __future__ import annotations

import logging

import numpy as np
import pytest

from app.core import tempfiles
from app.core.logging import ScrubFilter, describe_exception
from app.detectors.ocr.base import OcrLine, OcrWord
from app.detectors.ocr.layout import document_from_ocr, span_boxes
from app.engines.detection.image_engine import to_box
from app.engines.redaction.image import FILL, redact_pixels
from app.engines.redaction.text import redact_text
from app.engines.risk.score import score
from app.models.schemas import (
    BoundingBox,
    EngineStatus,
    RedactionRegion,
    RedactionStyle,
    RiskItem,
    Severity,
    TextSpan,
)
from app.models.schemas import Category as C
from tests.conftest import Fake


def item(severity, confidence=1.0):
    return RiskItem(severity=severity, confidence=confidence)


class TestRisk:
    def test_zero_means_nothing_left(self):
        assert score([], []).score == 0
        assert score([item(Severity.LOW, 0.1)], []).score >= 1

    def test_monotonic(self):
        one, two = score([item(Severity.MEDIUM)], []).score, score([item(Severity.MEDIUM)] * 2, []).score
        assert 0 < one < two < score([item(Severity.MEDIUM)] * 2 + [item(Severity.HIGH)], []).score <= 100

    def test_critical_dominates(self):
        result = score([item(Severity.CRITICAL, 0.5)], [])
        assert result.level is Severity.CRITICAL and result.critical == 1

    def test_failed_detector_prevents_a_zero(self):
        result = score([], [EngineStatus(name="ocr", status="failed")])
        assert result.score == 40 and result.coverage_penalty == 40 and result.notes

    def test_metadata_counts(self):
        assert score([], [], [Severity.HIGH]).score > 0


class TestGeometry:
    def line(self, text, x, y, w=200, h=20):
        words, cursor = [], x
        for word in text.split(" "):
            ww = w * len(word) / len(text)
            words.append(OcrWord(word, (cursor, y, cursor + ww, y + h), 1))
            cursor += ww + w / len(text)
        return OcrLine(text, (x, y, x + w, y + h), 1, tuple(words))

    def test_rows_and_offsets(self):
        doc = document_from_ocr([self.line("Salary", 300, 12), self.line("Name", 10, 10), self.line("Ana", 10, 50)])
        assert doc.text == "Name   Salary\nAna"
        assert len(doc.char_boxes) == len(doc.text)
        assert all(doc.segment_text(s).strip() for s in doc.segments)

    def test_span_maps_to_the_right_word(self):
        doc = document_from_ocr([self.line("key abcdef", 100, 10, w=100)])
        [(x0, y0, x1, y1)] = span_boxes(doc, 4, 10)
        assert 135 <= x0 <= 145 and x1 == pytest.approx(200) and (y0, y1) == (10, 30)

    def test_box_is_rounded_outwards_and_clipped(self):
        assert to_box((1.6, 2.2, 9.1, 9.9), 100, 100).model_dump() == {"x": 1, "y": 2, "width": 9, "height": 8}
        b = to_box((-5, -5, 500, 500), 100, 50)
        assert (b.x, b.y, b.width, b.height) == (0, 0, 100, 50)
        assert to_box((200, 200, 210, 210), 100, 100).width >= 1


class TestRedactPixels:
    noise = np.random.default_rng(1).integers(0, 255, (100, 200, 3), dtype=np.uint8)
    region = RedactionRegion(bounding_box=BoundingBox(x=50, y=20, width=60, height=30))

    def test_opaque_overwrites_region_only(self):
        out = redact_pixels(self.noise, [self.region], RedactionStyle.OPAQUE, 2)
        assert (out[18:52, 48:112] == FILL).all()
        outside = np.ones((100, 200), bool)
        outside[18:52, 48:112] = False
        assert (out[outside] == self.noise[outside]).all()

    def test_source_is_not_modified(self):
        before = self.noise.copy()
        redact_pixels(self.noise, [self.region], RedactionStyle.LABEL, 2)
        assert (before == self.noise).all()

    @pytest.mark.parametrize("style", list(RedactionStyle))
    def test_every_style_changes_pixels_and_survives_edges(self, style):
        edge = RedactionRegion(bounding_box=BoundingBox(x=190, y=95, width=500, height=500))
        outside = RedactionRegion(bounding_box=BoundingBox(x=900, y=900, width=5, height=5))
        out = redact_pixels(self.noise, [self.region, edge, outside], style, 0)
        assert out.shape == self.noise.shape
        changed = (out[20:50, 50:110] != self.noise[20:50, 50:110]).mean()
        assert changed > 0.9


class TestRedactText:
    def test_consistent_pseudonyms(self):
        text = "Ana Diaz wrote to Leo Park. Ana  Diaz agreed."
        spans = [TextSpan(start=0, end=8, category=C.PERSON_NAME), TextSpan(start=18, end=26, category=C.PERSON_NAME),
                 TextSpan(start=28, end=37, category=C.PERSON_NAME)]
        out, counts = redact_text(text, spans)
        assert out == "[PERSON_001] wrote to [PERSON_002]. [PERSON_001] agreed." and counts == {"PERSON": 2}

    def test_overlapping_spans_leave_nothing(self):
        out, _ = redact_text("abcdefghij", [TextSpan(start=0, end=6, category=C.PASSWORD),
                                            TextSpan(start=4, end=9, category=C.EMAIL)])
        assert out.endswith("j") and not any(ch in out for ch in "abcdefghi")

    def test_out_of_range(self):
        with pytest.raises(Exception, match="outside"):
            redact_text("abc", [TextSpan(start=0, end=9, category=C.EMAIL)])


class TestPrivacyOfInternals:
    def test_log_filter_scrubs_values(self):
        for secret in (Fake.GITHUB, Fake.IBAN, Fake.CARD, "lea.b@example.org", Fake.OPENAI):
            record = logging.LogRecord("x", 20, "f", 1, "value %s end", (secret,), None)
            ScrubFilter().filter(record)
            assert secret not in record.getMessage() and "scrubbed" in record.getMessage()

    def test_exception_description_has_no_message(self):
        try:
            raise ValueError(Fake.PASSWORD)
        except ValueError as exc:
            assert Fake.PASSWORD not in describe_exception(exc) and "ValueError" in describe_exception(exc)

    def test_workspace_lifecycle_and_traversal(self):
        job, folder = tempfiles.new_workspace()
        (folder / "a.bin").write_bytes(b"x")
        with pytest.raises(ValueError, match="invalid"):
            tempfiles.remove_workspace("../../etc")
        tempfiles.purge_all()
        assert not folder.exists()
        assert tempfiles.remove_workspace(job)

    def test_llm_url_must_be_local(self, monkeypatch):
        from app.core.config import Settings

        monkeypatch.setenv("PM_OLLAMA_URL", "http://ollama.example.com:11434")
        with pytest.raises(ValueError, match="loopback"):
            Settings()
