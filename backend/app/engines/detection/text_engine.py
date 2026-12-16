"""Hybrid text detection shared by screenshots, video frames, live frames and the AI firewall."""

from __future__ import annotations

import logging
import re
import time
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass, replace

from app.core.cancel import CancelToken
from app.core.errors import Cancelled, EngineUnavailable
from app.core.logging import describe_exception
from app.detectors import fields
from app.detectors.contextual import llm
from app.detectors.contextual import rules as context_rules
from app.detectors.document import Span, TextDocument
from app.detectors.pii import ner
from app.detectors.pii import patterns as pii
from app.detectors.secrets import patterns as secrets
from app.engines.detection.fusion import merge_spans
from app.models.schemas import (
    Action,
    Category,
    ConfidenceKind,
    DocumentContext,
    EngineStatus,
    Mode,
    Policy,
    Severity,
)
from app.policies.builtin import BASE_SEVERITY

log = logging.getLogger("privacy_mirror.detection")


@dataclass(frozen=True)
class Pipeline:
    """Which optional stages run. The rules always do."""

    ner: bool = True
    context: bool = True
    vision: bool = True
    llm: bool = False

    @staticmethod
    def for_mode(mode: Mode) -> Pipeline:
        if mode is Mode.FAST:
            return Pipeline(ner=False, context=False)
        return Pipeline(llm=mode is Mode.ADVANCED)


@dataclass(frozen=True)
class Judged:
    span: Span
    severity: Severity
    action: Action
    explanation: str


def run_stage[T](name: str, fn: Callable[[], T], default: T, engines: list[EngineStatus]) -> T:
    """Run a detector; on failure record it visibly. A failed detector raises the risk score, it is never hidden."""
    t0 = time.perf_counter()
    status, detail, result = "ok", None, default
    try:
        result = fn()
    except Cancelled:
        raise
    except EngineUnavailable as exc:
        status, detail = "unavailable", exc.message
    except Exception as exc:  # reported to the user through the engine status and the score
        log.error("detector %s failed: %s", name, describe_exception(exc))
        status, detail = "failed", f"The {name} detector failed; results are incomplete."
    engines.append(EngineStatus(name=name, status=status, detail=detail,
                                duration_ms=round(1000 * (time.perf_counter() - t0))))
    return result


def _policy_spans(doc: TextDocument, policy: Policy) -> list[Span]:
    out = []
    for word in policy.keywords:
        for m in re.finditer(rf"(?<!\w){re.escape(word)}(?!\w)", doc.text, re.I):
            out.append(Span(m.start(), m.end(), Category.CUSTOM_KEYWORD, 1.0, ConfidenceKind.USER, "policy",
                            "Keyword listed in the active policy"))
    for domain in policy.internal_domains:
        rx = rf"(?:https?://)?(?:[\w\-]+\.)*{re.escape(domain)}(?![\w\-])(?::\d+)?(?:/(?:[^\s\"'<>]*[^\s\"'<>.,;:!?)])?)?"
        for m in re.finditer(rx, doc.text, re.I):
            out.append(Span(m.start(), m.end(), Category.INTERNAL_HOST, 1.0, ConfidenceKind.USER, "policy",
                            "Internal domain listed in the active policy"))
    for mask in policy.identifiers:
        for m in re.finditer(mask_pattern(mask), doc.text, re.I):
            out.append(Span(m.start(), m.end(), Category.REFERENCE, 1.0, ConfidenceKind.USER, "policy", "Identifier of your organisation", "Your identifier"))
    return out


def mask_pattern(mask: str) -> str:
    kinds = {"#": r"\d", "@": r"[^\W\d_]", "*": r"[^\W_]"}
    return r"(?<![^\W_])" + "".join(kinds.get(c) or (r"[ \-]?" if c in " -" else re.escape(c)) for c in mask) + r"(?![^\W_])"


_PROPAGATE = {Category.PERSON_NAME, Category.CLIENT_NAME, Category.PASSWORD, Category.API_KEY, Category.ACCESS_TOKEN,
              Category.PROJECT_NAME, Category.ID_NUMBER, Category.SESSION_ID, Category.BANK_ACCOUNT}


def _propagate(doc: TextDocument, spans: list[Span]) -> list[Span]:
    """A value recognised once is sensitive everywhere in the document, even without its label."""
    values: dict[str, Span] = {}
    for s in spans:
        value = doc.text[s.start : s.end].strip()
        if s.category in _PROPAGATE and len(value) >= 6 and (" " in value or any(c.isdigit() for c in value)):
            values.setdefault(value, s)
    out, text = [], doc.text
    starts = [s.start for s in spans]  # merged spans are sorted and disjoint
    for value, origin in values.items():
        at = text.find(value)
        while at >= 0:
            end = at + len(value)
            i = bisect_right(starts, at) - 1
            whole_word = not (at and _word(text[at - 1])) and not (end < len(text) and _word(text[end]))
            if whole_word and not (i >= 0 and end <= spans[i].end):
                out.append(replace(origin, start=at, end=end, source="propagation",
                                   explanation=f"Same value as another finding ({origin.explanation.lower()})"))
            at = text.find(value, end)
    return out


def _word(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def action_for(severity: Severity) -> Action:
    if severity.rank >= Severity.MEDIUM.rank:
        return Action.REDACT
    return Action.REVIEW if severity is Severity.LOW else Action.NONE


def judge(category: Category, policy: Policy) -> Severity:
    return policy.severities.get(category, BASE_SEVERITY[category])


def detect_text(
    doc: TextDocument,
    policy: Policy,
    pipeline: Pipeline,
    engines: list[EngineStatus],
    token: CancelToken | None = None,
) -> tuple[list[Judged], DocumentContext]:
    def step(name: str, fn: Callable[[], list[Span]]) -> list[Span]:
        if token:
            token.check()
        return run_stage(name, fn, [], engines)

    spans = step("rules", lambda: pii.detect(doc) + secrets.detect(doc) + fields.detect(doc, policy.countries, policy.labels) + _policy_spans(doc, policy))
    if pipeline.ner:
        spans += step("ner", lambda: ner.detect(doc) if doc.text.strip() else [])
    if pipeline.context:
        spans += step("context", lambda: context_rules.detect(doc))
    if pipeline.llm:
        spans += step("llm", lambda: llm.detect(doc, token) if doc.text.strip() else [])

    context = context_rules.classify(doc) if pipeline.context else DocumentContext(domain="general")
    kept = [s for s in spans if s.category not in policy.disabled_categories
            and (s.confidence >= policy.min_confidence or s.kind is ConfidenceKind.USER)]
    merged = merge_spans(kept)
    merged = merge_spans(merged + _propagate(doc, merged))
    out = []
    for span in merged:
        severity, why = judge(span.category, policy), None
        if pipeline.context:
            severity, why = context_rules.adjust(span.category, doc.text[span.start : span.end], severity, context)
        out.append(Judged(span, severity, action_for(severity), f"{span.explanation} - {why}" if why else span.explanation))
    return out, context
