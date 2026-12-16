"""Screenshot analysis: OCR, text detection, computer vision, fusion, scoring."""

from __future__ import annotations

import math
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.core.cancel import CancelToken
from app.detectors.document import ARABIC, Box, TextDocument
from app.detectors.ocr.base import OcrEngine, OcrLine
from app.detectors.ocr.layout import document_from_ocr, span_boxes
from app.detectors.ocr.rapid import RapidOcrEngine
from app.detectors.vision import codes, faces
from app.engines.detection.fusion import iou, union
from app.engines.detection.reading import describe, limits
from app.engines.detection.text_engine import Pipeline, action_for, detect_text, judge, run_stage
from app.engines.risk.score import score
from app.models.schemas import (
    BoundingBox,
    Category,
    ConfidenceKind,
    Detection,
    DetectionOptions,
    DocumentContext,
    EngineStatus,
    ImageAnalysis,
    Mode,
    Policy,
    RiskItem,
    Severity,
)
from app.services.image.loader import load_image
from app.services.metadata.inspect import inspect

ocr_engine: OcrEngine = RapidOcrEngine()
Progress = Callable[[dict], None]


@dataclass
class PixelAnalysis:
    detections: list[Detection]
    engines: list[EngineStatus]
    context: DocumentContext
    document: TextDocument
    lines: list[OcrLine]


def to_box(box: Box, width: int, height: int, margin: float = 0.0, margin_y: float | None = None) -> BoundingBox:
    """Round outwards and clip: a rounded box must never be smaller than the detected one."""
    margin_y = margin if margin_y is None else margin_y
    x0 = max(0, math.floor(box[0] - margin))
    y0 = max(0, math.floor(box[1] - margin_y))
    x1 = min(width, math.ceil(box[2] + margin))
    y1 = min(height, math.ceil(box[3] + margin_y))
    x0, y0 = min(x0, width - 1), min(y0, height - 1)
    return BoundingBox(x=x0, y=y0, width=max(1, x1 - x0), height=max(1, y1 - y0))


def _turns_needed(lines: list[OcrLine]) -> int:
    """Quarter turns (counter-clockwise) that would put the text upright, guessed from a first reading.

    Upright text is read with a score near 0.99, upside-down text near 0.7. Vertical lines are read after a quarter turn
    by the OCR itself, so their score tells which side is up.
    """
    words = [ln for ln in lines if len(ln.text) >= 4 and not ARABIC.search(ln.text)]
    if not words:
        return 0
    quality = statistics.fmean(ln.score for ln in words)
    tall = sum(ln.box[3] - ln.box[1] > 1.5 * (ln.box[2] - ln.box[0]) for ln in words) > 0.6 * len(words)
    if tall:
        return 1 if quality > 0.85 else 3
    return 2 if quality < 0.8 else 0


def _turned_back(box: Box, turns: int, width: int, height: int) -> Box:
    """Map a box of the picture turned counter-clockwise by `turns` to the original picture (width x height)."""
    x0, y0, x1, y1 = box
    if turns == 1:
        return width - y1, x0, width - y0, x1
    if turns == 2:
        return width - x1, height - y1, width - x0, height - y0
    if turns == 3:
        return y0, height - x1, y1, height - x0
    return box


def _read_upright(pixels: np.ndarray, script: str) -> tuple[list[OcrLine], int]:
    lines = ocr_engine.read(pixels, script)
    turns = _turns_needed(lines)
    if turns:
        again = ocr_engine.read(np.ascontiguousarray(np.rot90(pixels, turns)), script)
        # Keep the second reading only if it is clearly a good one: a blurred picture also has a low score.
        if again and _turns_needed(again) == 0 and statistics.fmean(ln.score for ln in again) > 0.85:
            return again, turns
    return lines, 0


