"""Pseudonymise text: one stable placeholder per distinct value, structure preserved."""

from __future__ import annotations

import re

from app.core.errors import InvalidFile
from app.models.schemas import Category as C
from app.models.schemas import TextSpan

PLACEHOLDER = {
    C.PERSON_NAME: "PERSON", C.EMAIL: "EMAIL", C.PHONE: "PHONE", C.ADDRESS: "ADDRESS", C.DATE_OF_BIRTH: "BIRTH_DATE",
    C.ID_NUMBER: "ID_NUMBER", C.IBAN: "BANK_ACCOUNT", C.BANK_ACCOUNT: "BANK_ACCOUNT", C.BIC: "BANK_CODE",
    C.CREDIT_CARD: "CARD", C.SALARY: "SALARY", C.FINANCIAL_AMOUNT: "AMOUNT", C.INTERNAL_HOST: "HOST",
    C.SESSION_ID: "SESSION", C.MEDICAL: "MEDICAL", C.CLIENT_NAME: "CLIENT", C.PROJECT_NAME: "PROJECT",
    C.LICENSE_PLATE: "PLATE", C.CONFIDENTIAL_MARKING: "MARKING", C.CUSTOM_KEYWORD: "KEYWORD",
}


def placeholder_type(category: C) -> str:
    return PLACEHOLDER.get(category, "SECRET" if category is not C.MANUAL else "PRIVATE")


def redact_text(text: str, spans: list[TextSpan]) -> tuple[str, dict[str, int]]:
    ordered = sorted(spans, key=lambda s: (s.start, -s.end))
    if any(s.end > len(text) or s.start >= s.end for s in ordered):
        raise InvalidFile("A selected range is outside the text.")
    names: dict[tuple[str, str], str] = {}
    counts: dict[str, int] = {}
    numbers: dict[str, int] = {}
    # A text that was already protected contains placeholders: never give the same one to somebody else.
    taken = set(re.findall(r"\[[A-Z_]+_\d{3,}\]", text))
    out, pos = [], 0
    for span in ordered:
        if span.end <= pos:
            continue
        start = max(span.start, pos)  # overlapping selections: never leave the uncovered tail visible
        kind = placeholder_type(span.category)
        key = (kind, re.sub(r"\s+", " ", text[start : span.end]).strip().casefold())
        if key not in names:
            counts[kind] = counts.get(kind, 0) + 1
            numbers[kind] = numbers.get(kind, 0) + 1
            while f"[{kind}_{numbers[kind]:03d}]" in taken:
                numbers[kind] += 1
            names[key] = f"[{kind}_{numbers[kind]:03d}]"
        if start > span.start and out:
            out.append(names[key])
        else:
            out += [text[pos:start], names[key]]
        pos = span.end
    out.append(text[pos:])
    return "".join(out), counts
