"""The local LLM can add or widen a mask. It can never remove, shrink or downgrade what a rule found."""

from itertools import product

from app.detectors.contextual.llm import _CATEGORIES
from app.detectors.document import Span
from app.engines.detection.fusion import merge_spans
from app.models.schemas import Category, ConfidenceKind
from app.policies.builtin import BASE_SEVERITY


def test_llm_never_weakens_a_rule():
    strong = [c for c in Category if BASE_SEVERITY[c].value == "CRITICAL"]
    assert strong
    for category, said, confidence, (start, end) in product(
        strong, _CATEGORIES, (0.6, 0.9), ((10, 20), (0, 40), (12, 15), (5, 12), (18, 30))
    ):
        rule = Span(10, 20, category, confidence, ConfidenceKind.PATTERN, "rule", "rule")
        model = Span(start, end, said, 0.55, ConfidenceKind.MODEL, "local_llm", "model")
        for order in ([rule, model], [model, rule]):
            merged = merge_spans(order)
            covering = [s for s in merged if s.start <= 10 and s.end >= 20]
            assert len(covering) == 1
            assert BASE_SEVERITY[covering[0].category].value == "CRITICAL"
            assert covering[0].category is category
            assert covering[0].confidence >= confidence
