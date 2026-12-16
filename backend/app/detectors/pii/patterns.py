"""Deterministic detection of personal and financial data."""

from __future__ import annotations

import re
from collections.abc import Iterator

from app.detectors.document import Span, TextDocument
from app.detectors.pii.validators import IBAN_LENGTHS, iban_ok, luhn_ok, nir_ok
from app.models.schemas import Category as C
from app.models.schemas import ConfidenceKind as K

SOURCE = "pii_rules"

# Possessive quantifiers and bounded parts keep these expressions linear on hostile input (see the ReDoS test).
EMAIL = re.compile(r"(?<![\w.+\-])[\w.+\-]{1,64}+ ?@ ?[\w\-]{1,63}(?:\.[\w\-]{1,63}){0,6}\.[A-Za-z]{2,12}\b")
# A screenshot often cuts an address at its right edge: "name@exam" at the end of a line.
EMAIL_CUT = re.compile(r"(?<![\w.+\-])[\w+\-]{1,40}\.[\w.+\-]{1,40}@[\w\-]{2,40}\.?$", re.M)
IBAN = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}[0-9OI]{2}(?: ?[A-Z0-9]){11,32}(?![A-Za-z0-9])")
CARD = re.compile(r"(?<![\d.,])\d(?:[ \-]?\d){12,18}(?!\d|[.,]\d)")
PHONE = re.compile(
    r"(?<![\w.+/\-])(?:"
    r"(?:\+|00)\d{1,3}[ .\-]?(?:\(0?\d{1,4}\)[ .\-]?)?\d{1,4}(?:[ .\-]?\d{2,4}){2,5}"
    r"|0\d(?:[ .\-]\d{2}){4}"
    r"|0[1-9]\d{8}"
    r"|\(\d{3}\) ?\d{3}[ \-]\d{4}"
    r"|\d{3}-\d{3}-\d{4}"
    r")(?![\w\-]|\.\d)"
)
US_SSN = re.compile(r"(?<![\d\-])(?!000|666|9)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d\-])")
NIR = re.compile(r"(?<!\d)[12] ?\d{2} ?(?:0[1-9]|1[0-2]|[2-9]\d) ?\d{2} ?\d{3} ?\d{3} ?\d{2}(?!\d)")
PLATE_FR = re.compile(r"(?<![\w\-])[A-HJ-NP-TV-Z]{2}[- ]\d{3}[- ][A-HJ-NP-TV-Z]{2}(?![\w\-])")
_POSTCODE = r"(?:,? +(?:(?:Apt|Suite|Unit)\.? ?\w+,? +)?[^\n:;|]{0,12}?\b\d{4,5}\b(?: +[A-Z][\w\-]+){0,3})?"
ADDRESS_EN = re.compile(
    r"\b\d{1,5}[A-D]?,? +(?:[A-Z][\w'.\-]+ +){1,4}"
    r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Square|Terrace)\b\.?"
    + _POSTCODE
)
ADDRESS_FR = re.compile(
    r"\b\d{1,4}(?: ?(?:bis|ter))?,? +"
    r"(?:[Rr]ue|[Aa]venue|[Bb]oulevard|[Bb]d|[Aa]ll[ée]e|[Pp]lace|[Cc]hemin|[Qq]uai|[Ii]mpasse|[Cc]ours|[Rr]oute)"
    r"(?: +[\w'’\-]+){1,6}" + _POSTCODE
)
ADDRESS_DE = re.compile(
    r"\b[A-ZÄÖÜ][\w\-]*(?:straße|strasse|str\.|weg|platz|allee|gasse) +\d{1,4} ?[a-z]?\b"
    r"(?:, *\d{5} +[A-ZÄÖÜ][\w\-]+)?"
)
DATE = (
    r"(?:\d{1,2}[/.\-]\d{1,2}[/.\-](?:\d{4}|\d{2})|\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}(?:st|nd|rd|th|er)?\.? +[A-Za-zéûäÉ]{3,9}\.?,? +\d{4}|[A-Z][a-z]{2,8}\.? +\d{1,2},? +\d{4})"
)