def analyze_pixels(
    pixels: np.ndarray,
    policy: Policy,
    pipeline: Pipeline,
    token: CancelToken | None = None,
    progress: Progress = lambda event: None,
    reader: Callable[[np.ndarray], list[OcrLine]] | None = None,
    script: str = "auto",
) -> PixelAnalysis:
    h, w = pixels.shape[:2]
    engines: list[EngineStatus] = []
    detections: list[Detection] = []

    def stage(name: str, fn, default):
        if token:
            token.check()
        progress({"type": "stage", "stage": name, "status": "running"})
        result = run_stage(name, fn, default, engines)
        progress({"type": "stage", "stage": name, "status": engines[-1].status, "duration_ms": engines[-1].duration_ms})
        return result

    def publish(items: list[Detection]) -> None:
        detections.extend(items)
        progress({"type": "detections", "items": [d.model_dump(mode="json") for d in items]})

    # Video and live frames come from a screen, which is always upright: only pictures are checked for rotation.
    lines, turns = stage("ocr", lambda: (reader(pixels), 0) if reader else _read_upright(pixels, script), ([], 0))
    progress({"type": "text_regions", "boxes": [[round(v) for v in _turned_back(ln.box, turns, w, h)] for ln in lines]})
    doc = document_from_ocr(lines)

    progress({"type": "stage", "stage": "text", "status": "running"})
    judged, context = detect_text(doc, policy, pipeline, engines, token)
    found = []
    for j in judged:
        boxes = span_boxes(doc, j.span.start, j.span.end)
        if not boxes:
            continue
        # OCR boxes are already taller than the glyphs; horizontally, character positions are estimates.
        text_height = min(b[3] - b[1] for b in boxes)
        x0, y0, x1, y1 = union(boxes)
        area = (x0 - 0.18 * text_height, y0 - 0.04 * text_height, x1 + 0.18 * text_height, y1 + 0.04 * text_height)
        found.append(_detection(to_box(_turned_back(area, turns, w, h), w, h), j.span.category, j.span.confidence,
                                j.span.kind, j.severity, j.span.source, j.explanation, j.span.entity))
    publish(found)
    progress({"type": "stage", "stage": "text", "status": "ok"})

    if pipeline.vision:
        def vision_item(box, category, conf, kind, source, why, severity=None):
            severity = severity or judge(category, policy)
            return _detection(to_box(box, w, h, 2), category, conf, kind, severity, source, why)

        face_hits = stage("faces", lambda: faces.detect(pixels), [])
        code_hits = stage("codes", lambda: codes.detect(pixels), [])
        items = [vision_item(b, Category.FACE, min(1.0, s), ConfidenceKind.MODEL, "yunet", "Human face")
                 for b, s in face_hits]
        for hit in code_hits:
            category = Category.QR_CODE if hit.is_qr else Category.BARCODE
            items.append(vision_item(
                hit.box, category, 0.95, ConfidenceKind.PATTERN, "zxing",
                "Machine-readable code that contains a credential or contact card" if hit.sensitive
                else "Machine-readable code: anyone can read its content from the picture",
                Severity.CRITICAL if hit.sensitive else None))
        publish([i for i in items if i.category not in policy.disabled_categories])

    result = _dedupe(detections)
    for n, d in enumerate(result, 1):
        d.id = f"det_{n:03d}"
    return PixelAnalysis(result, engines, context, doc, lines)


def _detection(box, category, confidence, kind, severity, source, why, entity="") -> Detection:
    return Detection(id="pending", category=category, bounding_box=box, confidence=round(confidence, 3),
                     confidence_kind=kind, severity=severity, source=source, explanation=why,
                     recommended_action=action_for(severity), entity=entity)


def _dedupe(items: list[Detection]) -> list[Detection]:
    """Drop exact repeats of one category; most severe first, then reading order."""
    out: list[Detection] = []
    for d in sorted(items, key=lambda d: (-d.severity.rank, d.bounding_box.y, d.bounding_box.x)):
        if not any(o.category is d.category and iou(_xyxy(o.bounding_box), _xyxy(d.bounding_box)) > 0.8 for o in out):
            out.append(d)
    return out


def _xyxy(b: BoundingBox) -> Box:
    return b.x, b.y, b.x + b.width, b.y + b.height


def analyze_image(
    data: bytes, policy: Policy, mode: Mode, token: CancelToken | None = None,
    progress: Progress = lambda event: None, pipeline: Pipeline | None = None, options: DetectionOptions | None = None,
) -> tuple[ImageAnalysis, TextDocument]:
    t0 = time.perf_counter()
    image = load_image(data)
    w, h = image.size
    options = options or DetectionOptions()
    result = analyze_pixels(image.pixels, policy.extended(options), pipeline or Pipeline.for_mode(mode), token, progress, script=options.script)
    metadata = run_stage("metadata", lambda: inspect(data), [], result.engines)
    doubts = limits(result.lines, result.engines)
    risk = score([RiskItem(severity=d.severity, confidence=d.confidence) for d in result.detections], result.engines,
                 [m.severity for m in metadata], doubts)
    if max(w, h) > 5000:
        image.warnings.append("Very large image: text was read on a reduced copy, tiny characters may be missed.")
    return ImageAnalysis(
        width=w, height=h, format=image.format, mode=mode, policy_id=policy.id, detections=result.detections,
        metadata=metadata, engines=result.engines, context=result.context, risk=risk,
        duration_ms=round(1000 * (time.perf_counter() - t0)), warnings=image.warnings, reading=describe(result.lines), limits=doubts,
    ), result.document
