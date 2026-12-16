from __future__ import annotations

import time

from app.core.cancel import CancelToken
from app.core.config import settings
from app.core.errors import TooLarge
from app.detectors.document import document_from_text
from app.engines.detection.text_engine import Pipeline, detect_text
from app.engines.redaction.text import redact_text
from app.engines.risk.score import score
from app.models.schemas import (
    EngineStatus,
    Mode,
    Policy,
    RiskItem,
    TextAnalysis,
    TextDetection,
    TextRedaction,
    TextSpan,
)


def analyze_text(text: str, policy: Policy, mode: Mode, token: CancelToken | None = None) -> TextAnalysis:
    if len(text) > settings.max_text_chars:
        raise TooLarge(f"The text exceeds the limit of {settings.max_text_chars} characters.")
    t0 = time.perf_counter()
    engines: list[EngineStatus] = []
    judged, context = detect_text(document_from_text(text), policy, Pipeline.for_mode(mode), engines, token)
    detections = [
        TextDetection(id=f"det_{n:03d}", category=j.span.category, confidence=j.span.confidence,
                      confidence_kind=j.span.kind, severity=j.severity, source=j.span.source, explanation=j.explanation,
                      recommended_action=j.action, start=j.span.start, end=j.span.end)
        for n, j in enumerate(judged, 1)
    ]
    return TextAnalysis(
        mode=mode, policy_id=policy.id, detections=detections, engines=engines, context=context,
        risk=score([RiskItem(severity=d.severity, confidence=d.confidence) for d in detections], engines),
        duration_ms=round(1000 * (time.perf_counter() - t0)))


def protect_text(text: str, spans: list[TextSpan], policy: Policy, mode: Mode) -> TextRedaction:
    safe, counts = redact_text(text, spans)
    # The optional LLM is not consulted again: the control relies on the deterministic detectors and the NER model.
    check = analyze_text(safe, policy, Mode.INTELLIGENT if mode is Mode.ADVANCED else mode)
    return TextRedaction(text=safe, replacements=counts, residual=check.detections, risk=check.risk)
