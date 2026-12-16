"""Arabic lines. The default recogniser reads Latin letters only, so a second one is used for lines it cannot read.

The Arabic model is good at words and poor at the digits or passwords next to them. A line is therefore cut at its
spaces: Arabic words keep the reading of the Arabic model, everything else is read again by the default recogniser.
Pictures show Arabic from right to left: the text returned here is in logical order, as it would be typed.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass

import cv2
import numpy as np

from app.core.config import settings
from app.core.errors import EngineUnavailable
from app.detectors.document import Box

HEIGHT = 48  # input height of the model
STRETCH = 1.5  # wider letters: fewer are lost in small text
LETTER = re.compile(r"[\u0620-\u064A]")
INDIC = re.compile(r"[\u0660-\u0669\u06F0-\u06F9]")
_MARKS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u0640\u200E\u200F\u202A-\u202E\u2066-\u2069]")  # vowels, stretch, direction
_LINK = re.compile(r"[\s:;=\-–—>]+$")
Latin = Callable[[np.ndarray], tuple[str, float]]


def model_path():
    return settings.models_dir / "ocr-arabic" / "arabic_PP-OCRv5_rec_mobile.onnx"


@dataclass(frozen=True)
class Word:
    text: str
    box: Box  # inside the crop
    score: float


class ArabicReader:
    def __init__(self) -> None:
        self._session = None
        self._chars: list[str] = []
        self._lock = threading.Lock()

    def available(self) -> bool:
        return model_path().exists()

    def _load(self):
        with self._lock:
            if self._session is None:
                if not self.available():
                    raise EngineUnavailable("The Arabic reading model is not installed.")
                import onnxruntime as ort

                options = ort.SessionOptions()
                options.intra_op_num_threads = settings.ocr_threads
                options.inter_op_num_threads = 1
                options.log_severity_level = 3
                session = ort.InferenceSession(str(model_path()), options, providers=["CPUExecutionProvider"])
                self._chars = ["", *session.get_modelmeta().custom_metadata_map["character"].splitlines(), " "]
                self._session = session
        return self._session

    def decode(self, crop: np.ndarray) -> list[tuple[str, float, float]]:
        """(character, horizontal position in the crop, score), from left to right."""
        session = self._load()
        h, w = crop.shape[:2]
        width = max(16, int(np.ceil(HEIGHT * w / h * STRETCH)))
        x = cv2.resize(crop, (width, HEIGHT), interpolation=cv2.INTER_LINEAR if h < HEIGHT else cv2.INTER_AREA)
        x = (x.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        probs = session.run(None, {session.get_inputs()[0].name: x})[0][0]
        best = probs.argmax(1)
        keep = np.flatnonzero((best != 0) & np.r_[True, best[1:] != best[:-1]])
        step = w / len(best)
        return [(self._chars[best[i]], (i + 0.5) * step, float(probs[i, best[i]])) for i in keep]

    def read(self, crop: np.ndarray, latin: Latin) -> list[Word]:
        """Words of the line in logical order. Empty when the line holds no Arabic."""
        decoded = self.decode(crop)
        spaces = [c[1] for c in decoded if c[0].isspace()]
        chars = [c for c in decoded if not c[0].isspace()]
        letters = [c for c in chars if LETTER.match(c[0])]
        if len(letters) < 2 and not any(INDIC.match(c[0]) for c in chars):
            return []
        if chars and np.mean([c[2] for c in chars]) < 0.55:
            return []
        h = crop.shape[0]
        runs: list[list] = []  # [is Arabic, x0, x1, characters]
        parts = []
        for x0, x1 in ink_groups(crop):
            inside = [c for c in chars if x0 - 0.1 * h <= c[1] <= x1 + 0.1 * h]
            count = sum(LETTER.match(c[0]) is not None for c in inside)
            if count == 1 and len(inside) == 1 and inside[0][0] == "ن" and x1 - x0 < 0.35 * h:  # two dots, one above the other
                inside, count = [(":", inside[0][1], 0.6)], 0
            parts.append([count > 0 and 2 * count >= sum(c[0].isalpha() for c in inside), x0, x1, inside, count])
        for i in range(1, len(parts) - 1):  # the letter l of a Latin word looks like an alef
            if parts[i][4] == 1 and not parts[i - 1][0] and not parts[i + 1][0]:
                parts[i][0] = False
        for arabic, x0, x1, inside, _ in parts:
            # Some Arabic letters do not join: a small gap is a space only if the model read one.
            glued = runs and arabic and runs[-1][0] and x0 - runs[-1][2] < 0.3 * h and not any(runs[-1][2] - 0.1 * h <= s <= x0 + 0.1 * h for s in spaces)
            if runs and (glued or not (arabic or runs[-1][0])):  # "20 123 456" is one value
                runs[-1][2] = x1
                runs[-1][3] += inside
            else:
                runs.append([arabic, x0, x1, inside])
        words: list[Word] = []
        for i, (arabic, x0, x1, inside) in reversed(list(enumerate(runs))):
            if not inside and x1 - x0 < 0.35 * h and 0 < i < len(runs) - 1 and runs[i - 1][0] and runs[i + 1][0]:
                continue  # dots between two words
            box = (float(x0), 0.0, float(x1), float(h))
            if arabic:
                words += self._arabic_word(inside, box, crop, latin)
            else:
                words += self._other(inside, box, crop, latin)
        return words

    def _arabic_word(self, inside: list, box: Box, crop: np.ndarray, latin: Latin) -> list[Word]:
        """A chunk with Arabic letters. Digits glued to them ("الوطنية:0961") are cut out."""
        text = _clean(inside)
        m = re.search(r"[0-9\u0660-\u0669A-Za-z+#@]{3,}", text)
        if not m or not LETTER.search(text[: m.start()]):
            return [Word(_ltr_runs(text), box, float(np.mean([c[2] for c in inside])))] if text else []
        cut = [c for c in inside if LETTER.match(c[0])]
        edge = min(c[1] for c in cut) - 0.12 * crop.shape[0]
        head = [c for c in inside if c[1] >= edge]
        tail = [c for c in inside if c[1] < edge]
        return [Word(_clean(head), (edge, box[1], box[2], box[3]), float(np.mean([c[2] for c in head])))] + (
            self._other(tail, (box[0], box[1], edge, box[3]), crop, latin) if edge > box[0] + 2 else [])

    def _other(self, inside: list, box: Box, crop: np.ndarray, latin: Latin) -> list[Word]:
        h, width = crop.shape[0], box[2] - box[0]
        own = "".join(c[0] for c in inside)
        if width < 0.35 * h:  # a colon or a dash alone
            return [Word(own or ":", box, 0.6)] if not own or not own.isalnum() else [Word(own, box, 0.8)]
        margin = int(0.15 * h)
        part = crop[:, max(0, int(box[0]) - margin) : int(box[2]) + margin]
        if INDIC.search(own):
            again = self.decode(part)
            text, score = "".join(c[0] for c in again).strip(), float(np.mean([c[2] for c in again])) if again else 0.0
            text, score = (text, score) if sum(c.isdigit() for c in text) >= sum(c.isdigit() for c in own) else (own, 0.7)
        else:
            text, score = latin(part)
            text = text.strip()
            if not text or (score < 0.5 and own):
                text, score = own, 0.6
        if not text:
            return []
        # ":" stands on the right of the value in the picture, and before it in the sentence.
        link = _LINK.search(text)
        if link and link.start():
            at = box[0] + width * link.start() / len(text)
            return [Word(link.group().strip(), (at, box[1], box[2], box[3]), score), Word(text[: link.start()], (box[0], box[1], at, box[3]), score)]
        return [Word(text, box, score)]


def _clean(characters: list) -> str:
    """Without vowel signs, and without the alef that a widened picture makes the model read twice."""
    return re.sub("ا{2,}", "ا", _MARKS.sub("", "".join(c[0] for c in reversed(characters))))


def _ltr_runs(text: str) -> str:
    """Digits inside an Arabic word were reversed with it."""
    return re.sub(r"[0-9A-Za-z\u0660-\u0669](?:[0-9A-Za-z\u0660-\u0669./,\-]*[0-9A-Za-z\u0660-\u0669])?", lambda m: m.group()[::-1], text)


def ink_groups(crop: np.ndarray) -> list[tuple[int, int]]:
    """Horizontal extent of the groups of ink separated by a space."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).astype(np.int16)
    contrast = np.abs(gray - np.median(gray))
    if contrast.max() < 20:
        return []
    ink = np.flatnonzero((contrast > 0.35 * contrast.max()).any(axis=0))
    if not len(ink):
        return []
    cuts = np.flatnonzero(np.diff(ink) > max(2, 0.13 * crop.shape[0]))
    starts, ends = np.r_[ink[0], ink[cuts + 1]], np.r_[ink[cuts], ink[-1]]
    return [(int(a), int(b) + 1) for a, b in zip(starts, ends, strict=True)]


arabic_reader = ArabicReader()
