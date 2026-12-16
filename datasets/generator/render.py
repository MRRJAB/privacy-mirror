"""Draw a template and record the exact rectangle of every synthetic value."""

from __future__ import annotations

import io
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from .values import Values

FONTS = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
THEMES = {
    "light": {"bg": "#ffffff", "fg": "#1f2937", "muted": "#6b7280", "bar": "#e5e7eb", "bubble": "#e0f2fe"},
    "dark": {"bg": "#0f172a", "fg": "#e2e8f0", "muted": "#94a3b8", "bar": "#1e293b", "bubble": "#1e3a5f"},
    "low_contrast": {"bg": "#e9ebee", "fg": "#8d949e", "muted": "#a3a9b2", "bar": "#dfe2e6", "bubble": "#dde3ea"},
}


@dataclass
class Drawing:
    image: Image.Image
    entities: list[dict] = field(default_factory=list)


def font(mono: bool, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"DejaVuSans{'Mono' if mono else ''}{'-Bold' if bold else ''}.ttf"), size)


def synthetic_face(size: int) -> Image.Image:
    """A procedurally drawn head. No real person and no third-party picture is involved."""
    im = Image.new("RGB", (360, 360), (176, 190, 205))
    d = ImageDraw.Draw(im)
    hair, skin = (58, 40, 30), (222, 176, 148)
    d.ellipse((60, 290, 300, 480), fill=(52, 74, 110))
    d.rectangle((150, 240, 210, 310), fill=(196, 148, 120))
    d.ellipse((88, 40, 272, 250), fill=hair)
    d.ellipse((100, 66, 260, 284), fill=skin)
    d.ellipse((92, 40, 268, 120), fill=hair)
    for x in (142, 218):
        d.ellipse((x - 18, 152, x + 18, 172), fill=(250, 250, 250))
        d.ellipse((x - 8, 153, x + 8, 171), fill=(50, 34, 24))
        d.line((x - 20, 138, x + 20, 136), fill=hair, width=6)
    d.line(((178, 165), (172, 206), (190, 208)), fill=(184, 134, 110), width=4)
    d.ellipse((150, 226, 210, 246), fill=(176, 84, 84))
    d.line((150, 236, 210, 236), fill=(120, 50, 54), width=3)
    return im.filter(ImageFilter.GaussianBlur(1.6)).resize((size, size), Image.Resampling.LANCZOS)


class Screen:
    def __init__(self, kind: str, theme: str, size: int, width: int, values: Values):
        self.kind, self.theme, self.size, self.values = kind, THEMES[theme], size, values
        self.font, self.bold = font(kind == "mono", size), font(kind == "mono", round(size * 1.35), bold=True)
        self.step = round(size * (1.75 if kind == "mono" else 2.1))
        self.out = Drawing(Image.new("RGB", (width, 2400), self.theme["bg"]))
        self.draw = ImageDraw.Draw(self.out.image)
        self.draw.rectangle((0, 0, width, size * 2), fill=self.theme["bar"])
        for i, colour in enumerate(("#f87171", "#fbbf24", "#34d399")):
            r = size * 0.35
            cx = size * (1.2 + i * 1.3)
            self.draw.ellipse((cx - r, size - r, cx + r, size + r), fill=colour)
        self.y = size * 3

    def resolve(self, text: str) -> list[tuple[str | None, str]]:
        parts = []
        for piece in re.split(r"(«\w+»)", text):
            if piece.startswith("«"):
                parts.append(getattr(self.values, piece[1:-1])())
            elif piece:
                parts.append((None, piece))
        return parts

    def put(self, x: float, y: float, parts, fnt, fill) -> float:
        for category, text in parts:
            self.draw.text((x, y), text, font=fnt, fill=fill)
            x0, y0, x1, y1 = self.draw.textbbox((x, y), text, font=fnt)
            if category:
                self.out.entities.append({"category": category, "quad": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]})
            x += self.draw.textlength(text, font=fnt)
        return x

    def add_picture(self, im: Image.Image, category: str, x: int, y: int, inner: tuple) -> None:
        """Annotate the sensitive part only: the head without its background, the QR code without its quiet zone."""
        self.out.image.paste(im, (x, y))
        x, y, w, h = x + inner[0] * im.width, y + inner[1] * im.height, inner[2] * im.width, inner[3] * im.height
        self.out.entities.append({"category": category, "quad": [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]})

    def render(self, text: str) -> Drawing:
        w, pad = self.out.image.width, round(self.size * 1.8)
        fg, muted = self.theme["fg"], self.theme["muted"]
        column = 0
        for n, line in enumerate(text.split("\n")):
            if line == "@face":
                side = self.size * 9
                self.add_picture(synthetic_face(side), "FACE", w - side - pad, self.size * 3,
                                 (100 / 360, 66 / 360, 160 / 360, 218 / 360))
            elif line == "@qr":
                import zxingcpp

                code = zxingcpp.create_barcode("https://pay.example.com/i/" + self.values.digits(8),
                                               zxingcpp.BarcodeFormat.QRCode)
                qr = Image.fromarray(np.array(zxingcpp.write_barcode_to_image(code, scale=5))).convert("RGB")
                self.add_picture(qr, "QR_CODE", w - qr.width - pad, self.size * 3, (0.14, 0.14, 0.72, 0.72))
            elif line.startswith("# ") and self.kind != "mono":
                self.put(pad, self.y, self.resolve(line[2:]), self.bold, fg)
                self.y += round(self.step * 1.5)
            elif "\t" in line:
                cells = line.split("\t")
                cw = (w - 2 * pad) / len(cells)
                header = "«" not in line and column == 0
                column = 1
                for i, cell in enumerate(cells):
                    self.put(pad + i * cw, self.y, self.resolve(cell), self.font, muted if header else fg)
                self.y += self.step
                self.draw.line((pad, self.y - self.size * 0.6, w - pad, self.y - self.size * 0.6), fill=self.theme["bar"])
            elif self.kind == "form" and ": " in line:
                label, value = line.split(": ", 1)
                self.put(pad, self.y, [(None, label)], font(False, round(self.size * 0.85)), muted)
                self.put(pad, self.y + self.size * 1.4, self.resolve(value), self.font, fg)
                self.y += round(self.step * 1.75)
            elif self.kind == "chat":
                parts = self.resolve(line)
                length = sum(self.draw.textlength(t, font=self.font) for _, t in parts)
                x = pad if n % 2 == 0 else max(pad, w - pad - length - self.size)
                self.draw.rounded_rectangle((x - self.size * 0.6, self.y - self.size * 0.5, x + length + self.size * 0.6,
                                             self.y + self.size * 1.7), self.size * 0.6, fill=self.theme["bubble"])
                self.put(x, self.y, parts, self.font, fg)
                self.y += round(self.step * 1.4)
            else:
                self.put(pad, self.y, self.resolve(line), self.font, fg)
                self.y += self.step
        bottom = max([self.y] + [max(p[1] for p in e["quad"]) for e in self.out.entities]) + self.size
        self.out.image = self.out.image.crop((0, 0, w, int(bottom)))
        return self.out


