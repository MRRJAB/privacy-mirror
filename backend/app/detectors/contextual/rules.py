"""Contextual intelligence: column headers, field labels, document domain and public/private hints."""

from __future__ import annotations

import re

from app.detectors.document import Segment, Span, TextDocument
from app.detectors.pii.patterns import DATE, Rule, labelled_spans
from app.models.schemas import Category as C
from app.models.schemas import ConfidenceKind as K
from app.models.schemas import DocumentContext, Severity

SOURCE = "context_rules"

_CUR = r"(?:[$€£]|USD|EUR|GBP|CHF|TND)"
_NUM = r"\d[\d ,.'’]*(?:[kKmM]\b)?"
_MONEY = (
    rf"(?:{_CUR} ?{_NUM}|{_NUM} ?{_CUR}|\d{{1,3}}(?:[ ,.'’]\d{{3}})+(?:[.,]\d{{2}})?|\d{{4,9}}(?:[.,]\d{{2}})?)"
    r"(?: ?/ ?(?:year|yr|month|mo|an|mois))?"
)
_PERSON = (
    r"(?:(?:Mr|Mrs|Ms|Dr|Prof|M|Mme|Herr|Frau)\.? )?[A-ZÀ-Ý][\w'’\-]+"
    r"(?:(?: [A-Z]\.)? (?:(?:de|van|von|der|el|al|ben|bin|da|di|la|le) ){0,2}[A-ZÀ-Ý][\w'’\-]+){0,3}"
)
_ORG = r"[A-Z0-9][\w&'’.\-]*(?: [A-Z0-9&][\w&'’.\-]*){0,4}"
_PHRASE = r"[^\n:;|]{3,80}"

SALARY_LABEL = (
    r"(?:(?:annual|base|gross|net|monthly|current|new)? ?(?:salary|salaire|gehalt)(?: (?:brut|net|annuel|mensuel)){0,2}"
    r"|compensation|remuneration|\bwages?\b|\bbonus\b|pay rate)"
)
AMOUNT_LABEL = (
    r"(?:(?:available|current|account|closing|opening)? ?balance|solde|kontostand|net worth|credit limit|revenue"
    r"|turnover|chiffre d.affaires|deal value|contract value|profit|margin|\bmrr\b|\barr\b|amount)"
)
NAME_LABEL = (
    r"(?:(?:full|first|last|customer|employee|patient|account|contact|beneficiary|card ?holder|holder)? ?\bnames?\b"
    r"|name on (?:the )?card|\bnom(?: complet)?\b|\bprenom\b|cardholder|account holder|card holder|beneficiary|beneficiaire|titulaire"
    r"|\bemployee\b|\bpatient\b|\bcontact\b|\bmanager\b|\bassignee\b|\breporter\b|\battendees?\b|\bsigned by\b|\bowner\b)"
)
CLIENT_LABEL = r"(?:\bclients?\b|\bcustomer\b|\bkunde\b|\baccount name\b|\bcompany\b)"
MEDICAL_LABEL = (
    r"(?:diagnos(?:is|tic|e)|treatment|traitement|medications?|medicaments?|prescription|allerg(?:y|ies)"
    r"|blood (?:type|group)|symptoms?|medical history|condition|patient id|\bmrn\b|medical record(?: number)?"
    r"|lab results?|\bhba[1i]c\b)"
)
PROJECT_LABEL = r"(?:project(?: name| codename)?|projet|code ?name|unreleased|roadmap item)"

# Labels followed by a value on the same row.
_FIELD_RULES: list[Rule] = [
    (C.SALARY, re.compile(SALARY_LABEL, re.I), re.compile(_MONEY), 0.9, "Amount next to a salary label"),
    (C.FINANCIAL_AMOUNT, re.compile(AMOUNT_LABEL, re.I), re.compile(_MONEY), 0.75, "Amount next to a financial label"),
]
# These need an explicit separator, otherwise ordinary sentences would match.
_STRICT = [
    (c, re.compile(rf"(?<![A-Za-z]){label}[ \t]{{0,2}}(?::|[ \t]{{3}})[ \t]{{0,24}}", re.I), re.compile(value), conf, why)
    for c, label, value, conf, why in [
        (C.PERSON_NAME, NAME_LABEL, _PERSON, 0.88, "Name next to a person label"),
        (C.CLIENT_NAME, CLIENT_LABEL, _ORG, 0.8, "Name next to a client label"),
        (C.MEDICAL, MEDICAL_LABEL, _PHRASE, 0.88, "Value next to a medical label"),
        (C.PROJECT_NAME, PROJECT_LABEL, _ORG, 0.7, "Name next to a project label"),
    ]
]

