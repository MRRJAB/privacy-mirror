"""Validate untrusted image bytes and normalise them to a flat, upright, sRGB pixel array."""

from __future__ import annotations

import io
import warnings
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.core.errors import InvalidFile, TooLarge, UnsupportedFile

ALLOWED = ("PNG", "JPEG", "WEBP")
MIN_SIDE = 8
# We enforce our own limit, from the header and before decoding. Pillow's check stays on as a second barrier.
Image.MAX_IMAGE_PIXELS = settings.max_image_pixels


@dataclass
class LoadedImage:
    pixels: np.ndarray  # H x W x 3, uint8, RGB
    format: str
    warnings: list[str] = field(default_factory=list)

    @property
    def size(self) -> tuple[int, int]:
        return self.pixels.shape[1], self.pixels.shape[0]


def load_image(data: bytes) -> LoadedImage:
    if not data:
        raise InvalidFile("The file is empty.")
    if len(data) > settings.max_image_bytes:
        raise TooLarge(f"The image exceeds the {settings.max_image_bytes // 2**20} MB limit.")
    notes: list[str] = []
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=ALLOWED) as im:
                w, h = im.size
                if w * h > settings.max_image_pixels:
                    raise TooLarge(f"The image exceeds the {settings.max_image_pixels // 10**6} megapixel limit.")
                if min(w, h) < MIN_SIDE:
                    raise InvalidFile(f"The image is too small to analyse (minimum {MIN_SIDE} pixels per side).")
                fmt = im.format or "?"
                if getattr(im, "n_frames", 1) > 1:
                    notes.append("This is an animated or multi-picture file: only the first picture is kept.")
                im.load()
                upright = ImageOps.exif_transpose(im)
                rgb = _to_srgb(upright, notes)
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise TooLarge(f"The image exceeds the {settings.max_image_pixels // 10**6} megapixel limit.") from exc
    except UnidentifiedImageError as exc:
        raise UnsupportedFile("Unsupported or damaged file. Privacy Mirror reads PNG, JPEG and WebP images.") from exc
    except (OSError, SyntaxError, ValueError, EOFError) as exc:
        raise InvalidFile("The image is damaged and could not be decoded completely.") from exc
    return LoadedImage(np.asarray(rgb, dtype=np.uint8).copy(), fmt, notes)


def _to_srgb(im: Image.Image, notes: list[str]) -> Image.Image:
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        # Pixels under a transparent area still hold colour data: flattening removes them for good.
        rgba = im.convert("RGBA")
        # Pale content on a pale background would disappear for the detectors and for the reader, yet stay in the file.
        seen = np.asarray(rgba)
        opaque = seen[seen[..., 3] > 128]
        pale = len(opaque) > 0 and float(np.median(opaque[:, :3].mean(axis=1))) > 160
        dark_content = len(opaque) > 0 and float((opaque[:, :3].mean(axis=1) < 110).mean()) > 0.05
        background, word = ((24, 24, 24, 255), "dark grey") if pale and not dark_content else ((255, 255, 255, 255), "white")
        flat = Image.new("RGBA", rgba.size, background)
        flat.alpha_composite(rgba)
        notes.append(f"Transparency was flattened on {word} so that nothing stays hidden under it.")
        return flat.convert("RGB")
    icc = im.info.get("icc_profile")
    if icc and im.mode in ("RGB", "CMYK"):
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            return ImageCms.profileToProfile(im, source, ImageCms.createProfile("sRGB"), outputMode="RGB")
        except ImageCms.PyCMSError:
            notes.append("The embedded colour profile is invalid and was ignored; colours may differ slightly.")
    return im.convert("RGB")
