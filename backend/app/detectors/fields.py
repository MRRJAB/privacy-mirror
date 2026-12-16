"""Values recognised because of their label: "CIN : ...", a form, a table column, a configuration file.

The labels and entity types come from spec/entities.json. This module links a label to its value with the layout:

* same cell, after a separator                       Password: ...
* same cell, without separator, for distinctive values   CIN 0961...
* next cell of the row (to the left for Arabic)      Password | ...
* cells below, aligned with the label                form cards and table columns

frontend/src/web/fields.ts is the same algorithm. tests/unit/web.test.ts compares the answers of both.
"""

from __future__ import annotations

import itertools
import json
import re
from bisect import bisect_right
from dataclasses import dataclass, replace
from pathlib import Path

from app.detectors.document import ARABIC, Segment, Span, TextDocument
from app.detectors.folding import fold
from app.detectors.pii import validators as check
from app.models.schemas import Category as C
from app.models.schemas import ConfidenceKind as K

SOURCE = "field_rules"


@dataclass(frozen=True)
class Entity:
    id: str
    category: C | None
    group: str
    title: str
    value: str
    confidence: float
    bare: bool = False
    country: str | None = None
    check: str | None = None


_SPEC = json.loads((Path(__file__).parent / "spec" / "entities.json").read_text(encoding="utf-8"))["entities"]
ENTITIES: dict[str, Entity] = {
    key: Entity(key, C(v["category"]) if v["category"] else None, v["group"], v["title"], v["value"], v["confidence"],
                v.get("bare", False), v.get("country"), v.get("check"))
    for key, v in _SPEC.items()
}

# --- reading labels ---------------------------------------------------------------------------------------------------
# A word, cut where the case changes: "dbPassword" is "db" and "Password".
WORD = re.compile(r"[A-ZÀ-ÖØ-Þ]?[a-zß-öø-ÿ0-9°]+|[A-ZÀ-ÖØ-Þ0-9°]+(?![a-zß-öø-ÿ])|[A-ZÀ-ÖØ-Þ]|[ؠ-ي٠-٩]+")
MAX_WORDS = 7


def key_of(label: str) -> str:
    return "".join(fold(w.group()) for w in WORD.finditer(label))


LABELS: dict[str, str] = {}  # folded label without spaces -> entity
NAMES: dict[str, str] = {}  # the same -> label as written in the dictionary
for _id, _v in _SPEC.items():
    for _words in _v["labels"].values():
        for _label in _words:
            LABELS.setdefault(key_of(_label), _id)
            NAMES.setdefault(key_of(_label), _label)
# "numéro de patient" is also written "n° de patient", "Kundennummer" "Kundennr", "account number" "account no".
for _key, _label in list(NAMES.items()):
    for _long_form, _short in ((r"^num[ée]ro ", "n° "), (r"^num[ée]ro ", "no "), (r"nummer$", "-nr"), (r" number$", " no"), (r" number$", " #")):
        if re.search(_long_form, _label):
            _other = re.sub(_long_form, _short, _label)
            if len(key_of(_other)) >= 5:
                LABELS.setdefault(key_of(_other), LABELS[_key])
                NAMES.setdefault(key_of(_other), _other)
SIZES = {key: len(WORD.findall(name)) for key, name in NAMES.items()}
_MAX_KEY = max(map(len, LABELS)) + 1


def _long(key: str) -> bool:
    """Long enough to accept one wrong character. Arabic words have fewer letters: short vowels are not written."""
    return len(key) >= (6 if ARABIC.match(key) else 7)


def _deletions(key: str) -> set[str]:
    return {key[:i] + key[i + 1 :] for i in range(len(key))}


_NEAR: dict[str, str] = {}
for _key in LABELS:
    if _long(_key):
        for _d in _deletions(_key):
            _NEAR.setdefault(_d, _key)


def _one_edit(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1 or a[0] != b[0]:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + (len(a) >= len(b)) :] == b[i + (len(b) >= len(a)) :]


def nearest(key: str) -> str | None:
    """A long label with one character added, lost or misread."""
    if len(key) < 6:
        return None
    for d in (key, *sorted(_deletions(key))):
        label = d if d in LABELS else _NEAR.get(d)
        if label and _long(label) and _one_edit(key, label):
            return label
    return None


@dataclass(frozen=True)
class Label:
    start: int
    end: int  # suffix such as "n°" or "(TND)" included
    entity: Entity
    name: str
    exact: bool


SUFFIX = re.compile(
    r"[ ._\-]{0,2}(?:(?:no|nr|num|numero|number|nummer|n|id|#|ر[فق]م)(?![^\W_])[ .:]??[ .]{0,2})?(?:\([^()\n]{1,24}\))?")
