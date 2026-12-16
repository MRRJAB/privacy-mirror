"""Translate the detection rules of the engine for the browser edition, so that both editions share one source.

    python scripts/export_web_rules.py      writes frontend/src/web/rules.json and frontend/tests/unit/rules-parity.json

The second file holds what the Python rules answer on invented texts: a unit test checks that the browser answers the same.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.detectors import document, fields, folding  # noqa: E402
from app.detectors.contextual import rules as context  # noqa: E402
from app.detectors.pii import ner, patterns, validators  # noqa: E402
from app.detectors.secrets import patterns as secrets  # noqa: E402
from app.engines.redaction.image import FILL, LABELS  # noqa: E402
from app.engines.risk.score import LIMITS, WEIGHT  # noqa: E402
from app.policies.builtin import BASE_SEVERITY, BUILTIN_POLICIES  # noqa: E402

_UNICODE = {r"[^\W\d_]": r"\p{L}", r"[^\W_]": r"[\p{L}\p{N}]", r"[\W_]": r"[^\p{L}\p{N}]"}
_SYNTAX = set("^$\\.*+?()[]{}|/")


def to_js(pattern: str) -> str:
    """Python `re` source to a JavaScript source for the "u" flag. Handles only what our rules use, and fails on the rest."""
    out: list[str] = []
    groups: list[bool] = []  # one entry per open group: is it inside (?i:...) ?
    i, quantified = 0, False

    def cased(ch: str) -> str:
        return ch + ch.swapcase() if groups and groups[-1] and ch.isalpha() and ch.swapcase() != ch and len(ch.swapcase()) == 1 else ch

    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\":
            nxt = pattern[i + 1]
            out.append({"w": r"[\p{L}\p{N}_]", "W": r"[^\p{L}\p{N}_]"}.get(nxt) or (f"\\{nxt}" if nxt.isalnum() or nxt in _SYNTAX else nxt))
            i, quantified = i + 2, False
        elif ch == "[":
            end, body = i + 1, []
            if pattern[end] == "^":
                body.append("^")
                end += 1
            # JavaScript needs its own names for the letters of every alphabet, and cannot negate them inside a set.
            known = next((k for k in _UNICODE if pattern.startswith(k, i)), None)
            if known:
                out.append(_UNICODE[known])
                i, quantified = i + len(known), False
                continue
            first = True
            while pattern[end] != "]" or first:
                first = False
                c = pattern[end]
                if c == "\\":
                    nxt = pattern[end + 1]
                    if nxt == "W":
                        raise ValueError(f"not translated: {pattern[i : end + 3]}")
                    body.append(r"\p{L}\p{N}_" if nxt == "w" else f"\\{nxt}" if nxt.isalnum() or nxt in _SYNTAX or nxt == "-" else nxt)
                    end += 2
                elif pattern[end + 1] == "-" and pattern[end + 2] != "]":  # a range
                    a, b = c, pattern[end + 2]
                    body.append(f"{a}-{b}")
                    if groups and groups[-1] and a.isalpha():
                        body.append(f"{a.swapcase()}-{b.swapcase()}")
                    end += 3
                else:
                    body.append("\\[" if c == "[" else cased(c))
                    end += 1
            out.append("[" + "".join(body) + "]")
            i, quantified = end + 1, False
        elif pattern.startswith("(?i)", i) and i == 0:
            i = 4  # handled by the caller with the "i" flag
        elif ch == "(":
            m = re.compile(r"\((?:\?(?:P<(?P<name>\w+)>|(?P<i>i):|:|=|!|<=|<!))?").match(pattern, i)
            assert m
            groups.append(bool(m.group("i")) or bool(groups and groups[-1]))
            out.append(f"(?<{m.group('name')}>" if m.group("name") else "(?:" if m.group("i") else m.group())
            i, quantified = m.end(), False
        elif ch == ")":
            groups.pop()
            out.append(ch)
            i, quantified = i + 1, False
        elif ch in "*+?" or (ch == "{" and re.match(r"\{\d+(?:,\d*)?\}", pattern[i:])):
            token = ch if ch != "{" else pattern[i : pattern.index("}", i) + 1]
            if not (quantified and ch == "+"):  # a possessive "+" only saves time: JavaScript has no equivalent
                out.append(token)
            i, quantified = i + len(token), True
        else:
            text = cased(ch)
            out.append(f"[{text}]" if len(text) > 1 else "\\" + ch if ch in "{}]" else ch)
            i, quantified = i + 1, False
    return "".join(out)


def rx(compiled: re.Pattern[str]) -> list[str]:
    flags = "u" + ("i" if compiled.flags & re.I else "") + ("m" if compiled.flags & re.M else "")
    return [to_js(compiled.pattern), flags]


def build() -> dict:
    return {
        "shadow": {chr(k): v for k, v in document._SHADOW.items()},
        "secrets": {
            "tokens": [[c, rx(p), conf, why] for c, p, conf, why in secrets._TOKENS],
            "commands": [[c, rx(p), why] for c, p, why in secrets._COMMANDS],
            **{name: rx(getattr(secrets, attr)) for name, attr in {
                "notAValue": "_NOT_A_VALUE", "pemBegin": "PEM_BEGIN", "pemEnd": "PEM_END",
                "blobLine": "_BLOB_LINE", "rest": "_REST", "generic": "GENERIC", "integrity": "_INTEGRITY", "version": "_VERSION",
                "ipv4": "IPV4", "internalHost": "INTERNAL_HOST", "spoken": "_SPOKEN", "hanging": "_HANGING"}.items()},
        },
        "pii": {
            **{name: rx(getattr(patterns, name.upper())) for name in
               ("email", "email_cut", "iban", "card", "phone", "us_ssn", "nir", "plate_fr", "address_en", "address_fr", "address_de", "mf_tn", "rib_tn",
                "rvnr_de")},
            "ibanLengths": validators.IBAN_LENGTHS,
        },
        "context": {
            "marking": rx(context.MARKING), "roleAccount": rx(context.ROLE_ACCOUNT),
            "domains": {k: rx(v) for k, v in context._DOMAIN_RX.items()},
        },
        "fields": {
            "entities": [{"id": e.id, "category": e.category, "title": e.title, "value": e.value, "confidence": e.confidence, "bare": e.bare,
                          "country": e.country, "check": e.check} for e in fields.ENTITIES.values()],
            "labels": [[key, entity, fields.NAMES[key], fields.SIZES[key]] for key, entity in fields.LABELS.items()],
            "shapes": {k: rx(v) for k, v in fields.SHAPES.items()}, "fold": folding.FOLD, "digits": folding.DIGITS,
            "stop": sorted(fields.STOP), "links": sorted(fields._LINKS), "uses": sorted(fields._USES), "compound": list(fields.COMPOUND), "strong": sorted(fields._STRONG), "wordy": sorted(fields._WORDY), "numeric": sorted(fields.NUMERIC),
            "maxWords": fields.MAX_WORDS, "maxValue": fields.MAX_VALUE, "countries": sorted(validators.COUNTRIES),
            "rx": {name: rx(getattr(fields, attr)) for name, attr in {
                "word": "WORD", "break": "_BREAK", "suffix": "SUFFIX", "tail": "TAIL", "verb": "_VERB", "edge": "_EDGE", "edgeSoft": "_EDGE_SOFT",
                "noInk": "_NO_INK", "end": "_END", "reference": "_REFERENCE", "town": "_TOWN", "group": "_GROUP", "assignment": "_ASSIGNMENT",
                "currency": "_CURRENCY", "broken": "_BROKEN", "uri": "_URI", "numero": "_NUMERO", "call": "_CALL", "constant": "_CONSTANT", "owner": "_OWNER", "currencyWord": "_CURRENCY_WORD", "notAnAddress": "_NOT_AN_ADDRESS"}.items()},
        },
        "names": {"first": sorted(ner.FIRST_NAMES), "ui": sorted(ner._UI), "full": rx(ner.FULL_NAME), "titled": rx(ner.TITLED),
                  "greeting": rx(ner.GREETING), "mailbox": rx(ner.MAILBOX)},
        "severity": BASE_SEVERITY, "weight": WEIGHT, "limits": LIMITS, "labels": LABELS, "fill": FILL,
        "policies": [p.model_dump(mode="json") for p in BUILTIN_POLICIES.values()],
    }


def parity() -> list[dict]:
    """Invented texts with the answer of the Python rules. Names found by the model are left out: the browser has no model."""
    import random

    from app.detectors.document import document_from_text
    from app.engines.detection.fusion import merge_spans
    from datasets.generator.templates import TEMPLATES
    from datasets.generator.values import Values
    from tests.test_fields import CASES, QUIET, TABLES

    texts = []
    for split in ("dev",):
        values = Values(random.Random(5), split)
        for _, _, text in TEMPLATES[split]:
            texts.append(re.sub(r"«(\w+)»", lambda m, v=values: getattr(v, m.group(1))()[1], text))
    texts += [
        "Sure, password:\nWalnut$9710\nthanks", "Router admin / password Walnut%2413", 'password = getpass("Password: ")',
        "docker login -u bot -p Tulip5521 registry.example.com", "mysql -u root -pTulip5521 shop", "wget --user=bot:Tulip5521 https://example.com",
        "tests pass: 12 failed: 3", "tool --token $TOKEN --password \"$PASSWORD\"", "Salaire brut annuel : 48 500 €", "Version 10.2.3.4 of the tool",
        "host 10.20.30.40 and db.prod.internal, then http://localhost:3000", "Dear Anna Kowalski, good morning", "Contact: Mrs Durand",
        "IBAN: DE89 3704 0044 0532 0130 00, BIC: COBADEFFXXX", "Card 4111 1111 1111 1111 exp 12/29, cvv 123", "Total 89.00 EUR",
        "Name\tSalary\tE-mail\nJulie Morel\t48,000 EUR\tjulie@example.com\nPaul Petit\t51,000 EUR\tpaul@example.com",
        "Strictly confidential\nProject: Bluebird\nClient: Acme Corp\nDiagnosis: asthma", "Call 0612345678 or (212) 555-0199",
        "12 rue des Lilas, 75011 Paris", "Kaiserstraße 12, 60311 Frankfurt", "né le 12/04/1985, passport 12AB34567",
    ]
    texts += [*(c[0] for c in CASES), *QUIET, *TABLES]
    out = []
    for text in texts:
        doc = document_from_text(text)
        original = ner._entities
        ner._entities = lambda _text: []  # rules on names only
        try:
            spans = patterns.detect(doc) + secrets.detect(doc) + ner.detect(doc) + fields.detect(doc) + context.detect(doc)
        finally:
            ner._entities = original
        units = lambda i, t=text: len(t[:i].encode("utf-16-le")) // 2  # noqa: E731 - JavaScript counts UTF-16 units
        # In pieces: an invented token written in one piece would look like a leaked one to a secret scanner.
        out.append({"pieces": [text[i : i + 5] for i in range(0, len(text), 5)], "spans": [[s.category, units(s.start), units(s.end)] for s in merge_spans(spans)]})
    return out


if __name__ == "__main__":
    for path, data in ((ROOT / "frontend/src/web/rules.json", build()), (ROOT / "frontend/tests/unit/rules-parity.json", parity())):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=None if "parity" in path.name else 1) + "\n", encoding="utf-8", newline="\n")
        print(f"{path.relative_to(ROOT)}: {path.stat().st_size // 1024} KB")
