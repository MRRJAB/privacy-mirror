"""Text made comparable: no case, accent or usual OCR confusion. Every function keeps the length of the text."""

from __future__ import annotations

import unicodedata
from functools import lru_cache

# Arabic and Persian digits are read as ordinary digits by every detector.
DIGITS = {**{chr(0x660 + i): str(i) for i in range(10)}, **{chr(0x6F0 + i): str(i) for i in range(10)}}
_DIGITS = str.maketrans(DIGITS)

# One character for one character, so that offsets stay valid. 0/O, 1/l/I are what OCR confuses most, and in Arabic the
# letters that differ only by their dots.
FOLD = {"0": "o", "1": "i", "l": "i", "ß": "s", "ى": "ي", "ة": "ه", "ٱ": "ا", "ڪ": "ك", "ک": "ك", "ی": "ي", "ق": "ف", "ن": "ت", "ث": "ت", "°": "o", "º": "o", "œ": "o", "æ": "a", "ø": "o", "ı": "i"}


@lru_cache(maxsize=4096)
def _fold_char(ch: str) -> str:
    base = unicodedata.normalize("NFD", ch)[0]
    low = base.lower()
    low = low if len(low) == 1 else base
    return FOLD.get(low, low)


def fold(text: str) -> str:
    return "".join(map(_fold_char, text))


# Chinese characters that the recognition model sometimes returns for a sign of a Latin line.
DIGITS["二"] = "="
_DIGITS = str.maketrans(DIGITS)


def western_digits(text: str) -> str:
    return text.translate(_DIGITS)