# Words that make a sentence about a password, or a button, rather than a value.
STOP = frozenset(map(fold, (
    "must should required optional forgot forgotten reset change changed confirm confirmed wrong invalid incorrect expired expires strength policy rules "
    "hint field length contains contain characters minimum maximum show hide enter enable enabled disabled disable protected missing unknown none null true false undefined "
    "string str int password passwords token secret key is not and or the a an for your you we please here with without manager generator settings set save saved "
    "sign signin login log logout continue next submit cancel back ok yes no copy copied generate regenerate created revoked active inactive pending new old current "
    "obligatoire facultatif oublié oubliée requis requise incorrect incorrecte invalide expiré expirée modifié modifier changer changé réinitialiser confirmer "
    "afficher masquer saisir votre vos mon ma mes le la les un une des du de et ou pour avec sans connexion connecter suivant valider annuler retour enregistrer oui non caractères minimum "
    "vergessen erforderlich pflichtfeld falsch ungültig abgelaufen ändern geändert zurücksetzen bestätigen anzeigen verbergen eingeben ihr ihre mein das der die und oder "
    "anmelden abmelden weiter speichern abbrechen zurück ja nein zeichen "
    "مطلوب نسيت غير صحيحة تغيير تأكيد إظهار إخفاء أدخل دخول تسجيل التالي حفظ إلغاء نعم"
).split()))
# After a label, a separator, with at most three words in between: "Password for wifi:", "Salaire net mensuel :".
# One stray mark before a colon is a reading error: "API Key / : value".
TAIL = re.compile(r"\.?(?P<words>(?:[ _\-]{1,2}[^\W\d_]{1,16}){0,3})[\"'`\]]{0,2}[ \t]{0,3}(?:[/|\\.,;*•][ \t]{0,2}(?=[:=：]))?(?P<sep>:=|=>|->|→|⇒|[:=：]|[»›>](?= )|(?<= )[\-–—](?= ))[ \t]{0,24}")
# One letter before the separator is a misread quote or cursor: "i = value".
_EDGE = re.compile(r"(?:[^\W\d_] ?(?=[:=：]))?(?:[\s:=：.,;•|*>\-–—→\"'`]|/(?=\s))*")
_BLANK = re.compile(r"[ \"'`\-]*")
MAX_VALUE = 500
_NO_INK = re.compile(r"[\W_]*")


def _words(doc: TextDocument) -> list[tuple[int, int, str]]:
    return [(m.start(), m.end(), doc.fold[m.start() : m.end()]) for m in WORD.finditer(doc.text)]


# The end of a name whose underscores were lost or never there: "DBPASSWORD", "stripeapikey".
COMPOUND = tuple(k for k in map(key_of, ("password", "passwd", "motdepasse", "passwort", "passphrase", "apikey", "secretkey", "accesskey", "clientsecret", "accesstoken", "refreshtoken", "authtoken")) if k in LABELS)


def find_labels(doc: TextDocument) -> list[Label]:
    """Longest labels first, left to right, without overlap."""
    words, out, i = _words(doc), [], 0
    while i < len(words):
        key, best = "", None
        for n in range(MAX_WORDS):
            if i + n >= len(words):
                break
            start, end, text = words[i + n]
            if n and (start - words[i + n - 1][1] > 3 or _BREAK.search(doc.text, words[i + n - 1][1], start)):
                break
            key += text
            if len(key) > _MAX_KEY:
                break
            # A short label cut in pieces would match ordinary words, unless the dictionary has the same pieces: "né le".
            pieces = n == 0 or len(key) >= 5 or n + 1 == SIZES.get(key)
            if key in LABELS and pieces:
                best = (n, key, True)
            elif (best is None or not best[2]) and (near := nearest(key)):
                best = (n, near, False)
        if best is None:
            start, end, text = words[i]
            tail = next((k for k in COMPOUND if len(text) <= 32 and text.endswith(k)), None)
            if tail:
                out.append(Label(end - len(tail), end, ENTITIES[LABELS[tail]], NAMES[tail], True))
            i += 1
            continue
        n, key, exact = best
        end = words[i + n][1]
        glued = _NUMERO.match(doc.text, end)  # "n°99FC": the sign is folded to a letter, which hides it from SUFFIX
        suffix = glued or SUFFIX.match(doc.fold, end)
        # A suffix must not swallow a word of the value: "n" of "n 12", but not of "nadia".
        out.append(Label(words[i][0], suffix.end() if suffix and suffix.group().strip(" ._-") else end, ENTITIES[LABELS[key]], NAMES[key], exact))
        i += n + 1
    return out


_NUMERO = re.compile(r" ?[nN][°º] ?")
_BREAK = re.compile(r"[\n\t:=;|]|   ")

