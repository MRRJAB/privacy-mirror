"""Matching rules and metrics. Definitions are repeated in BENCHMARK_REPORT.md.

* An annotated entity is DETECTED when one prediction of the same category family covers at least 80 % of it with an
  IoU of at least 0.3.
* A prediction is a FALSE POSITIVE when less than 30 % of its area lies on annotated entities of any category.
* EFFECTIVE COVERAGE is the share of annotated pixels hidden by all the masks, with the 3 px export padding,
  whatever the category: it measures what a reader could still see.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

FAMILIES = {
    "credential": {"API_KEY", "ACCESS_TOKEN", "JWT", "PASSWORD", "CONNECTION_STRING", "SECRET_URL", "SESSION_ID",
                   "PRIVATE_KEY"},
    "name": {"PERSON_NAME", "CLIENT_NAME", "PROJECT_NAME"},
    "account": {"IBAN", "BANK_ACCOUNT", "CREDIT_CARD"},
    "amount": {"SALARY", "FINANCIAL_AMOUNT"},
    "identifier": {"ID_NUMBER", "MEDICAL"},
}
FAMILY = {c: name for name, members in FAMILIES.items() for c in members}
CRITICAL = FAMILIES["credential"] | {"CREDIT_CARD"}
PADDING = 3


def family(category: str) -> str:
    return FAMILY.get(category, category)


def _inter(a, b) -> float:
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0, w) * max(0, h)


def evaluate(example: dict, predictions: list[dict]) -> dict:
    truths = example["entities"]
    detected, ious, coverage = [], [], []
    mask = np.zeros((example["height"], example["width"]), bool)
    for p in predictions:
        x, y, w, h = p["box"]
        mask[max(0, y - PADDING) : y + h + PADDING, max(0, x - PADDING) : x + w + PADDING] = True
    for t in truths:
        box, hit, best = t["bounding_box"], False, 0.0
        area = box[2] * box[3]
        for p in predictions:
            inter = _inter(box, p["box"])
            iou = inter / (area + p["box"][2] * p["box"][3] - inter) if inter else 0.0
            if family(p["category"]) == family(t["category"]) and inter >= 0.8 * area and iou >= 0.3:
                hit, best = True, max(best, iou)
        detected.append(hit)
        if hit:
            ious.append(best)
        x, y, w, h = box
        coverage.append(float(mask[y : y + h, x : x + w].mean()))
    false = []
    for p in predictions:
        area = p["box"][2] * p["box"][3]
        if sum(_inter(p["box"], t["bounding_box"]) for t in truths) < 0.3 * area:
            false.append(p["category"])
    return {"id": example["id"], "negative": example["negative"], "difficulty": example["difficulty"],
            "truth": [t["category"] for t in truths], "detected": detected, "iou": ious, "coverage": coverage,
            "false_positives": false}


def summarise(results: list[dict]) -> dict:
    def ratio(a, b):
        return round(a / b, 4) if b else None

    truth = [(c, d, v, r["difficulty"]) for r in results
             for c, d, v in zip(r["truth"], r["detected"], r["coverage"], strict=True)]
    tp, fp = sum(d for _, d, _, _ in truth), sum(len(r["false_positives"]) for r in results)
    precision, recall = ratio(tp, tp + fp), ratio(tp, len(truth))
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision and recall else None
    by_category, by_difficulty, false_by_category = defaultdict(list), defaultdict(list), defaultdict(int)
    for c, d, _, difficulty in truth:
        by_category[c].append(d)
        by_difficulty[difficulty].append(d)
    for r in results:
        for c in r["false_positives"]:
            false_by_category[c] += 1
    critical = [(d, v) for c, d, v, _ in truth if c in CRITICAL]
    negatives = [r for r in results if r["negative"]]
    return {
        "entities": len(truth), "detected": tp, "missed": len(truth) - tp, "false_positives": fp,
        "precision": precision, "recall": recall, "f1": f1, "miss_rate": ratio(len(truth) - tp, len(truth)),
        "critical_entities": len(critical), "critical_recall": ratio(sum(d for d, _ in critical), len(critical)),
        "critical_fully_hidden": ratio(sum(v >= 0.98 for _, v in critical), len(critical)),
        "mean_iou": round(float(np.mean([i for r in results for i in r["iou"]])), 4) if tp else None,
        "effective_coverage": round(float(np.mean([v for _, _, v, _ in truth])), 4) if truth else None,
        "fully_hidden": ratio(sum(v >= 0.98 for _, _, v, _ in truth), len(truth)),
        "negative_images": len(negatives),
        "negative_images_with_alert": sum(bool(r["false_positives"]) for r in negatives),
        "false_positive_rate": ratio(sum(bool(r["false_positives"]) for r in negatives), len(negatives)),
        "recall_by_category": {c: {"n": len(v), "recall": ratio(sum(v), len(v))} for c, v in sorted(by_category.items())},
        "recall_by_difficulty": {c: {"n": len(v), "recall": ratio(sum(v), len(v))} for c, v in sorted(by_difficulty.items())},
        "false_positives_by_category": dict(sorted(false_by_category.items())),
    }
