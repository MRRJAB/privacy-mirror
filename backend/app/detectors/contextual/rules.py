"""Contextual intelligence: kind of document, confidentiality markings and public/private hints."""

from __future__ import annotations

import re

from app.detectors.document import Span, TextDocument
from app.models.schemas import Category as C
from app.models.schemas import ConfidenceKind as K
from app.models.schemas import DocumentContext, Severity

SOURCE = "context_rules"

MARKING = re.compile(
    r"\b(?:strictly |highly )?confidential\b|\binternal (?:use )?only\b"
    r"|\bdo not (?:share|distribute|forward)\b|\bnot for distribution\b|\bunder nda\b|\btop secret\b"
    r"|\b(?:strictement )?confidentiel(?:le)?s?\b|\b(?:à )?usage interne\b|\bdiffusion restreinte\b|\bne pas diffuser\b|\bsecret professionnel\b"
    r"|\b(?:streng )?vertraulich\b|\bnur für den (?:internen|dienst)\w* ?gebrauch\b|\bgeschäftsgeheimnis\b"
    r"|(?<!\w)سري(?: للغاية| جدا)?(?!\w)|(?<!\w)للاستعمال الداخلي(?!\w)",
    re.I,
)

_DOMAINS = {
    "hr": r"salary|employee|payroll|human resources|\bhr\b|hire date|onboarding|compensation|salaire|salarie|matricule|bulletin de paie|ressources humaines"
          r"|gehalt|lohn|mitarbeiter|personalabteilung|personalnummer|الراتب|الموظف|الموارد البشرية",
    "healthcare": r"patient|diagnos|medical|medecin|clini[ck]|hospital|hopital|prescription|ordonnance|blood|treatment|traitement|physician|allerg|\bmrn\b"
                  r"|arztpraxis|krankenhaus|krankenkasse|befund|medikament|المريض|التشخيص|المستشفى|العلاج|الطبيب",
    "banking": r"\biban\b|\brib\b|account|balance|transaction|transfer|\bbic\b|\bswift\b|beneficiary|card number|withdrawal|\bcompte\b|\bsolde\b|virement|banque"
               r"|konto|uberweisung|\bbank\b|الحساب|الرصيد|البنك",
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


def detect(doc: TextDocument) -> list[Span]:
    return [Span(m.start(), m.end(), C.CONFIDENTIAL_MARKING, 0.9, K.PATTERN, SOURCE, "The document carries a confidentiality marking")
            for m in MARKING.finditer(doc.text)]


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
