"""Privacy Exposure Score: an explainable index from 0 to 100, not a probability.

    exposure = 100 x (1 - PROD(1 - w_i))      over every finding still visible
    w_i      = WEIGHT[severity_i] x (0.6 + 0.4 x confidence_i)
    score    = min(100, exposure + penalty)   penalty for detectors that failed or are not installed

Policy and context act through the severity of each finding. The product makes the score grow with the number of
findings while one critical finding already dominates. Zero means that the checks that ran found no residual risk.
"""

from __future__ import annotations

from app.models.schemas import EngineStatus, Limit, RiskItem, RiskScore, Severity

WEIGHT = {
    Severity.INFO: 0.0, Severity.LOW: 0.05, Severity.MEDIUM: 0.15, Severity.HIGH: 0.35, Severity.CRITICAL: 0.65,
}
# An empty result is worth little when the picture could not be read.
LIMITS = {"low_confidence": (15, "Part of the text was hard to read."), "unsupported_language": (25, "Part of the text is in a language this version does not read."),
          "incomplete": (15, "Part of the text could not be read.")}
PENALTY = {"ocr": 40, "rules": 40, "ner": 8, "faces": 8, "codes": 5, "context": 8, "llm": 0, "metadata": 5}
_LEVELS = [(70, Severity.CRITICAL), (40, Severity.HIGH), (15, Severity.MEDIUM), (1, Severity.LOW)]


def score(items: list[RiskItem], engines: list[EngineStatus], metadata: list[Severity] | None = None,
          limits: list[Limit] | None = None) -> RiskScore:
    clear = 1.0
    for item in items:
        clear *= 1 - WEIGHT[item.severity] * (0.6 + 0.4 * item.confidence)
    for severity in metadata or []:
        clear *= 1 - WEIGHT[severity]
    notes = []
    penalty = 0
    for engine in engines:
        if engine.status in ("failed", "unavailable"):
            penalty += PENALTY.get(engine.name, 5)
            notes.append(f"{engine.name}: {engine.detail or engine.status}")
    for limit in limits or []:
        if limit in LIMITS:
            penalty += LIMITS[limit][0]
            notes.append(LIMITS[limit][1])
    exposure = 100 * (1 - clear)
    value = round(exposure + penalty)
    if exposure > 0:
        value = max(1, value)
    value = min(100, value)
    level = next((lvl for threshold, lvl in _LEVELS if value >= threshold), Severity.INFO)
    critical = sum(i.severity is Severity.CRITICAL for i in items)
    if critical:  # one visible credential is enough to call the whole file critical
        level = Severity.CRITICAL
    return RiskScore(score=value, level=level, remaining=len(items), critical=critical, coverage_penalty=penalty,
                     notes=notes)
