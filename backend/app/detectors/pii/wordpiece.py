"""WordPiece tokenizer with character offsets (BERT, cased).

Pure Python on purpose: native tokenizer wheels are unsigned and Windows Smart App Control may refuse to load them.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Token:
    id: int
    start: int
    end: int
    first: bool  # first piece of a word


def _is_punct(ch: str) -> bool:
    return (33 <= ord(ch) <= 126 and not ch.isalnum()) or unicodedata.category(ch).startswith("P")


def _is_cjk(ch: str) -> bool:
    cp = ord(ch)
    return 0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF or 0xF900 <= cp <= 0xFAFF


class WordPiece:
    def __init__(self, vocab_file: Path):
        with vocab_file.open(encoding="utf-8") as fh:
            self.vocab = {line.rstrip("\n"): i for i, line in enumerate(fh)}
        self.unk, self.cls, self.sep = self.vocab["[UNK]"], self.vocab["[CLS]"], self.vocab["[SEP]"]

    def encode(self, text: str) -> list[Token]:
        out: list[Token] = []
        i, n = 0, len(text)
        while i < n:
            ch = text[i]
            if ch.isspace() or unicodedata.category(ch) in ("Cc", "Cf"):
                i += 1
                continue
            j = i + 1
            if not (_is_punct(ch) or _is_cjk(ch)):
                while j < n and not (text[j].isspace() or _is_punct(text[j]) or _is_cjk(text[j])):
                    j += 1
            out.extend(self._pieces(text, i, j))
            i = j
        return out

    def _pieces(self, text: str, start: int, end: int) -> list[Token]:
        if end - start > 100:
            return [Token(self.unk, start, end, True)]
        out: list[Token] = []
        at = start
        while at < end:
            stop = end
            while stop > at:
                piece = text[at:stop] if at == start else "##" + text[at:stop]
                if (idx := self.vocab.get(piece)) is not None:
                    out.append(Token(idx, at, stop, at == start))
                    break
                stop -= 1
            else:
                return [Token(self.unk, start, end, True)]
            at = stop
        return out
