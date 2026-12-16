"""How much of the text was read, and why an empty result may not be trusted."""

from __future__ import annotations

import re
import statistics

from app.detectors.document import ARABIC
from app.detectors.ocr.base import OcrLine
from app.models.schemas import BoundingBox, EngineStatus, Limit, Reading, ReadLine

LOW = 0.75  # recognition score under which a line is doubtful
_LATIN = re.compile(r"[A-Za-z\u00C0-\u024F]")


def _read(lines: list[OcrLine]) -> list[OcrLine]:
    return [ln for ln in lines if ln.text.strip()]


def read_lines(lines: list[OcrLine], width: int, height: int) -> list[ReadLine]:
    """The text, line by line, for the inspection panel."""
    def box(ln: OcrLine) -> BoundingBox:
        x, y = max(0, min(width - 1, int(ln.box[0]))), max(0, min(height - 1, int(ln.box[1])))
        return BoundingBox(x=x, y=y, width=max(1, min(width, round(ln.box[2])) - x), height=max(1, min(height, round(ln.box[3])) - y))

    return [ReadLine(text=ln.text, confidence=round(min(1.0, max(0.0, ln.score)), 3), bounding_box=box(ln)) for ln in _read(lines)]


def describe(lines: list[OcrLine]) -> Reading:
    read = _read(lines)
    text = "".join(ln.text for ln in read)
    letters = sum(c.isalpha() for c in text)
    counts = {"latin": len(_LATIN.findall(text)), "arabic": sum(c.isalpha() for c in ARABIC.findall(text))}
    counts["other"] = letters - counts["latin"] - counts["arabic"]
    weight = sum(len(ln.text) for ln in read)
    return Reading(
        lines=len(read), confidence=round(sum(min(1.0, ln.score) * len(ln.text) for ln in read) / weight, 3) if weight else 0,
        unread=len(lines) - len(read), scripts=[k for k, n in counts.items() if n >= max(2, 0.05 * letters)])


def limits(lines: list[OcrLine], engines: list[EngineStatus]) -> list[Limit]:
    out: list[Limit] = []
    if any(e.status == "failed" for e in engines):
        out.append("incomplete")
    if any(e.status == "unavailable" for e in engines):
        out.append("detector_unavailable")
    read, unread = _read(lines), sum(not ln.text.strip() for ln in lines)
    if not read:
        return [*out, "unsupported_language" if unread > 2 else "no_text"]
    letters = [c for ln in read for c in ln.text if c.isalpha()]
    if sum(not (_LATIN.match(c) or ARABIC.match(c)) for c in letters) > 0.25 * len(letters):
        out.append("unsupported_language")
    long = [ln for ln in read if len(ln.text) > 2] or read
    doubtful = sum(ln.score < LOW for ln in long)
    if statistics.fmean(ln.score for ln in long) < LOW or doubtful > max(1, 0.25 * len(long)):
        out.append("low_confidence")
    if unread > max(1, 0.15 * len(lines)) and "incomplete" not in out:
        out.append("incomplete")
    return out