_UNIT = r"(?: \(?[A-Z€$£/ ]+\)?)?"
# Column headers: the whole segment must be the header.
_COLUMNS: list[Rule] = [
    (c, re.compile(header + r"\s*:?", re.I), re.compile(value), conf, why)
    for c, header, value, conf, why in [
        (C.SALARY, SALARY_LABEL + _UNIT, _MONEY, 0.88, "Amount in a salary column"),
        (C.FINANCIAL_AMOUNT, AMOUNT_LABEL + _UNIT, r"[-+]?\s?" + _MONEY, 0.7, "Amount in a financial column"),
        (C.PERSON_NAME, NAME_LABEL, _PERSON, 0.85, "Name in a person column"),
        (C.CLIENT_NAME, CLIENT_LABEL, _ORG, 0.75, "Name in a client column"),
        (C.DATE_OF_BIRTH, r"(?:date of birth|birth ?date|d\.?o\.?b\.?|date de naissance|geburtsdatum)", DATE, 0.9,
         "Date in a birth-date column"),
        (C.MEDICAL, MEDICAL_LABEL, _PHRASE, 0.85, "Value in a medical column"),
        (C.ID_NUMBER,
         r"(?:passport|ssn|national id|employee id|matricule|social security)(?: (?:no|number))?\.?",
         r"[A-Z0-9][A-Z0-9 \-]{4,20}", 0.85, "Identifier in an identity column"),
        (C.CREDIT_CARD, r"(?:cvv2?|cvc2?|security code|cryptogramme|card verification(?: code)?)", r"\d{3,4}", 0.88,
         "Verification code under its label"),
        (C.CREDIT_CARD, r"(?:(?:credit |debit )?card(?: (?:no|number))?\.?|numero de carte|kartennummer)",
         r"\d[\d -]{11,22}", 0.85, "Number under a payment-card label"),
        (C.BANK_ACCOUNT, r"(?:account(?: (?:no|number))?|compte|konto)\.?", r"[\dX*•][\dX*•\- ]{5,24}", 0.8,
         "Number in an account column"),
        (C.ADDRESS, r"(?:(?:home|postal|billing|shipping)? ?address|adresse|anschrift)", r"(?!(?i:total)\b|.*(?:[$€£]|EUR|USD|GBP)).{8,90}", 0.8,
         "Text in an address column"),
        (C.PHONE, r"(?:phone|tel|telephone|mobile|telefon)(?: (?:no|number))?\.?", r"\+?[\d(][\d ().\-]{6,18}", 0.88,
         "Number in a phone column"),
        (C.PASSWORD, r"(?:password|passwd|mot de passe|passwort)", r"\S{4,64}", 0.85, "Value in a password column"),
        (C.API_KEY, r"(?:(?:client |api )?secret|secret (?:access )?key|(?:api|access|private) key|(?:access |api |auth )?token)",
         r"(?=\S*\d)(?=\S*[A-Za-z])\S{12,256}", 0.85, "Value in a credential column"),
        (C.PROJECT_NAME, PROJECT_LABEL, _ORG, 0.7, "Name in a project column"),
    ]
]
_OTHER_HEADER = re.compile(
    r"(?:id|date|status|department|role|title|type|notes?|e.?mail|city|country|category|position|team|start|end|"
    r"description|reference|iban|stage|actions?|priority|subject|age|gender|contact|order|next step|reason|source|version|value|domain|path|key|size|expires|expiry|quantity|price|total|hours|company"
    r"|secret|key name|key id|last used|created|job title)\s*:?",
    re.I,
)

MARKING = re.compile(
    r"\b(?:strictly |highly )?confidential\b|\binternal (?:use )?only\b"
    r"|\bdo not (?:share|distribute|forward)\b|\bnot for distribution\b|\bunder nda\b|\btop secret\b"
    r"|\bconfidentiel(?:le)?\b|\bvertraulich\b",
    re.I,
)

_DOMAINS = {
    "hr": r"salary|employee|payroll|human resources|\bhr\b|hire date|onboarding|salaire|gehalt|compensation|matricule",
    "healthcare": r"patient|diagnos|medical|clinic|hospital|prescription|blood|treatment|physician|allerg|\bmrn\b",
    "banking": r"\biban\b|account|balance|transaction|transfer|\bbic\b|\bswift\b|beneficiary|card number|withdrawal",
    "developer": r"api ?key|token|secret|localhost|\bgit\b|import |const |def |npm |docker|export |database url|http",
}
_DOMAIN_RX = {k: re.compile(v, re.I) for k, v in _DOMAINS.items()}

