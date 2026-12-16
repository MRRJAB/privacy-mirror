"""Irreversible redaction: pixels are overwritten, then the file is encoded again from the pixel array alone."""

from __future__ import annotations

import io

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.models.schemas import BoundingBox, Category, RedactionRegion, RedactionStyle

# One fixed mid-tone: visible on dark and on light pictures, and independent of what it hides.
FILL = (96, 110, 132)
LABELS = {
    Category.EMAIL: "EMAIL REDACTED", Category.PHONE: "PHONE REDACTED", Category.PERSON_NAME: "NAME REDACTED",
    Category.API_KEY: "API KEY REMOVED", Category.ACCESS_TOKEN: "TOKEN REMOVED", Category.JWT: "TOKEN REMOVED",
    Category.PASSWORD: "PASSWORD REMOVED", Category.PRIVATE_KEY: "PRIVATE KEY REMOVED",
    Category.CONNECTION_STRING: "CREDENTIALS REMOVED", Category.SECRET_URL: "SECRET URL REMOVED",
    Category.IBAN: "IBAN REDACTED", Category.CREDIT_CARD: "CARD REDACTED", Category.SALARY: "SALARY REDACTED",
    Category.CONFIDENTIAL_MARKING: "CONFIDENTIAL",
}


def padded(b: BoundingBox, padding: int, width: int, height: int) -> tuple[int, int, int, int] | None:
    x0, y0 = max(0, b.x - padding), max(0, b.y - padding)
    x1, y1 = min(width, b.x + b.width + padding), min(height, b.y + b.height + padding)
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def redact_pixels(pixels: np.ndarray, regions: list[RedactionRegion], style: RedactionStyle, padding: int) -> np.ndarray:
    out = pixels.copy()
    h, w = out.shape[:2]
    boxes = [(r, padded(r.bounding_box, padding, w, h)) for r in regions]
    for _, box in boxes:
        if box is None:
            continue
        x0, y0, x1, y1 = box
        if style is RedactionStyle.PIXELATE:
            roi = out[y0:y1, x0:x1]
            block = max(8, min(y1 - y0, x1 - x0) // 2)
            small = cv2.resize(roi, (max(1, (x1 - x0) // block), max(1, (y1 - y0) // block)),
                               interpolation=cv2.INTER_AREA)
            out[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
        elif style is RedactionStyle.BLUR:
            sigma = max(6.0, (y1 - y0) / 2)
            out[y0:y1, x0:x1] = cv2.GaussianBlur(out[y0:y1, x0:x1], (0, 0), sigma)
        else:
            out[y0:y1, x0:x1] = FILL
    if style is RedactionStyle.LABEL:
        out = _draw_labels(out, boxes)
    return out


def _draw_labels(pixels: np.ndarray, boxes) -> np.ndarray:
    image = Image.fromarray(pixels)
    draw = ImageDraw.Draw(image)
    for region, box in boxes:
        if box is None:
            continue
        x0, y0, x1, y1 = box
        text = LABELS.get(region.category, "PRIVATE INFORMATION")
        for size in range(min(22, int((y1 - y0) * 0.7)), 6, -1):
            font = ImageFont.load_default(size)
            if draw.textlength(text, font=font) <= x1 - x0 - 6:
                draw.text(((x0 + x1) / 2, (y0 + y1) / 2), text, font=font, fill=(255, 255, 255), anchor="mm")
                break
    return np.asarray(image).copy()


def encode(pixels: np.ndarray, fmt: str) -> bytes:
    """A brand-new file: no metadata, layer, thumbnail or byte of the original can survive."""
    buffer = io.BytesIO()
    image = Image.fromarray(pixels)
    if fmt == "jpeg":
        image.save(buffer, "JPEG", quality=92, subsampling=0)
    elif fmt == "webp":
        image.save(buffer, "WEBP", quality=92, method=4)
    else:
        image.save(buffer, "PNG", compress_level=6)
    return buffer.getvalue()
