"""Text with geometry, shared by every text detector.

A document is made of *rows*; a row is made of *segments* (an OCR line, or a table cell in plain text). Horizontal
positions let the contextual detector relate a value to its column header, for screenshots and text alike.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field

from app.detectors.folding import fold, western_digits
from app.models.schemas import Category, ConfidenceKind

Box = tuple[float, float, float, float]  # x0, y0, x1, y1
SEGMENT_GAP = "   "

# For the words that tell the kind of document. Length is preserved.
_SHADOW = str.maketrans(
    {"0": "O", "1": "I", "_": " ", "-": " ", "é": "e", "è": "e", "ê": "e", "à": "a", "ß": "s",
     "ä": "a", "ö": "o", "ü": "u", "ç": "c", "É": "E"}
)


@dataclass(frozen=True)
class Segment:
    start: int
    end: int
    x0: float
    x1: float
    row: int
    y: float = 0.0  # vertical centre: pixels for a picture, line number for plain text
    height: float = 0.0  # of the line, 0 for plain text
    rtl: bool = False  # Arabic: the next cell is the one to the left


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    category: Category
    confidence: float
    kind: ConfidenceKind
    source: str
    explanation: str
    entity: str = ""  # title of the precise type, see spec/entities.json

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass
class TextDocument:
    text: str
    segments: list[Segment]  # in text order
    char_boxes: list[Box | None] | None = None  # images only, one entry per character
    shadow: str = field(init=False)
    fold: str = field(init=False)  # what labels are compared with

    def __post_init__(self) -> None:
        self.text = western_digits(self.text)
        self.shadow = self.text.translate(_SHADOW)
        self.fold = fold(self.text)
        self._starts = [s.start for s in self.segments]
        self._rows: dict[int, list[Segment]] = {}
        for seg in self.segments:
            self._rows.setdefault(seg.row, []).append(seg)

    def row(self, number: int) -> list[Segment]:
        return self._rows.get(number, [])

    def segment_text(self, seg: Segment) -> str:
        return self.text[seg.start : seg.end]

    def segment_at(self, pos: int) -> Segment | None:
        i = bisect_right(self._starts, pos) - 1
        if i >= 0 and pos < self.segments[i].end:
            return self.segments[i]
        return None

    def rows(self) -> list[list[Segment]]:
        return [sorted(v, key=lambda s: s.x0) for _, v in sorted(self._rows.items())]


ARABIC = re.compile(r"[\u0600-\u06FF]")


def right_to_left(text: str) -> bool:
    """More Arabic letters than Latin ones."""
    arabic = len(ARABIC.findall(text))
    return arabic > sum(c.isalpha() for c in text) - arabic


_CELL = re.compile(r"[^\t|]+?(?=\s{2,}|\t|\||$)")


def document_from_text(text: str) -> TextDocument:
    """Plain text: one row per line, cells split on tabs, pipes or runs of spaces."""
    segments: list[Segment] = []
    offset = 0
    for row, line in enumerate(text.split("\n")):
        tabular = "\t" in line
        for m in _CELL.finditer(line):
            body = m.group().strip()
            if not body:
                continue
            start = m.start() + len(m.group()) - len(m.group().lstrip())
            # Tab-separated columns do not line up visually: use the cell index as the horizontal position.
            x0 = float(line.count("\t", 0, start) * 1000) if tabular else float(start)
            segments.append(Segment(offset + start, offset + start + len(body), x0, x0 + len(body), row, float(row)))
        offset += len(line) + 1
    return TextDocument(text, segments)
