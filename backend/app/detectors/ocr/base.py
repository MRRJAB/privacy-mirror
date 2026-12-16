from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from app.detectors.document import Box


@dataclass(frozen=True)
class OcrWord:
    text: str
    box: Box
    score: float


@dataclass(frozen=True)
class OcrLine:
    text: str
    box: Box
    score: float
    words: tuple[OcrWord, ...]


class OcrEngine(Protocol):
    """Adapter interface: any OCR able to return lines with word boxes can replace the default engine."""

    name: str

    def available(self) -> bool: ...

    def read(self, image_rgb: np.ndarray) -> list[OcrLine]: ...

    def read_strip(self, image_rgb: np.ndarray) -> list[OcrLine]: ...