# --- shapes of the values -----------------------------------------------------------------------------------------------
_AR = r"ؠ-ي"
_CUR = r"(?:[$€£]|USD|EUR|GBP|CHF|TND|MAD|DZD|DT|DTN|euros?|dinars?|د\.?ت\.?|د[ؠ-ي]{2}ار|درهم|ريال|يورو|أورو)"
_NUM = r"\d[\d ,.'’٫٬]*(?:[kKmM]\b)?"
MONEY = (
    rf"(?:{_CUR} ?{_NUM}|{_NUM} ?{_CUR}|\d{{1,3}}(?:[ ,.'’]\d{{3}})+(?:[.,]\d{{2,3}})?|\d{{3,9}}(?:[.,]\d{{2,3}})?)"
    r"(?: ?/ ?(?:year|yr|month|mo|an|mois|jahr|monat|شهر))?"
)
DATE = (
    r"(?:\d{1,2} ?[/.\-] ?\d{1,2} ?[/.\-] ?(?:\d{4}|\d{2})(?!\d)|\d{4}[\-/.]\d{2}[\-/.]\d{2}"
    r"|\d{1,2}(?:st|nd|rd|th|er)?\.? +[^\W\d_]{3,9}\.?,? +\d{4}|[A-Z][a-z]{2,8}\.? +\d{1,2},? +\d{4})"
)
_W = rf"(?:[A-ZÀ-ÖØ-Þ][\w'’\-]*|[{_AR}]{{2,20}})"
_PART = r"(?:de|du|des|van|von|der|el|al|ben|bin|da|di|la|le|bint|zu)"
NAME = rf"(?:(?:Mr|Mrs|Ms|Dr|Prof|M|Mme|Mlle|Herr|Frau)\.? )?{_W}(?:(?:, ?| )(?:(?:[A-Z]\.|{_PART}) ){{0,2}}{_W}){{0,3}}(?![^\W_])"
ORG = rf"(?:[A-Z0-9][\w&'’.\-]*|[{_AR}]{{2,20}})(?: (?:[A-Z0-9&][\w&'’.\-]*|et|and|und|de|du|des|la|[{_AR}]{{1,20}})){{0,5}}"
_CHUNK = r"[A-Z0-9]{1,20}(?![a-zß-öø-ÿ])"
IDENT = rf"(?:{_CHUNK}|[a-z]{{1,3}}(?=\d))(?:[\d]{{0,20}})(?:[./\-]{_CHUNK}| (?=[A-Z]{{0,3}}\d){_CHUNK}){{0,7}}"

SHAPES: dict[str, re.Pattern[str]] = {k: re.compile(v) for k, v in {
    "cin": r"[0-9OIl](?:[ .\-]?[0-9OIl]){7}(?![\w]|[.\-]\d)",
    "id": IDENT,
    "ref": rf"#?(?:{IDENT}|[A-Za-z]{{1,6}}[\-_]?\d[\w\-]{{1,20}})",
    "account": r"[\dX*•][\dX*• .\-/]{3,34}(?<![ .\-/])",
    "rib": r"\d(?:[ .\-/]{0,2}[0-9A-Z]){7,26}(?![a-zß-öø-ÿ])",
    "digits": r"\d(?:[ ]?\d){1,6}(?!\w)",
    "iban": r"[A-Z]{2} ?[0-9OI]{2}(?: ?[A-Z0-9]){8,32}(?![a-zß-öø-ÿ])|\d(?: ?\d){9,25}",
    "bic": r"[A-Z0]{4} ?[A-Z]{2} ?[A-Z0-9]{2}(?: ?[A-Z0-9]{3})?(?![^\W_])",
    "card": r"\d(?:[ \-]?\d){11,18}(?!\d)",
    "cvv": r"\d{3,4}(?!\w)",
    "lone": r"(?:\d{4,8}|\d{3}[ \-]\d{3})(?!\w)",  # "code: 596145"
    "expiry": r"(?:0?[1-9]|1[0-2]) ?[/\-.] ?(?:20)?\d{2}(?![\d/.\-]\d|\d)",
    "code": r"(?:\d(?:[ \-]?\d){2,9}|(?=[A-Z\-]*\d)[A-Z0-9]{2,8}(?:-[A-Z0-9]{2,8}){0,4})(?!\w)",
    "codes": r"(?=\S*\d)[A-Za-z0-9]{4,12}(?:-[A-Za-z0-9]{3,12}){0,5}(?:[ ,;]{1,3}(?=\S*\d)[A-Za-z0-9]{4,12}(?:-[A-Za-z0-9]{3,12}){0,5}){0,15}",
    "date": DATE,
    "name": NAME,
    "given": NAME,
    "org": ORG,
    "place": rf"{_W}(?:[ ,\-]{{1,2}}{_W}){{0,3}}(?:,? ?\([^()\n]{{2,20}}\))?",
    "phrase": r"[^\n;|]{3,100}",
    "any": r"[^\n;|]{2,100}",
    "address": r"[^\n;|]{6,110}",
    "postcode": rf"(?:[A-Z]{{1,2}}-?)?\d{{4,5}}(?!\d)(?: +{_W}){{0,3}}",
    "email": r"[\w.+\-]{1,64} ?@ ?[\w.\-]{2,80}",
    "phone": r"\+?\(?\d(?:[ .\-()/~]{0,2}\d){6,14}(?!\d)",
    "money": rf"[\-+]?\s?{MONEY}",
    "plate": r"(?=[A-ZÄÖÜ0-9 \-]*\d)[A-ZÄÖÜ0-9]{1,4}(?:[ \-][A-ZÄÖÜ0-9]{1,4}){0,3}(?!\w)|\d{1,3} ?(?:TU|TUN|تونس) ?\d{1,4}",
    "words": r"[^\W\d_]{2,12}(?:[ \-][^\W\d_]{2,12}){2,23}",
}.items()}
_CURRENCY = re.compile(_CUR)
_CURRENCY_WORD = re.compile(_CUR + r"\b")
_NOT_AN_ADDRESS = re.compile(r"total\b|0x|[0-9a-f]{1,4}(?:[:.][0-9a-f]{1,4}){2,}", re.I)
# Values that stand out enough to be read without any separator.
_STRONG = frozenset(("cin", "id", "ref", "account", "rib", "iban", "bic", "card", "cvv", "expiry", "code", "date", "phone", "money", "digits"))
_WORDY = frozenset(("name", "org", "phrase", "address", "place"))
NUMERIC = frozenset(("cin", "account", "rib", "iban", "card", "phone"))
_REFERENCE = re.compile(
    r"(?:process\.env|os\.(?:environ|getenv)|import\.meta|env[(.\[]|getenv|secrets?\.|config[.\[(]|settings\.|self\."
    r"|vault[.:]|\$[{(A-Z]|\{\{|%\w+%|<[^>]*>?$|your[_\- ]|x{4,}$|[*•·.]{3,}|\[?redacted|\[?hidden|-+$|\[[A-Z_]+_\d{3,}\]$|[a-z_][\w.]*\((?:[\"')]|.*\)$)"
    r"|(?:null|none|true|false|undefined|n/a)$)",
    re.I,
)
_END = re.compile(r"\s{2,}|[;,]\s|[;,]$|\s#\s|\s(?=[A-Z][A-Z0-9_]{3,}=)|\s-{1,2}[a-z]")
_LETTERS = re.compile(r"[^\W\d_]")
# A long key that OCR cut with blanks: every piece has a digit or a capital in the middle, unlike the words of a sentence.
_PIECE = r"(?:(?=\S{0,300}\d)\S{4,300}|\S{0,200}[a-z][A-Z]\S{2,200})"
_BROKEN = re.compile(rf"{_PIECE}(?: {_PIECE}){{1,7}}")
_URI = re.compile(r"[a-z][a-z0-9+]{2,14} ?: ?// ?\S")
_CONSTANT = re.compile(r"[A-Z]{2,40}(?:_[A-Z]{2,40}){1,6}:?")  # the name on the next line, not a value
_CALL = re.compile(r" ?[(\"]")  # "client = OpenAI(": code, not a name