ROLE_ACCOUNT = re.compile(
    r"(?:support|info|contact|hello|sales|help|press|media|noreply|no-reply|careers|jobs|security|billing|team|office"
    r"|service|newsletter)(?:[+.\-][^@]*)?@",
    re.I,
)


def classify(doc: TextDocument) -> DocumentContext:
    """Two distinct cue words are required, so one stray word never changes the document domain."""
    hits = {name: len({m.group().lower() for m in rx.finditer(doc.shadow)}) for name, rx in _DOMAIN_RX.items()}
    best = max(hits, key=lambda name: hits[name])
    return DocumentContext(
        domain=best if hits[best] >= 2 else "general", marked_confidential=bool(MARKING.search(doc.text))
    )


def _is_header(label: str) -> bool:
    return bool(_OTHER_HEADER.fullmatch(label)) or any(rule[1].fullmatch(label) for rule in _COLUMNS)


def _cell_under(head: Segment, row: list[Segment]) -> Segment | None:
    """The cell that is left-, right- or centre-aligned with the header, or that clearly overlaps it."""
    width = max(head.x1 - head.x0, 1.0)
    best, best_gap = None, float("inf")
    for seg in row:
        overlap = min(seg.x1, head.x1) - max(seg.x0, head.x0)
        if overlap <= 0:
            continue
        gap = min(abs(seg.x0 - head.x0), abs(seg.x1 - head.x1), abs((seg.x0 + seg.x1) - (head.x0 + head.x1)) / 2)
        if gap < 0.8 * width and gap < best_gap:
            best, best_gap = seg, gap
    return best


def _columns(doc: TextDocument) -> list[Span]:
    """Relate each header cell to the cells below it. Also covers form cards, where the label sits above the value."""
    out: list[Span] = []
    rows = doc.rows()
    for r, row in enumerate(rows):
        for head in row:
            label = doc.shadow[head.start : head.end].strip()
            rule = next((x for x in _COLUMNS if x[1].fullmatch(label)), None)
            if rule is None:
                continue
            category, _, value_rx, conf, why = rule
            misses, last, pitch = 0, head, 0.0
            for below in rows[r + 1 :]:
                cell = _cell_under(head, below)
                if cell is not None:
                    # Rows of a table are evenly spaced. A wider gap means a form card ended and a new label follows.
                    gap, last = cell.y - last.y, cell
                    if pitch and gap > 1.35 * pitch:
                        break
                    pitch = pitch or gap
                if cell is not None and _is_header(doc.shadow[cell.start : cell.end].strip()):
                    break
                text = doc.segment_text(cell) if cell else ""
                m = value_rx.match(text) if cell else None
                if cell and m and len(m.group().strip()) >= 0.6 * len(text):
                    out.append(Span(cell.start, cell.end, category, conf, K.CONTEXT, SOURCE, why))
                    misses = 0
                    continue
                misses += 1
                if misses > 1:
                    break
    return out


def detect(doc: TextDocument) -> list[Span]:
    out = list(labelled_spans(doc, _FIELD_RULES, SOURCE))
    for category, label, value, conf, why in _STRICT:
        for m in label.finditer(doc.shadow):
            v = value.match(doc.text, m.end())
            if v and not _is_header(doc.shadow[v.start() : v.end()].strip()):
                out.append(Span(v.start(), v.start() + len(v.group().rstrip()), category, conf, K.CONTEXT, SOURCE, why))
    out.extend(_columns(doc))
    for m in MARKING.finditer(doc.text):
        out.append(Span(m.start(), m.end(), C.CONFIDENTIAL_MARKING, 0.9, K.PATTERN, SOURCE,
                        "The document carries a confidentiality marking"))
    return out


_PERSONAL = {C.PERSON_NAME, C.EMAIL, C.PHONE, C.ADDRESS, C.DATE_OF_BIRTH, C.ID_NUMBER}


def adjust(category: C, value: str, severity: Severity, context: DocumentContext) -> tuple[Severity, str | None]:
    """Raise or lower a severity using the context. Credentials are never lowered."""
    if category is C.EMAIL and ROLE_ACCOUNT.match(value.replace(" ", "")):
        return Severity.LOW, "generic role mailbox, probably public"
    if category in _PERSONAL and severity.rank < Severity.HIGH.rank:
        if context.domain in ("hr", "healthcare"):
            return Severity.HIGH, f"personal data in a document that looks like {context.domain} material"
        if context.marked_confidential:
            return Severity.HIGH, "personal data in a document marked confidential"
    return severity, None
