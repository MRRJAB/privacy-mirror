"""QR codes and barcodes with ZXing-C++ (Apache-2.0)."""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import zxingcpp

from app.detectors.document import Box

_SENSITIVE = re.compile(
    r"^(?:WIFI:|otpauth:|BEGIN:VCARD|MECARD:|BCD\n)|(?:token|secret|key|password|pwd|auth|session)=|://[^/\s]+:[^@\s]+@",
    re.I,
)


@dataclass(frozen=True)
class CodeHit:
    box: Box
    is_qr: bool
    sensitive: bool


def detect(image_rgb: np.ndarray) -> list[CodeHit]:
    out = []
    for r in zxingcpp.read_barcodes(image_rgb):
        p = r.position
        xs = [c.x for c in (p.top_left, p.top_right, p.bottom_left, p.bottom_right)]
        ys = [c.y for c in (p.top_left, p.top_right, p.bottom_left, p.bottom_right)]
        box = (float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys)))
        is_qr = "qr" in str(r.format).lower()
        if not is_qr and box[3] - box[1] < 12:  # a linear scan returns a thin stripe: cover the bars around it
            grow = 0.25 * (box[2] - box[0])
            box = (box[0], box[1] - grow, box[2], box[3] + grow)
        out.append(CodeHit(box, is_qr, bool(_SENSITIVE.search(r.text))))
    return out