def _digits(text: str) -> int:
    return sum(c.isdigit() for c in text)


def _first_characters(text: str, count: int) -> str:
    seen = 0
    for i, c in enumerate(text):
        seen += c != " "
        if seen == count:
            return text[: i + 1]
    return text


def _secret(text: str) -> str:
    """A password may contain spaces once read by OCR: quoted values end at the quote, others at a clear break."""
    if text[:1] and text[0] in "\"'`":
        close = text.find(text[0], 1)
        return text[1 : close if close > 0 else len(text)]
    stop = _END.search(text)
    return (text[: stop.start()] if stop else text).rstrip()


def _is_stop(value: str) -> bool:
    words = [fold(w) for w in re.split(r"[\s,.:;!?'’\"()]+", value) if w]
    return bool(_REFERENCE.match(value)) or (bool(words) and words[0] in STOP)


def read_value(entity: Entity, text: str, how: str) -> tuple[int, int, float] | None:
    """(start, end, confidence factor) of the value at the beginning of `text`, or None.

    how: "sep" after a separator, "bare" right after the label, "cell" in a neighbouring cell.
    """
    kind = entity.value
    if kind in ("secret", "secret_strict", "key"):
        value = _secret(text)
        offset = 1 if text[:1] in ("\"", "'", "`") else 0
        compact = value.replace(" ", "")
        words = value.split()
        if not words or _is_stop(value) or (how != "sep" and value.endswith("?")) or (how == "cell" and _CONSTANT.fullmatch(value)):
            return None
        digit, letter = _digits(compact) > 0, bool(_LETTERS.search(compact))
        symbol = any(not c.isalnum() for c in compact)
        inner_case = any(a.islower() and b.isupper() for a, b in itertools.pairwise(compact))
        if kind == "secret":
            if how == "bare":  # "password Maple#1234", but not "password strength"
                value = words[0].rstrip(".,;)")
                mixed = digit and len(value) >= 6 and any(c.isalpha() for c in value) and _digits(value) > 0
                if not (mixed or (value.isdigit() and len(value) >= 6)):
                    return None
                return offset, offset + len(value), 0.85
            if len(compact) < 3 or len(words) > (4 if how == "sep" else 1):
                return None
            if how == "cell" and (value.endswith(":") or (not digit and not symbol and len(compact) < 5)):
                return None
            return offset, offset + len(value), 1.0 if digit or symbol or inner_case else 0.85
        if kind == "secret_strict":
            return (offset, offset + len(value), 1.0) if how == "sep" and len(value) >= 6 and len(words) == 1 and digit and letter else None
        if entity.category is C.CONNECTION_STRING and _URI.match(value):
            return (offset, offset + len(value), 1.0) if how == "sep" and "@" in value else None
        # Keys: one word. OCR may cut a long one.
        broken = _BROKEN.match(value) if how == "sep" and len(words) > 1 else None
        if broken and len(broken.group().replace(" ", "")) >= 20 and _digits(broken.group()):
            return offset, offset + broken.end(), 0.9
        if value.endswith(":") and len(value) > 12 and digit:
            value = value[:-1]  # the edge of a cropped picture, or the next separator
        if len(words) > 2 or (len(words) == 2 and not (len(compact) >= 20 and digit)) or value.endswith((":", "?")):
            return None
        good = (digit and letter and len(compact) >= 6) or (symbol and len(compact) >= 8) or (digit and len(compact) >= 10)
        plain = letter and not digit and not symbol and (len(compact) >= 12 or (inner_case and len(compact) >= 8))
        if not (good or plain):
            return None
        return offset, offset + len(value), 1.0 if good else 0.8

    lead = 1 if text[:1] in ("\"", "'", "`", "(") and kind != "phone" else 0
    if kind == "id" and how != "bare":
        text = re.sub(r"^[a-z]{1,2}(?=\d{4})|^[a-z](?=[A-Z]\d{4})", lambda m: m.group().upper(), text)  # a capital read small
    if kind == "place" and how != "bare" and len(text[:1].upper()) == 1:
        text = text[:1].upper() + text[1:]  # OCR often reads a lone "S" or "C" as a small letter
    m = SHAPES[kind].match(text, lead) if kind in SHAPES else None
    if m is None:
        if kind in ("cin", "rib", "iban", "bic"):  # another country, a reading error: still a number next to its label
            m = SHAPES["id"].match(text, lead)
            if m and _digits(m.group()) >= 5 and len(re.sub(r"\W", "", m.group())) >= 6:
                return m.start(), m.end(), 0.75
        return None
    value = m.group().rstrip(" -,.;")
    if kind == "iban" and (wanted := check.IBAN_LENGTHS.get(value[:2])):  # the next words are not part of it
        value = _first_characters(value, wanted)
    if how == "bare" and kind == "card" and not check.luhn_ok(value):
        return None
    end, digits, compact = m.start() + len(value), _digits(value), re.sub(r"\W", "", value)
    if how == "bare" and kind not in _STRONG:
        return None
    if kind == "id":
        usual = digits >= (4 if how == "bare" else 3) and 5 <= len(compact) <= 22
        # German cards mix letters and few digits: LL2PFNTY9
        card = how != "bare" and digits and 8 <= len(compact) <= 12 and " " not in value and value.isupper()
        if not (usual or card):
            return None
    if kind == "ref" and not (digits >= (4 if how == "bare" else 2) and 4 <= len(compact) <= 26):
        return None
    if kind == "account" and (digits < 2 or len(compact) + value.count("*") + value.count("•") < 5 or re.search(DATE, value)):
        return None
    if kind == "rib" and digits < 8:
        return None
    if kind == "phone" and not 7 <= digits <= 15:
        return None
    if kind == "codes" and len(compact) < 6:
        return None
    if kind == "money" and how == "bare" and not _CURRENCY.search(value) and digits < 4:
        return None
    if kind in ("name", "given", "org", "place"):
        words = [w for w in re.split(r"[\s,]+", value) if w]
        rest = text[end:].strip()
        if any(fold(w.strip(".,'")) in STOP for w in words if len(w) > 2) or (how == "cell" and rest[:1] not in ("", "(", ",", "-", "/", "<", "|")):
            return None
        if kind != "org" and (digits or "_" in value):
            return None
        if kind == "org" and (len(value) < 2 or not _LETTERS.search(value) or _CALL.match(text, end)):
            return None
        if kind == "name" and re.match(r"\.\w|/|@|\(\)", text[end:]):
            return None
    if kind == "phrase" and (_is_stop(value) or not _LETTERS.search(value)):
        return None
    if kind == "address":
        if "@" in value or "://" in value or _CURRENCY_WORD.search(value) or _NOT_AN_ADDRESS.match(value) or _is_stop(value):
            return None
        if len(value) < 8 or not (digits or len(value.split()) >= 3):
            return None
    return m.start(), end, 1.0


