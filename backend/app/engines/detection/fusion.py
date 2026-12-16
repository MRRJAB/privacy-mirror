"""Merge overlapping findings: never shrink what is covered, keep the best explanation."""

from __future__ import annotations

from dataclasses import replace

from app.detectors.document import Box, Span
from app.models.schemas import ConfidenceKind
from app.policies.builtin import BASE_SEVERITY

# Evidence order when two detectors disagree on the same characters.
_KIND = {ConfidenceKind.USER: 5, ConfidenceKind.CHECKSUM: 4, ConfidenceKind.PATTERN: 3, ConfidenceKind.CONTEXT: 2,
         ConfidenceKind.MODEL: 1}


def _priority(s: Span) -> tuple:
    specific = s.confidence >= 0.65
    return (specific, BASE_SEVERITY[s.category].rank, _KIND[s.kind], s.confidence, s.length)


def merge_spans(spans: list[Span]) -> list[Span]:
    """Union of overlapping spans, described by the strongest one. The covered characters never decrease."""
    out: list[Span] = []
    for span in sorted((s for s in spans if s.length > 0), key=lambda s: (s.start, -s.end)):
        if out and span.start < out[-1].end:
            last = out[-1]
            best = max(last, span, key=_priority)
            out[-1] = replace(best, start=last.start, end=max(last.end, span.end),
                              confidence=max(last.confidence, span.confidence)
                              if last.category is span.category else best.confidence)
        else:
            out.append(span)
    return out


def iou(a: Box, b: Box) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def union(boxes: list[Box]) -> Box:
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
