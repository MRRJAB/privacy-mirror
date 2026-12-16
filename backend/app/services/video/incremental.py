"""Read a sequence of frames without skipping any of them.

Every frame is compared, at full resolution, with the last one that was read. Identical frames reuse the result;
otherwise every row of pixels that changed is read again. Text outside the changed rows is, by construction, the same.
"""

from __future__ import annotations

from dataclasses import replace

import cv2
import numpy as np

from app.detectors.ocr.base import OcrEngine, OcrLine

# Mean difference, over a 4x4 pixel block, above which a block has changed. Video compression noise stays below it,
# a single faint character does not.
NOISE = 6.0
MARGIN = 14
FULL_READ_RATIO = 0.6


def changed_rows(previous: np.ndarray, current: np.ndarray) -> tuple[int, int] | None:
    diff = cv2.absdiff(previous, current).max(axis=2)
    h, w = diff.shape
    blocks = cv2.resize(diff.astype(np.float32), (max(1, w // 4), max(1, h // 4)), interpolation=cv2.INTER_AREA)
    rows = np.flatnonzero((blocks > NOISE).any(axis=1))
    if not len(rows):
        return None
    scale = h / blocks.shape[0]
    return int(rows[0] * scale), min(h, int(np.ceil((rows[-1] + 1) * scale)))


class IncrementalReader:
    def __init__(self, engine: OcrEngine):
        self.engine = engine
        self._frame: np.ndarray | None = None
        self._lines: list[OcrLine] = []

    def unchanged(self, frame: np.ndarray) -> bool:
        return (self._frame is not None and self._frame.shape == frame.shape
                and changed_rows(self._frame, frame) is None)

    def read(self, frame: np.ndarray) -> list[OcrLine]:
        previous, cached = self._frame, self._lines
        self._frame, self._lines = None, []  # if the OCR fails, the next frame starts from scratch
        lines = self._read(previous, cached, frame)
        self._frame, self._lines = frame.copy(), lines
        return lines

    def _read(self, previous: np.ndarray | None, cached: list[OcrLine], frame: np.ndarray) -> list[OcrLine]:
        if previous is None or previous.shape != frame.shape:
            return self.engine.read(frame)
        band = changed_rows(previous, frame)
        if band is None:
            return cached
        top, bottom = max(0, band[0] - MARGIN), min(frame.shape[0], band[1] + MARGIN)
        # Never cut a known line in two: grow the strip until it contains every line it touches.
        grown = True
        while grown:
            grown = False
            for line in cached:
                if line.box[1] < bottom and line.box[3] > top and (line.box[1] < top or line.box[3] > bottom):
                    top, bottom = min(top, int(line.box[1]) - 2), max(bottom, int(line.box[3]) + 3)
                    top, bottom, grown = max(0, top), min(frame.shape[0], bottom), True
                    if bottom - top > FULL_READ_RATIO * frame.shape[0]:
                        return self.engine.read(frame)
        if bottom - top > FULL_READ_RATIO * frame.shape[0]:
            return self.engine.read(frame)
        kept = [ln for ln in cached if ln.box[3] <= top or ln.box[1] >= bottom]
        return kept + [_shift(ln, top) for ln in self.engine.read_strip(frame[top:bottom])]


def _shift(line: OcrLine, dy: int) -> OcrLine:
    def move(b):
        return b[0], b[1] + dy, b[2], b[3] + dy

    return replace(line, box=move(line.box), words=tuple(replace(w, box=move(w.box)) for w in line.words))