# --- layout -----------------------------------------------------------------------------------------------------------
def cell_under(head: Segment, row: list[Segment]) -> Segment | None:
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


def own_labels(doc: TextDocument, names: list[str]) -> list[Label]:
    """Labels listed by the user, written the way they are in the picture."""
    out = []
    for name in names:
        pattern = r"[\W_]{0,3}".join(re.escape(fold(w.group())) for w in WORD.finditer(name))
        if pattern:
            out += [Label(m.start(), m.end(), OWN, name, True) for m in re.finditer(rf"(?<![^\W_]){pattern}(?![^\W_])", doc.fold)]
    return out


OWN = Entity("own", C.CUSTOM_KEYWORD, "organisation", "Information next to your label", "any", 0.9)


class _Reader:
    def __init__(self, doc: TextDocument, countries: list[str], names: list[str]):
        self.doc = doc
        self.countries = countries
        own = own_labels(doc, names)
        self.labels = sorted(own + [x for x in find_labels(doc) if not any(o.start < x.end and x.start < o.end for o in own)], key=lambda x: x.start)
        # A dot or a dash alone in its cell is noise of the OCR: it must not stand between a label and its value.
        self.rows = [r for r in ([s for s in row if not _NO_INK.fullmatch(doc.segment_text(s))] for row in doc.rows()) if r]
        self.place = {s.start: (r, i) for r, row in enumerate(self.rows) for i, s in enumerate(row)}
        self.by_cell: dict[int, list[Label]] = {}
        for label in self.labels:
            seg = doc.segment_at(label.start)
            if seg:
                self.by_cell.setdefault(seg.start, []).append(label)
        self.next_label = {a.start: b for cell in self.by_cell.values() for a, b in itertools.pairwise(cell)}
        # Where another labelled field begins inside a cell: the value before it stops there.
        self.stops = [x.start for x in self.labels if (t := TAIL.match(doc.text, x.end)) and not t.group("words")]
        self.is_label = {start: self._only_label(start) for start in self.by_cell}

    def _only_label(self, start: int) -> bool:
        """The cell holds labels and nothing else: "CIN / رقم بطاقة التعريف :"."""
        seg = self.doc.segment_at(start)
        pos = seg.start
        for label in self.by_cell[start]:
            if not _NO_INK.fullmatch(self.doc.text, pos, label.start):
                return False
            pos = label.end
        return bool(_NO_INK.fullmatch(self.doc.text, pos, seg.end))

    def run(self) -> list[Span]:
        out: list[Span] = []
        for label in self.labels:
            e = label.entity
            if e.category is None or (e.country and self.countries and e.country not in self.countries):
                continue
            seg = self.doc.segment_at(label.start)
            if seg is not None:
                out.extend(self._of(label, seg))
        return out

    def _of(self, label: Label, seg: Segment) -> list[Span]:
        doc, e = self.doc, label.entity
        following = self.next_label.get(label.start)
        tail = TAIL.match(doc.text, label.end, seg.end)
        if tail and tail.group("words"):
            crossed = following is not None and following.start < tail.start("sep")
            words = re.split(r"[ _\-]+", fold(tail.group("words")).strip(" _-"))
            if crossed or any(w in STOP and w not in _LINKS for w in words):
                tail = None
        if e.bare and label.exact and not (tail and not tail.group("words")):
            hit = self._bare(label, seg)
            if hit:
                return [hit]
        if e.value == "lone" and (tail is None or tail.group("words") or label.start != seg.start):
            return []  # "code" alone says little: only "code: 1234" at the beginning of a line
        hanging = tail is not None and _BLANK.fullmatch(doc.text, tail.end(), seg.end) is not None
        if tail and not hanging:
            if not label.exact and e.value in ("name", "org", "phrase") and not ARABIC.match(label.name):
                return []
            hit = self._at(label, tail.end(), self._limit(tail.end(), seg), "sep")
            if hit is None and e.value in NUMERIC and seg.end - tail.end() <= 4 and following is None:
                return self._around(label, seg, True)  # the first digits were cut from the others
            return self._more(label, seg, hit) if hit else []
        # The label ends its cell: look next to it, then below it.
        if label.start - seg.start > 60:
            return []  # the end of a sentence, not a field
        before = doc.text[seg.start : label.start]
        ends = hanging or (following is None and _NO_INK.fullmatch(doc.text, label.end, seg.end) is not None)
        if not ends and following is None:
            rest = doc.text[label.end : seg.end]
            uses = [fold(w) for w in re.split(r"[\W_]+", rest[:40]) if w]
            ends = (seg.rtl and _MARK.fullmatch(rest) is not None) or (
                # "CIN papa    09612345": whose number it is
                e.value in NUMERIC and _OWNER.fullmatch(rest) is not None and not any(w in STOP for w in uses)) or (
                e.value == "secret" and len(rest) <= 40 and 0 < len(uses) <= 4 and rest[0] in " _-" and uses[-1] not in _LINKS and all(w in _USES for w in uses))
        lead = [fold(w.group()) for w in WORD.finditer(before)]
        if following and following.entity.id == e.id and self.is_label[seg.start]:
            return []  # "CIN / رقم بطاقة التعريف": the last label does the work
        if not ends or len(lead) > (3 if hanging else 2) or any(w in STOP and w not in _LINKS for w in lead) or before.rstrip().endswith((":", "=", ".")):
            return []
        if lead and not hanging and e.value in ("name", "org", "phrase", "address", "secret") and not all(x in _LINKS for x in lead):
            return []
        return self._around(label, seg, hanging)

    def _limit(self, start: int, seg: Segment) -> int:
        """The value stops where the next labelled field of the same line begins."""
        i = bisect_right(self.stops, start)
        return min(seg.end, self.stops[i]) if i < len(self.stops) else seg.end

    def _bare(self, label: Label, seg: Segment) -> Span | None:
        doc = self.doc
        link = _VERB.match(doc.text, label.end, seg.end)
        pos = link.end() if link else label.end
        if pos >= seg.end or (doc.text[label.end : label.end + 1].isalnum() and doc.text[label.end - 1] not in "°º "):
            return None
        if doc.text[label.end : pos + 1].lstrip(" ").startswith("-"):
            # "--token $TOKEN --password": the dashes start the next option. "DB_PASSWORD-x7": a misread equals sign.
            if doc.text[label.end : label.end + 1] != "-" or not doc.text[label.start : label.end].isupper() or label.entity.value not in ("secret", "key"):
                return None
            return self._at(label, label.end + 1, self._limit(label.end + 1, seg), "bare")
        return self._at(label, pos, self._limit(pos, seg), "bare")

    def _at(self, label: Label, start: int, limit: int, how: str) -> Span | None:
        hit = read_value(label.entity, self.doc.text[start : min(limit, start + MAX_VALUE)], how)
        return self._span(label, start + hit[0], start + hit[1], hit[2], "Follows the label") if hit else None

    def _cell(self, label: Label, cell: Segment, where: str, separated: bool = False) -> Span | None:
        """A neighbouring cell. A leading separator is what OCR left of "label : value"."""
        if self.is_label.get(cell.start):
            return None
        text = self.doc.segment_text(cell)
        edge = _EDGE.match(text).end() if label.entity.value not in ("money", "phone") else _EDGE_SOFT.match(text).end()
        explicit = separated or any(c in ":=：" for c in text[:edge])
        hit = read_value(label.entity, text[edge:], "sep" if explicit else "cell")
        if hit is None:
            return None
        start, end, factor = edge + hit[0], edge + hit[1], hit[2]
        if label.entity.value not in ("phrase", "address") and end - start < 0.5 * len(text.strip()) and not explicit:
            return None  # a long sentence that begins like a value
        return self._span(label, cell.start + start, cell.start + end, factor * (1 if explicit else 0.95), where)

    def _around(self, label: Label, seg: Segment, hanging: bool) -> list[Span]:
        r, i = self.place[seg.start]
        row = self.rows[r]
        beside = self._beside(label, seg, row, i, hanging)
        step = -1 if seg.rtl else 1
        if beside is None and 0 <= i + step < len(row) and _REFERENCE.match(self.doc.segment_text(row[i + step]).lstrip(" :=")):
            return []  # "api_key = process.env.KEY": the value is there, and it is not a secret
        below = self._below(label, seg, r)
        if not beside or not below:
            return [beside] if beside else below
        # Both fit. In a list of fields the cell below is another label, so this is a table: several aligned columns.
        under = self.rows[r + 1]
        aligned = sum(cell_under(s, under) is not None for s in row)
        table = aligned >= 2 and len(row) >= 2 and (len(row) > 2 or (self.is_label.get(row[0].start, False) and i > 0) or len(below) > 1)
        return below if table else [beside]

    def _beside(self, label: Label, seg: Segment, row: list[Segment], i: int, hanging: bool) -> Span | None:
        step = -1 if seg.rtl else 1
        if seg.rtl and 0 <= i + 2 * step < len(row) and len(self.doc.segment_text(row[i + step]).strip()) == 1:
            i += step  # a colon misread as one character, alone in its cell
        if not 0 <= i + step < len(row):
            return None
        cell = row[i + step]
        span = self._cell(label, cell, "Next to the label", hanging)
        if span and label.entity.value in NUMERIC:  # a number printed in spaced groups may be cut into cells
            j, end = i + step, span.end
            while 0 <= j + 1 < len(row) and _GROUP.fullmatch(self.doc.segment_text(row[j + 1])) and end == row[j].end and _digits(self.doc.text[span.start : end]) < 20:
                j += 1
                end = row[j].end
            if end != span.end:
                value = self.doc.text[span.start : end]
                again = read_value(label.entity, re.sub(r" {2,}", lambda m: " " * len(m.group()), value), "cell")
                span = self._span(label, span.start, end, again[2] if again else 1.0, "Next to the label")
        elif span and label.entity.value in _WORDY:  # one value that the OCR cut in two
            j, first, last = i + step, span.start, span.end
            while 0 <= j + step < len(row):
                a, b = row[j], row[j + step]
                gap = max(a.x0, b.x0) - min(a.x1, b.x1)
                if not seg.height or gap > 1.2 * seg.height or self.is_label.get(b.start):
                    break
                j, first, last = j + step, min(first, b.start), max(last, b.end)
            if (first, last) != (span.start, span.end):
                span = replace(span, start=first, end=last)
        return span

    def _below(self, label: Label, head: Segment, r: int) -> list[Span]:
        out: list[Span] = []
        misses, last, pitch = 0, head, 0.0
        for row in self.rows[r + 1 :]:
            cell = cell_under(head, row)
            if cell is not None:
                # Rows of a table are evenly spaced. A wider gap means a form card ended and a new label follows.
                gap, last = cell.y - last.y, cell
                if pitch and gap > 1.35 * pitch:
                    break
                pitch = pitch or gap
                if self.is_label.get(cell.start) or self._assigns(cell):
                    break
                if head.height and gap > 6 * head.height:
                    break  # too far away to belong to this label
                span = self._cell(label, cell, "Under the label")
                if span:
                    out.append(span)
                    misses = 0
                    continue
            misses += 1
            if misses > 1:
                break
        return out

    def _assigns(self, cell: Segment) -> bool:
        """The cell is itself "label: value"."""
        if _ASSIGNMENT.match(self.doc.text, cell.start, cell.end):
            return True
        first = self.by_cell.get(cell.start, [None])[0]
        return bool(first and first.start - cell.start <= 2 and (t := TAIL.match(self.doc.text, first.end, cell.end)) and not t.group("words"))

    def _more(self, label: Label, seg: Segment, hit: Span) -> list[Span]:
        """The second line of an address, or the list of recovery codes under the first one."""
        if label.entity.value not in ("address", "codes") or seg.start not in self.place:
            return [hit]
        out, (r, _) = [hit], self.place[seg.start]
        for row in self.rows[r + 1 : r + (3 if label.entity.value == "address" else 12)]:
            cell = next((c for c in row if c.x0 < seg.x1 and c.x1 > seg.x0), None)
            if cell is None or cell.start in self.by_cell:
                break
            text = self.doc.segment_text(cell)
            if not (_TOWN.match(text) if label.entity.value == "address" else SHAPES["codes"].fullmatch(text)):
                break
            out.append(self._span(label, cell.start, cell.end, 0.95, "Under the label"))
        return out

    def _span(self, label: Label, start: int, end: int, factor: float, where: str) -> Span:
        e, value = label.entity, self.doc.text[start:end]
        conf, kind, why = e.confidence * factor, K.CONTEXT, f"{where} “{label.name}”"
        verdict = check.verify(e.check, value) if e.check else None
        if verdict:
            conf, kind, why = 0.98, K.CHECKSUM, f"{why}, and its check digits are valid"
        elif verdict is False:
            conf, why = min(conf, 0.7), f"{why}, but its check digits do not match: typing or reading error, or another format"
        elif e.value == "cin" and factor == 1.0 and sum(c.isalnum() for c in value) == 8:
            kind, why = K.PATTERN, f"{why}, with the eight digits of this document"
        return Span(start, end, e.category, round(conf, 3), kind, SOURCE, f"{e.title}. {why}", e.title)


