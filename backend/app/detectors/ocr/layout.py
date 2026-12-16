"""Turn OCR lines into a TextDocument that keeps the exact character -> pixel mapping."""

from __future__ import annotations

import statistics

from app.detectors.document import ARABIC, SEGMENT_GAP, Box, Segment, TextDocument, right_to_left
from app.detectors.ocr.base import OcrLine

_NARROW = frozenset("iIl1.,:;'|!()[]{}jtfr ")
_WIDE = frozenset("mwMW@%")


def _weight(ch: str) -> float:
    return 0.6 if ch in _NARROW else 1.4 if ch in _WIDE else 1.0


def _spread(text: str, box: Box) -> list[Box]:
    if ARABIC.search(text):  # the first letter is the rightmost one
        return [(box[0] + box[2] - b[2], b[1], box[0] + box[2] - b[0], b[3]) for b in _spread_left_to_right(text, box)]
    return _spread_left_to_right(text, box)


def _spread_left_to_right(text: str, box: Box) -> list[Box]:
    """Estimate one box per character inside a word.

    The font is unknown: each box covers the place of the character in a proportional font and in a fixed-width one.
    A mask that starts inside a word, as in "PASSWORD=value", is then a little too wide rather than a little too short.
    """
    weights = [_weight(c) for c in text]
    unit, fixed = (box[2] - box[0]) / (sum(weights) or 1), (box[2] - box[0]) / (len(text) or 1)
    out, x = [], box[0]
    for i, w in enumerate(weights):
        out.append((min(x, box[0] + i * fixed), box[1], max(x + w * unit, box[0] + (i + 1) * fixed), box[3]))
        x += w * unit
    return out


def char_boxes(line: OcrLine) -> list[Box | None]:
    """One box per character. Spaces have none: the line box would be far too tall on tilted text."""
    boxes: list[Box | None] = [None] * len(line.text)
    cursor = 0
    for word in line.words:
        at = line.text.find(word.text, cursor)
        if at < 0:
            continue
        for i, b in enumerate(_spread(word.text, word.box)):
            boxes[at + i] = b
        cursor = at + len(word.text)
    if any(b is None and not c.isspace() for b, c in zip(boxes, line.text, strict=True)):
        # Words that could not be aligned fall back to the line geometry: too large is safe, missing is not.
        fallback = _spread(line.text, line.box)
        boxes = [b or (None if c.isspace() else fallback[i]) for i, (b, c) in enumerate(zip(boxes, line.text, strict=True))]
    return boxes


def _joined(row: list[OcrLine]) -> list[OcrLine]:
    """The detector often cuts a fixed-width line between two words: "CIN" and "papa : 0961...". A column is further away."""
    out: list[OcrLine] = []
    for line in sorted(row, key=lambda ln: ln.box[0]):
        last = out[-1] if out else None
        if last and not ARABIC.search(last.text + line.text):
            size = min(last.box[3] - last.box[1], line.box[3] - line.box[1])
            if line.box[0] - last.box[2] < 0.45 * size and max(last.box[3] - last.box[1], line.box[3] - line.box[1]) < 1.6 * size:
                box = (last.box[0], min(last.box[1], line.box[1]), max(last.box[2], line.box[2]), max(last.box[3], line.box[3]))
                out[-1] = OcrLine(f"{last.text} {line.text}", box, min(last.score, line.score), last.words + line.words)
                continue
        out.append(line)
    return out


def document_from_ocr(lines: list[OcrLine]) -> TextDocument:
    lines = [ln for ln in lines if ln.text.strip()]
    if not lines:
        return TextDocument("", [], [])
    height = statistics.median(ln.box[3] - ln.box[1] for ln in lines)
    rows: list[list[OcrLine]] = []
    for line in sorted(lines, key=lambda ln: (ln.box[1] + ln.box[3]) / 2):
        center = (line.box[1] + line.box[3]) / 2
        if rows:
            last = rows[-1]
            row_center = statistics.fmean((ln.box[1] + ln.box[3]) / 2 for ln in last)
            if abs(center - row_center) < 0.5 * max(min(height, line.box[3] - line.box[1]), 6):
                last.append(line)
                continue
        rows.append([line])

    parts: list[str] = []
    chars: list[Box | None] = []
    segments: list[Segment] = []
    pos = 0
    for r, row in enumerate(rows):
        if r:
            parts.append("\n")
            chars.append(None)
            pos += 1
        for i, line in enumerate(_joined(row)):
            if i:
                parts.append(SEGMENT_GAP)
                chars.extend([None] * len(SEGMENT_GAP))
                pos += len(SEGMENT_GAP)
            parts.append(line.text)
            chars.extend(char_boxes(line))
            segments.append(Segment(pos, pos + len(line.text), line.box[0], line.box[2], r,
                                    (line.box[1] + line.box[3]) / 2, line.box[3] - line.box[1], right_to_left(line.text)))
            pos += len(line.text)
    return TextDocument("".join(parts), segments, chars)


def span_boxes(doc: TextDocument, start: int, end: int) -> list[Box]:
    """One rectangle per visual line covered by the span."""
    assert doc.char_boxes is not None
    out: list[Box] = []
    for seg in doc.segments:
        lo, hi = max(start, seg.start), min(end, seg.end)
        if lo >= hi:
            continue
        chars = [b for b in doc.char_boxes[lo:hi] if b]
        if chars:
            out.append((min(b[0] for b in chars), min(b[1] for b in chars),
                        max(b[2] for b in chars), max(b[3] for b in chars)))
    return out
