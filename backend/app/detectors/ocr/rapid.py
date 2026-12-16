"""RapidOCR adapter (PP-OCR models, ONNX Runtime, CPU). The models ship inside the Python package."""

from __future__ import annotations

import importlib.util
import itertools
import threading

import cv2
import numpy as np

from app.core.config import settings
from app.detectors.document import Box
from app.detectors.ocr.arabic import arabic_reader, ink_groups
from app.detectors.ocr.base import OcrLine, OcrWord

# Text smaller than this many pixels is read again on a 2x enlargement.
SMALL_TEXT_PX = 15
MAX_SIDE = 5000
PROBES = 8  # doubtful lines tried with the Arabic model before giving up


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

    def _run(self, image_bgr: np.ndarray, scale: float, strip: bool = False, script: str = "auto") -> list[OcrLine]:
        engine = self._load(strip)
        seen: list = []
        engine.run_ocr_steps = lambda img, record: self._steps(engine, img, record, seen)
        result = engine(image_bgr, return_word_box=True)
        words = (result.word_results or ()) if result.boxes is not None else ()
        lines = []
        for i, (quad, text, score) in enumerate(zip(result.boxes, result.txts, result.scores, strict=True) if words else ()):
            line_words = tuple(
                OcrWord(str(w[0]), _scale(_aabb(w[2]), scale), float(w[1]))
                for w in (words[i] if i < len(words) else ())
                if w[2] is not None
            )
            lines.append(OcrLine(text, _scale(_aabb(quad), scale), float(score), line_words))
        return self._complete(engine, lines, seen[0], image_bgr.shape[:2], scale, script) if seen else lines

    @staticmethod
    def _steps(engine, img: np.ndarray, record: dict, seen: list):
        """Same steps as RapidOCR, keeping the lines it would drop because they could not be read."""
        out = type(engine).run_ocr_steps(engine, img, record)
        found, _, read, crops = out
        if found.boxes is not None and read.txts is not None:
            seen.append((np.array(found.boxes), list(read.txts), list(read.scores), list(read.word_results), list(crops), record))
        return out

    def _complete(self, engine, lines: list[OcrLine], raw: tuple, size: tuple[int, int], scale: float, script: str) -> list[OcrLine]:
        """Adds the Arabic lines, then the areas that nobody could read."""
        boxes, texts, scores, columns, crops, record = raw
        from rapidocr.ch_ppocr_rec.typings import TextRecInput
        from rapidocr.utils.process_img import map_boxes_to_original

        quads = map_boxes_to_original(boxes.copy(), record, *size)

        def latin(crop: np.ndarray) -> tuple[str, float]:
            read = engine.text_rec(TextRecInput(img=[np.ascontiguousarray(crop)], return_word_box=False))
            return (read.txts[0], float(read.scores[0])) if read.txts else ("", 0.0)

        def doubtful(i: int) -> bool:
            h, w = crops[i].shape[:2]
            if w < 0.8 * h:
                return False  # a pictogram
            return script == "arabic" or scores[i] < 0.8 or not texts[i].strip() or _hole(columns[i], crops[i])

        found = {}
        if script != "latin" and arabic_reader.available():
            waiting = sorted(filter(doubtful, range(len(texts))), key=lambda i: -crops[i].shape[1])
            for tried, i in enumerate(waiting):
                if script == "auto" and tried >= PROBES and not found:
                    break  # a photograph or a blurred picture: no Arabic here
                line = self._arabic_line(crops[i], _scale(_aabb(quads[i]), scale), latin)
                if line:
                    found[i] = line
        out = [ln for ln in lines if not any(_covers(a.box, ln.box) for a in found.values())] + list(found.values())
        for i, (text, score) in enumerate(zip(texts, scores, strict=True)):
            box = _scale(_aabb(quads[i]), scale)
            h, w = box[3] - box[1], box[2] - box[0]
            if i not in found and (score < 0.5 or not text.strip()) and h >= 8 and w > 1.5 * h and len(ink_groups(crops[i])) > 1:
                out.append(OcrLine("", box, float(score), ()))
        return out

    @staticmethod
    def _arabic_line(crop: np.ndarray, box: Box, latin) -> OcrLine | None:
        words = arabic_reader.read(crop, latin)
        if not words:
            return None
        kx, ky = (box[2] - box[0]) / crop.shape[1], (box[3] - box[1]) / crop.shape[0]
        placed = tuple(OcrWord(w.text, (box[0] + w.box[0] * kx, box[1] + w.box[1] * ky, box[0] + w.box[2] * kx, box[1] + w.box[3] * ky), w.score) for w in words)
        return OcrLine(" ".join(w.text for w in words), box, float(np.mean([w.score for w in words])), placed)

    def read_strip(self, image_rgb: np.ndarray) -> list[OcrLine]:
        """Read a horizontal strip of a larger picture at the scale of that picture."""
        with self._lock:
            return self._run(cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR), 1.0, strip=True)

    def read(self, image_rgb: np.ndarray, script: str = "auto") -> list[OcrLine]:
        bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
        with self._lock:
            lines = self._run(bgr, 1.0, script=script)
            h, w = bgr.shape[:2]
            heights = [ln.box[3] - ln.box[1] for ln in lines]
            small = sum(x < SMALL_TEXT_PX for x in heights)
            if max(h, w) * 2 <= MAX_SIDE and (not lines or small >= max(1, 0.2 * len(lines))):
                enlarged = cv2.resize(bgr, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
                second = self._run(enlarged, 0.5, script=script)
                # Keep first-pass lines the second pass did not find again: losing text means losing a detection.
                read = [b for b in second if b.text]
                kept = [a for a in lines if a.text and not any(_covers(b.box, a.box) for b in read)]
                lines = read + kept + [b for b in second if not b.text and not any(_covers(a.box, b.box) for a in kept)]
        return lines


def _hole(columns, crop: np.ndarray) -> bool:
    """Ink in a place where no character was read: words in another alphabet."""
    h, w = crop.shape[:2]
    at = sorted(c for word in columns.word_cols or () for c in word)
    if not at or not columns.line_txt_len:
        return True
    places = [0.0, *(min(1.0, (c + 0.5) / columns.line_txt_len) * w for c in at), float(w)]
    holes = [(a + 0.5 * h, b - 0.5 * h) for a, b in itertools.pairwise(places) if b - a > 1.8 * h]
    return bool(holes) and any(min(x1, b) - max(x0, a) > 0.5 * h for x0, x1 in ink_groups(crop) for a, b in holes)


def _scale(box: Box, k: float) -> Box:
    return box if k == 1.0 else tuple(v * k for v in box)  # type: ignore[return-value]


def _covers(a: Box, b: Box) -> bool:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w > 0 and h > 0 and w * h > 0.5 * max((b[2] - b[0]) * (b[3] - b[1]), 1)