DIFFICULTIES = ["normal", "small", "dark", "low_contrast", "jpeg", "tilted", "hidpi", "cropped"]


def make(kind: str, text: str, difficulty: str, values: Values, rng: random.Random) -> tuple[bytes, str, Drawing]:
    theme = {"dark": "dark", "low_contrast": "low_contrast"}.get(difficulty, rng.choice(["light", "dark"]))
    size = {"small": 11, "hidpi": 28}.get(difficulty, rng.choice([15, 16, 18]))
    width = {"small": 900, "hidpi": 2400}.get(difficulty, 1360 if kind in ("mono", "table") else 1200)
    drawing = Screen(kind, theme, size, width, values).render(text)
    im = drawing.image
    if difficulty == "tilted":
        angle = rng.choice([-3, -2, 2, 3])
        center = np.array([im.width / 2, im.height / 2])
        rad = np.deg2rad(angle)
        rot = np.array([[np.cos(rad), np.sin(rad)], [-np.sin(rad), np.cos(rad)]])
        turned = im.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC, fillcolor=THEMES[theme]["bg"])
        shift = np.array([turned.width / 2, turned.height / 2])
        for e in drawing.entities:
            e["quad"] = [tuple(rot @ (np.array(p) - center) + shift) for p in e["quad"]]
        im = turned
    elif difficulty == "cropped":
        # Cut through the longest text value, as a hasty screenshot would.
        texts = [e for e in drawing.entities if e["category"] not in ("FACE", "QR_CODE")]
        if texts:
            longest = max(texts, key=lambda e: e["quad"][1][0] - e["quad"][0][0])
            x0, x1 = longest["quad"][0][0], longest["quad"][1][0]
            im = im.crop((0, 0, int(x0 + 0.75 * (x1 - x0)), im.height))
    if difficulty == "jpeg":
        im = ImageEnhance.Contrast(im).enhance(0.9)
    entities = []
    for e in drawing.entities:
        xs, ys = [p[0] for p in e["quad"]], [p[1] for p in e["quad"]]
        x0, y0, x1, y1 = max(0, min(xs)), max(0, min(ys)), min(im.width, max(xs)), min(im.height, max(ys))
        full = (max(xs) - min(xs)) or 1
        if (x1 - x0) / full >= 0.4:  # values that are almost entirely cut off are no longer identifiable
            entities.append({"category": e["category"],
                             "bounding_box": [round(x0), round(y0), round(x1 - x0), round(y1 - y0)]})
    drawing.image, drawing.entities = im, entities
    buffer = io.BytesIO()
    if difficulty == "jpeg":
        im.save(buffer, "JPEG", quality=38)
        return buffer.getvalue(), "jpg", drawing
    im.save(buffer, "PNG")
    return buffer.getvalue(), "png", drawing
