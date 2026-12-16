"""Independent control of an exported image: masks, readable content, metadata."""

from __future__ import annotations

import numpy as np

from app.core.cancel import CancelToken
from app.engines.detection.image_engine import analyze_image
from app.engines.redaction.image import FILL, padded
from app.engines.risk.score import score
from app.models.schemas import (
    Category,
    Detection,
    Policy,
    RedactionRegion,
    RedactionStyle,
    RiskItem,
    VerificationCheck,
    VerificationReport,
    VerificationRequest,
)
from app.services.image.loader import load_image

# Lossy formats move flat colours by a few levels; the outer pixels also mix with their neighbours.
TOLERANCE = 14
BORDER = 2


def region_is_flat(pixels: np.ndarray, region: RedactionRegion, allow_label: bool = False) -> bool:
    box = padded(region.bounding_box, 0, pixels.shape[1], pixels.shape[0])
    if box is None:
        return True  # entirely outside the image
    x0, y0, x1, y1 = box
    roi = pixels[y0 + BORDER : y1 - BORDER, x0 + BORDER : x1 - BORDER]
    if roi.size == 0:
        roi = pixels[y0:y1, x0:x1]
    values, fill = roi.astype(int), np.array(FILL)
    off = np.abs(values - fill).max(axis=2) > TOLERANCE
    if not allow_label:
        return float(off.mean()) < 0.002
    # A label is white and antialiased: each of its pixels is a blend of the fill colour and white, nothing else.
    blend = ((values - fill) / (255 - fill)).mean(axis=2, keepdims=True)
    foreign = np.abs(values - (fill + blend * (255 - fill))).max(axis=2) > 3 * TOLERANCE
    return float(off.mean()) < 0.6 and float((foreign | (blend[..., 0] < -0.15)).mean()) < 0.01


def covered(d: Detection, regions: list[RedactionRegion]) -> bool:
    b = d.bounding_box
    for r in regions:
        o = r.bounding_box
        w = min(b.x + b.width, o.x + o.width) - max(b.x, o.x)
        h = min(b.y + b.height, o.y + o.height) - max(b.y, o.y)
        if w > 0 and h > 0 and w * h > 0.5 * b.width * b.height:
            return True
    return False


def verify_image(data: bytes, request: VerificationRequest, policy: Policy,
                 token: CancelToken | None = None) -> VerificationReport:
    analysis, _ = analyze_image(data, policy, request.mode, token, options=request.detection)
    pixels = load_image(data).pixels
    checks: list[VerificationCheck] = []

    def check(name, ok, good, bad, level="fail"):
        checks.append(VerificationCheck(name=name, status="pass" if ok else level, detail=good if ok else bad))

    if request.style in (RedactionStyle.BLUR, RedactionStyle.PIXELATE):
        check("masked_regions", not request.regions, "No region to check.",
              "Blur and pixelation are visual effects that can sometimes be reversed. Use an opaque mask for secrets.",
              "warn")
    else:
        bad = [r for r in request.regions if not region_is_flat(pixels, r, request.style is RedactionStyle.LABEL)]
        check("masked_regions", not bad, f"{len(request.regions)} masked region(s) contain no original pixels.",
              f"{len(bad)} of {len(request.regions)} region(s) still show picture content.")

    # Our own replacement labels ("CONFIDENTIAL") are not leaks.
    residual = [d for d in analysis.detections
                if not (request.style is RedactionStyle.LABEL and covered(d, request.regions)
                        and d.category in (Category.CONFIDENTIAL_MARKING, Category.PERSON_NAME))]
    serious = [d for d in residual if d.recommended_action == "REDACT"]
    check("readable_content", not serious,
          "The detectors found nothing that should still be masked." if not residual
          else f"{len(residual)} low-risk item(s) are still readable.",
          f"{len(serious)} sensitive item(s) are still readable.", "warn")
    sensitive_meta = [m for m in analysis.metadata if m.severity.rank > 0]
    check("metadata", not sensitive_meta, "No sensitive metadata, thumbnail or trailing data.",
          "Metadata remains: " + ", ".join(m.category for m in sensitive_meta))
    broken = [e for e in analysis.engines if e.status in ("failed", "unavailable")]
    check("engines", not broken, "Every requested detector ran.",
          "Did not run: " + ", ".join(e.name for e in broken), "warn")
    hard = [x for x in analysis.limits if x in ("low_confidence", "unsupported_language", "incomplete")]
    check("reading", not hard, "The remaining text was read without difficulty.",
          "Part of the remaining text could not be read well: look at it yourself.", "warn")
    risk = score([RiskItem(severity=d.severity, confidence=d.confidence) for d in residual], analysis.engines,
                 [m.severity for m in analysis.metadata], analysis.limits)
    return VerificationReport(checks=checks, residual=residual, metadata=analysis.metadata, risk=risk)