# Values that only become sensitive next to a label. Labels are searched in the OCR-tolerant shadow text.
_SEP = re.compile(r"[ \t]{0,3}(?:n°|no\.?|#|is |est |ist )?[ \t]{0,3}[:=#]?[ \t]{0,24}", re.I)
_DOC_LABEL = (
    r"(?:passport|passeport|reisepass|national id|id card|identity card|carte d.identite|cni|driver.?s? licen[cs]e"
    r"|permis|ssn|social security|securite sociale|tax id|employee id|matricule|personalausweis)"
    r"(?: (?:no|number|numero|num|nr))?"
)
_LABELLED_RAW: list[tuple[C, str, str, float, str]] = [
    (C.DATE_OF_BIRTH,
     r"(?:date of birth|birth ?date|\bd\.?o\.?b\b\.?|born(?: on)?|\bnee? le|date de naissance|geburtsdatum|geboren am)",
     DATE, 0.95, "Date next to a birth-date label"),
    (C.ID_NUMBER, _DOC_LABEL, r"(?=[A-Z0-9 \-]*\d)[A-Z0-9](?:[A-Z0-9\-]| (?=\d)){4,20}", 0.85,
     "Identifier next to an identity-document label"),
    (C.BIC, r"(?:\bbic\b(?: ?/ ?swift)?|\bswift\b(?: code)?)",
     r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b", 0.95, "Bank identifier code next to a BIC/SWIFT label"),
    (C.BANK_ACCOUNT,
     r"(?:account (?:number|no\.?)|acct\.?(?: no\.?)?|numero de compte|compte n|kontonummer|routing(?: number)?|sort code)",
     r"(?=[\dX*•\- ]*\d{2})[\dX*•](?:[\dX*•\-]| (?=[\dX*•])){4,24}", 0.9, "Number next to a bank-account label"),
    (C.CREDIT_CARD, r"(?:card (?:number|no\.?)|credit card|debit card|numero de carte|kartennummer|\bpan\b)",
     r"\d(?:[ \-]?\d){11,18}", 0.85, "Number next to a payment-card label"),
    (C.CREDIT_CARD, r"(?:\bcvv2?\b|\bcvc2?\b|security code|cryptogramme)", r"\d{3,4}\b", 0.9,
     "Card verification code next to its label"),
    (C.PHONE, r"(?:phone|\btel\b\.?|telephone|mobile|\bcell\b|\bfax\b|portable|handy|telefon)",
     r"\+?\(?\d(?:[ .\-()]{0,2}\d){6,14}", 0.9, "Number next to a phone label"),
    (C.LICENSE_PLATE,
     r"(?:licen[cs]e plate|\bplate\b(?: no\.?| number)?|registration (?:no\.?|number|plate)|immatriculation|kennzeichen)",
     r"(?=[A-ZÄÖÜ0-9 \-]*\d)[A-ZÄÖÜ0-9]{1,4}(?:[ \-][A-ZÄÖÜ0-9]{1,4}){0,3}", 0.85,
     "Registration next to a vehicle-plate label"),
    (C.ADDRESS, r"(?:(?:home|postal|billing|shipping|street|mailing|delivery)? ?address|adresse|anschrift|domicile)",
     r"\d{1,5}[^\n:;|]{6,70}", 0.8, "Text next to an address label"),
]
Rule = tuple[C, re.Pattern[str], re.Pattern[str], float, str]
LABELLED: list[Rule] = [(c, re.compile(lb, re.I), re.compile(v), conf, why) for c, lb, v, conf, why in _LABELLED_RAW]
_DIGIT_FIX = str.maketrans({"O": "0", "I": "1"})


def labelled_spans(doc: TextDocument, rules: list[Rule], source: str) -> Iterator[Span]:
    for category, label, value, conf, why in rules:
        for m in label.finditer(doc.shadow):
            sep = _SEP.match(doc.text, m.end())
            pos = sep.end() if sep else m.end()
            v = value.match(doc.text, pos)
            if v:
                end = v.start() + len(v.group().rstrip(" -,."))
                yield Span(v.start(), end, category, conf, K.CONTEXT, source, why)


def _iban_spans(doc: TextDocument) -> Iterator[Span]:
    for m in IBAN.finditer(doc.text):
        raw = m.group()
        wanted = IBAN_LENGTHS.get(raw[:2])
        if not wanted:
            continue
        # The greedy match may swallow the next words: keep exactly the registered number of characters.
        count, end = 0, len(raw)
        for i, ch in enumerate(raw):
            count += ch != " "
            if count == wanted:
                end = i + 1
                break
        if count < wanted - 3:
            continue
        value = raw[:end]
        if any(iban_ok(v) for v in (value, value[:2] + value[2:4].translate(_DIGIT_FIX) + value[4:],
                                    value[:2] + value[2:].translate(_DIGIT_FIX))):
            yield Span(m.start(), m.start() + end, C.IBAN, 0.99, K.CHECKSUM, SOURCE,
                       "IBAN with a valid mod-97 checksum")
        elif sum(c.isdigit() for c in value) >= 10:
            yield Span(m.start(), m.start() + end, C.IBAN, 0.7, K.PATTERN, SOURCE,
                       "IBAN format, but the checksum does not match (typo, fake or OCR error)")


def detect(doc: TextDocument) -> list[Span]:
    text = doc.text
    out = list(_iban_spans(doc))

    def add(m: re.Match[str], category: C, conf: float, kind: K, why: str) -> None:
        out.append(Span(m.start(), m.end(), category, conf, kind, SOURCE, why))

    for m in EMAIL.finditer(text):
        add(m, C.EMAIL, 0.95, K.PATTERN, "E-mail address")
    for m in EMAIL_CUT.finditer(text):
        add(m, C.EMAIL, 0.6, K.PATTERN, "E-mail address cut at the edge of the picture")
    accounts = [(s.start, s.end) for s in out]
    for m in CARD.finditer(text):
        if any(start <= m.start() and m.end() <= end for start, end in accounts):
            continue  # one IBAN in ten contains digits that also pass the card checksum
        if luhn_ok(m.group()) and m.group()[0] in "23456":
            add(m, C.CREDIT_CARD, 0.97, K.CHECKSUM, "Payment card number with a valid Luhn checksum")
    for m in PHONE.finditer(text):
        if 8 <= sum(c.isdigit() for c in m.group()) <= 15:
            add(m, C.PHONE, 0.85, K.PATTERN, "Phone number format")
    for m in US_SSN.finditer(text):
        add(m, C.ID_NUMBER, 0.8, K.PATTERN, "US social security number format")
    for m in NIR.finditer(text):
        if nir_ok(m.group()):
            add(m, C.ID_NUMBER, 0.98, K.CHECKSUM, "French social security number with a valid key")
    for m in PLATE_FR.finditer(text):
        add(m, C.LICENSE_PLATE, 0.75, K.PATTERN, "Vehicle registration format")
    for rx in (ADDRESS_EN, ADDRESS_FR, ADDRESS_DE):
        for m in rx.finditer(text):
            add(m, C.ADDRESS, 0.8, K.PATTERN, "Postal address format")
    out.extend(labelled_spans(doc, LABELLED, SOURCE))
    return out
