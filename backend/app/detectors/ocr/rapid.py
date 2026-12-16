"""RapidOCR adapter (PP-OCR models, ONNX Runtime, CPU). The models ship inside the Python package."""

from __future__ import annotations

import importlib.util
import threading

import cv2
import numpy as np

from app.core.config import settings
from app.detectors.document import Box
from app.detectors.ocr.base import OcrLine, OcrWord

# Text smaller than this many pixels is read again on a 2x enlargement.
SMALL_TEXT_PX = 15
MAX_SIDE = 5000


def _aabb(quad) -> Box:
    pts = np.asarray(quad, dtype=float).reshape(-1, 2)
    return float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max())


class RapidOcrEngine:
    name = "rapidocr"

    def __init__(self) -> None:
        self._engines: dict[bool, object] = {}
        self._lock = threading.Lock()  # one inference at a time: more would only fight for the same cores

    def available(self) -> bool:
        return importlib.util.find_spec("rapidocr") is not None

    def _load(self, strip: bool):
        if strip not in self._engines:
            from rapidocr import RapidOCR

            self._engines[strip] = RapidOCR(
                params={
                    "Global.log_level": "critical",
                    "Global.use_cls": False,
                    "Global.max_side_len": MAX_SIDE,
                    # Small pictures are enlarged to 736 px; strips cut out of a large frame must keep its scale.
                    "Det.limit_side_len": 64 if strip else 736,
                    "EngineConfig.onnxruntime.intra_op_num_threads": settings.ocr_threads,
                    "EngineConfig.onnxruntime.inter_op_num_threads": 1,
                }
            )
        return self._engines[strip]

    def _run(self, image_bgr: np.ndarray, scale: float, strip: bool = False) -> list[OcrLine]:
        result = self._load(strip)(image_bgr, return_word_box=True)
        if result.boxes is None or result.txts is None:
            return []
        words = result.word_results or ()
        lines = []
        for i, (quad, text, score) in enumerate(zip(result.boxes, result.txts, result.scores, strict=True)):
            line_words = tuple(
                OcrWord(str(w[0]), _scale(_aabb(w[2]), scale), float(w[1]))
                for w in (words[i] if i < len(words) else ())
                if w[2] is not None
            )
            lines.append(OcrLine(text, _scale(_aabb(quad), scale), float(score), line_words))
        return lines

    def read_strip(self, image_rgb: np.ndarray) -> list[OcrLine]:
        """Read a horizontal strip of a larger picture at the scale of that picture."""
        with self._lock:
            return self._run(cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR), 1.0, strip=True)

    def read(self, image_rgb: np.ndarray) -> list[OcrLine]:
        bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
        with self._lock:
            lines = self._run(bgr, 1.0)
            h, w = bgr.shape[:2]
            heights = [ln.box[3] - ln.box[1] for ln in lines]
            small = sum(x < SMALL_TEXT_PX for x in heights)
            if max(h, w) * 2 <= MAX_SIDE and (not lines or small >= max(1, 0.2 * len(lines))):
                enlarged = cv2.resize(bgr, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
                second = self._run(enlarged, 0.5)
                # Keep first-pass lines the second pass did not find again: losing text means losing a detection.
                lines = second + [a for a in lines if not any(_covers(b.box, a.box) for b in second)]
        return lines


def _scale(box: Box, k: float) -> Box:
    return box if k == 1.0 else tuple(v * k for v in box)  # type: ignore[return-value]


def _covers(a: Box, b: Box) -> bool:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w > 0 and h > 0 and w * h > 0.5 * max((b[2] - b[0]) * (b[3] - b[1]), 1)