_LINKS = frozenset(map(fold, "de du des le la les l d mon ma mes votre vos my your our the for of a an ihr ihre mein meine current old new pour und et and is est ist user admin n no the".split()))
_VERB = re.compile(r"[ .]{0,3}(?:n°|no\.?|nr\.?|#|is|was|est|ist|lautet|هي|هو)?(?![^\W_]|[:=])[ \t]{0,3}", re.I)
# "mdp du wifi", "password vpn": what the secret opens. Not a sentence about it.
_USES = _LINKS | frozenset(map(fold, "wifi wi fi vpn session windows compte account konto email mail box router routeur server serveur network reseau netzwerk laptop pc".split()))
_MARK = re.compile(r"\s{1,3}\S\s*")  # a colon after an Arabic label, misread as one character
_OWNER = re.compile(r"(?:[ ]{1,2}[^\W\d_]{1,16}){1,2}\W{0,3}")
_EDGE_SOFT = re.compile(r"[\s:=：.,;•|*>→\"'`]*")
_ASSIGNMENT = re.compile(r"[A-Za-z_][\w.\-]{1,40} ?[:=](?![/\d])")
_GROUP = re.compile(r"[\dA-Z][\dA-Z ]{0,24}")
_TOWN = re.compile(rf"(?:[A-Z]{{1,2}}-)?\d{{4,5}} +{_W}|{_W} +\d{{4,5}}$")


def detect(doc: TextDocument, countries: list[str] | None = None, names: list[str] | None = None) -> list[Span]:
    return _Reader(doc, countries or [], names or []).run()
