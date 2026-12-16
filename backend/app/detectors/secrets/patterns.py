"""Deterministic detection of credentials. No detected value is ever logged or returned."""

from __future__ import annotations

import ipaddress
import math
import re
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace

from app.detectors.document import Segment, Span, TextDocument
from app.models.schemas import Category as C
from app.models.schemas import ConfidenceKind as K

SOURCE = "secret_rules"

# OCR often reads "_" as "-" or as a space, hence the [_\- ] classes.
_TOKENS_RAW: list[tuple[C, str, float, str]] = [
    (C.ACCESS_TOKEN, r"\bgh[pousr][_\- ][A-Za-z0-9]{20,255}", 0.98, "GitHub token"),
    (C.ACCESS_TOKEN, r"\bgithub[_\- ]pat[_\- ][A-Za-z0-9_]{20,255}", 0.98, "GitHub fine-grained token"),
    (C.ACCESS_TOKEN, r"\bglpat-[A-Za-z0-9_\-]{18,64}", 0.98, "GitLab personal access token"),
    (C.ACCESS_TOKEN, r"\bxox[abeoprs]-[A-Za-z0-9\-]{10,250}", 0.98, "Slack token"),
    (C.ACCESS_TOKEN, r"\bnpm[_\- ][A-Za-z0-9]{30,40}\b", 0.95, "npm access token"),
    (C.ACCESS_TOKEN, r"\bhf_[A-Za-z0-9]{28,40}\b", 0.95, "Hugging Face token"),
    (C.API_KEY, r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA)[A-Z0-9]{16}\b", 0.97, "AWS access key identifier"),
    (C.API_KEY, r"\bAIza[A-Za-z0-9_\-]{30,40}", 0.97, "Google API key"),
    (C.API_KEY, r"\b[spr]k[_\- ](?:live|test|prod)[_\- ][A-Za-z0-9]{12,120}", 0.98, "Stripe-style API key"),
    (C.API_KEY, r"\bsk-(?:proj-|ant-|or-)?[A-Za-z0-9_\-]{20,200}", 0.97, "AI-provider API key"),
    (C.API_KEY, r"\bSG\.[A-Za-z0-9_\-]{16,32}\.[A-Za-z0-9_\-]{16,64}", 0.97, "SendGrid API key"),
    (C.JWT, r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}(?:\.[A-Za-z0-9_\-]*)?", 0.98, "JSON Web Token"),
    (C.ACCESS_TOKEN, r"(?i:\bbearer) +[A-Za-z0-9_\-.=+/~]{16,}", 0.95, "HTTP bearer token"),
    (C.CONNECTION_STRING,
     r"\b[a-zA-Z][a-zA-Z0-9+]{2,20}:/{1,2}[^\s:/@]{0,64}:[^\s@]{1,128}@[^\s\"'<>]+",
     0.98, "Connection string containing a password"),
    (C.CONNECTION_STRING,
     r"(?i)\b(?:server|data source|host)=[^;\n]{1,200};[^\n]{0,300}?(?:password|pwd)=[^;\n]{1,200};?",
     0.97, "Connection string containing a password"),
    (C.SECRET_URL,
     r"https?://[^\s\"'<>]{1,2000}?[?&](?:(?:access|auth|api|refresh|id)?[_\-]?(?:token|key|secret|signature|sig|password|pwd)"
     r"|code|X-Amz-Signature)=[^\s\"'<>&]{6,}[^\s\"'<>]*",
     0.95, "URL carrying a credential in its query string"),
    (C.SECRET_URL, r"https://hooks\.slack\.com/services/[A-Za-z0-9/]{20,}", 0.97, "Slack webhook URL"),
]
_TOKENS = [(c, re.compile(p), conf, why) for c, p, conf, why in _TOKENS_RAW]

# Labels are matched on the shadow text, where "_" and "-" read as spaces and 0/1 read as O/I.
_LABEL_TAIL = r"[\"'`]?(?P<sep>[ \t]{0,2}(?::=|=>|[:=])[ \t]{0,24}|[ \t]{2,24})"
_LABELS_RAW: list[tuple[C, str, float, str]] = [
    (C.PASSWORD,
     r"(?:password|passwd|passphrase|passcode|pwd|mot de passe|passwort|kennwort|contrase[ñn]a|كلمة المرور|كلمة السر"
     r"|\bpin(?: code)?)",
     0.92, "Value assigned to a password label"),
    # "pass" and "pw" are also ordinary words: _labelled asks for a separator and a mixed value.
    (C.PASSWORD, r"(?<![a-z])(?:pass|pw)", 0.85, "Value assigned to a password label"),
    (C.API_KEY,
     r"(?:api ?key|secret ?access ?key|secret ?key|access ?key(?: id)?|encryption ?key|signing ?key|private ?key"
     r"|app ?key|license ?key|secret)",
     0.9, "Value assigned to an API key or secret label"),
    (C.SESSION_ID, r"(?:session ?id|sess ?id|jsessionid|phpsessid|connect\.sid|session ?token|\bsession)",
     0.85, "Session identifier"),
    (C.ACCESS_TOKEN, r"(?:token|auth ?key|credentials?)", 0.88, "Value assigned to a token label"),
]
_LABELS = [(c, re.compile(p + _LABEL_TAIL, re.I), conf, why) for c, p, conf, why in _LABELS_RAW]
_SHORT_LABEL = re.compile(r"(?:pass|pw)\W", re.I)

# Credentials given to a command: only the group "v" is reported.
_COMMANDS: list[tuple[C, re.Pattern[str], str]] = [
    (C.PASSWORD, re.compile(r"(?:\blogin\b|\bsshpass\b)[^\n]{0,120}? -p[ =]{0,2}(?P<v>[^\s\"']{4,128})"),
     "Password given to a command"),
    (C.PASSWORD, re.compile(r"\b(?:mysql|mysqldump|mysqladmin|mariadb)\b[^\n]{0,120}? -p(?P<v>[^\s\"']{4,128})"),
     "Password given to a command"),
    (C.PASSWORD, re.compile(r"\b(?:curl|wget|http)\b[^\n]{0,200}? (?:-u|--user)[ =]{1,2}[\"']?[^\s:\"']{1,64}:(?P<v>[^\s\"']{3,128})"),
     "Password given to a command"),
    (C.PASSWORD, re.compile(r"(?i)--(?:password|passwd|pass)[ =]{1,2}[\"']?(?P<v>[^\s\"'\-][^\s\"']{3,127})"),
     "Password given to a command"),
    (C.API_KEY, re.compile(r"(?i)--(?:token|secret|api-?key|access-?key|client-?secret)[ =]{1,2}[\"']?(?P<v>[^\s\"'\-][^\s\"']{7,255})"),
     "Credential given to a command"),
    (C.PASSWORD, re.compile(r"(?i)authorization[\"']?\s{0,2}[:=]\s{0,2}[\"']?basic +(?P<v>[A-Za-z0-9+/]{6,512}={0,2})"),
     "HTTP basic authentication header: user and password in clear"),
]

_NOT_A_VALUE = re.compile(
    r"(?:process\.env|os\.(?:environ|getenv)|import\.meta|env[(.\[]|getenv|secrets?\.|config[.\[(]|settings\.|self\."
    r"|vault[.:]|\$[{(A-Z]|\{\{|%\w+%|<[^>]*>?$|your[_\- ]|x{4,}|[*•·.]{3,}|\[?redacted|\[?hidden|-+$|\[[A-Z_]+_\d{3,}\]$|[a-z_][\w.]*\(.*\)$"
    r"|(?:null|none|true|false|undefined|required|optional|string|str|expired|changed|reset|must|is|not|and|or|for"
    r"|policy|protected|enabled|disabled|updated|n/a|forgot|show|hide)\b)",
    re.I,
)
PEM_BEGIN = re.compile(r"-{2,5} ?BEGIN (?:[A-Z]+ )*(?:PRIVATE KEY|KEY BLOCK)(?: BLOCK)? ?-{0,5}")
PEM_END = re.compile(r"-{2,5} ?END (?:[A-Z]+ )*(?:PRIVATE KEY|KEY BLOCK)(?: BLOCK)? ?-{0,5}")
_BLOB_LINE = re.compile(r"[A-Za-z0-9+/=_\-.]{8,}")
GENERIC = re.compile(r"(?<![\w/.\-])[A-Za-z0-9_\-+/]{24,128}={0,2}(?![\w/.])")
_INTEGRITY = re.compile(r"sha(?:1|256|384|512)-")  # package checksum, public by nature
_VERSION = re.compile(r"(?i)\b(?:version|release|v)\.? ?$")
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]*\d)")
INTERNAL_HOST = re.compile(
    r"(?<![\w.\-])(?:https?://)?(?:[a-z0-9\-]{1,63}\.){1,8}(?:internal|intranet|corp|local|lan)(?![\w\-])(?::\d{2,5})?(?:/(?:[^\s\"'<>]*[^\s\"'<>.,;:!?)])?)?",
    re.I,
)


def entropy(value: str) -> float:
    counts = Counter(value)
    return -sum(n / len(value) * math.log2(n / len(value)) for n in counts.values())


def looks_random(value: str) -> bool:
    mixed = any(c.islower() for c in value) and any(c.isupper() for c in value)
    return mixed and sum(c.isdigit() for c in value) >= 3 and value.count("/") <= 2 and entropy(value) > 3.9


def _value_end(doc: TextDocument, seg: Segment, start: int) -> int:
    """A credential may contain spaces once read by OCR: quoted values end at the quote, others at a clear break."""
    text = doc.text[start : seg.end]
    if text[:1] and text[0] in "\"'`":
        close = text.find(text[0], 1)
        return start + (close if close > 0 else len(text))
    stop = re.search(r"\s{2,}|[;,]\s|\s#\s|\s(?=[A-Z][A-Z0-9_]{3,}=)|\s-{1,2}[a-z]", text)
    return start + (stop.start() if stop else len(text))


def _labelled(doc: TextDocument) -> Iterator[Span]:
    for category, rx, conf, why in _LABELS:
        for m in rx.finditer(doc.shadow):
            start = m.end()
            seg = doc.segment_at(start)
            if seg is None:
                continue
            end = _value_end(doc, seg, start)
            if doc.text[start] in "\"'`":
                start += 1
            value = doc.text[start:end].strip()
            if len(value) < 4 or _NOT_A_VALUE.match(value):
                continue
            compact = value.replace(" ", "")
            credential_like = any(c.isdigit() or not c.isalnum() for c in compact)
            explicit = bool(m.group("sep").strip())
            if not explicit and "-" in doc.text[m.start("sep") : m.end("sep")]:
                continue  # "--token $TOKEN --password ...": the dashes start the next option
            # Prose ("token: expires every hour") is not a credential; a short passphrase after "password:" may be.
            if len(value.split()) > (4 if category is C.PASSWORD else 2) and not looks_random(compact):
                continue
            if _SHORT_LABEL.match(doc.shadow, m.start()) and not (
                    explicit and len(value) >= 6 and " " not in value and any(c.isdigit() for c in compact) and any(c.isalpha() for c in compact)):
                continue
            if not explicit and not credential_like:
                continue
            if category is not C.PASSWORD and not (credential_like and len(value) >= 8):
                continue
            yield Span(start, start + len(value), category, conf if explicit else conf - 0.2, K.CONTEXT, SOURCE, why)


def _pem(doc: TextDocument) -> Iterator[Span]:
    closings = [m.end() for m in PEM_END.finditer(doc.text)]
    covered = 0
    for m in PEM_BEGIN.finditer(doc.text):
        if m.start() < covered:
            continue
        i = bisect_right(closings, m.end())
        if i < len(closings):
            end = closings[i]
        else:  # cropped screenshot: follow the base64 lines
            end = m.end()
            for line in re.finditer(r"[^\n]+", doc.text[m.end() :]):
                body = line.group().strip()
                if body and not (_BLOB_LINE.fullmatch(body.replace(" ", "")) and any(c.isdigit() or c in "+/=" for c in body)):
                    break
                end = m.end() + line.end()
        covered = end
        yield Span(m.start(), end, C.PRIVATE_KEY, 0.99, K.PATTERN, SOURCE, "Private key block")


WRAPPABLE = {C.ACCESS_TOKEN, C.API_KEY, C.JWT, C.CONNECTION_STRING, C.SECRET_URL}


_PASSWORD_WORD = r"(?:password|passwd|passcode|pwd|mot de passe|passwort|kennwort)"  # noqa: S105 - label, not a value
_SPOKEN = re.compile(rf"(?i:{_PASSWORD_WORD}(?: is| was| est| ist)?) (?P<v>[^\s\"']{{6,64}})")
_HANGING = re.compile(rf"(?i:{_PASSWORD_WORD}) ?:$")


def _mixed(value: str) -> bool:
    """Letters and digits, plus a capital or a symbol: ordinary words after "password" do not look like this."""
    return (any(c.isdigit() for c in value) and any(c.islower() for c in value)
            and any(c.isupper() or not c.isalnum() for c in value) and not _NOT_A_VALUE.match(value))


def _in_sentences(doc: TextDocument) -> Iterator[Span]:
    """ "password Maple#1234", and "password:" with the value on the next line of a narrow chat bubble."""
    why = "Password written in a sentence"
    for m in _SPOKEN.finditer(doc.text):
        value = m.group("v").rstrip(".,;)")
        if _mixed(value):
            yield Span(m.start("v"), m.start("v") + len(value), C.PASSWORD, 0.8, K.CONTEXT, SOURCE, why)
    for seg in doc.segments:
        if _HANGING.search(doc.segment_text(seg)):
            for below in doc.row(seg.row + 1):
                value = doc.segment_text(below).strip()
                if abs(below.x0 - seg.x0) < seg.x1 - seg.x0 and len(value) >= 6 and not re.search(r"[\s=]", value) and _mixed(value):
                    yield Span(below.start, below.end, C.PASSWORD, 0.8, K.CONTEXT, SOURCE, why)


def _commands(doc: TextDocument) -> Iterator[Span]:
    for category, rx, why in _COMMANDS:
        for m in rx.finditer(doc.text):
            value = m.group("v")
            # "-p 8080:80" publishes a port, "$PASSWORD" is a reference.
            if not _NOT_A_VALUE.match(value) and not re.fullmatch(r"[\d.]+(?::\d+){1,2}(?:/\w+)?", value):
                yield Span(m.start("v"), m.end("v"), category, 0.9, K.CONTEXT, SOURCE, why)


def _follow_wrap(doc: TextDocument, span: Span, starts: frozenset[int]) -> Span:
    """Extend a token that wraps at the edge of a terminal or chat bubble."""
    end = span.end
    while (seg := doc.segment_at(end - 1)) is not None and end >= seg.end:
        width = seg.x1 - seg.x0
        below = next((s for s in doc.row(seg.row + 1) if abs(s.x0 - seg.x0) < width), None)
        # A continuation is never longer than the line it continues, and another token is a list, not a wrapped line.
        if below is None or below.start in starts or below.x1 - below.x0 > 1.05 * width:
            break
        body = doc.segment_text(below)
        # "=" is only base64 padding at the very end; anywhere else the line is a new assignment.
        if not _BLOB_LINE.fullmatch(body) or not any(c.isdigit() for c in body) or "=" in body.rstrip("="):
            break
        end = below.end
    return replace(span, end=end)


def detect(doc: TextDocument) -> list[Span]:
    out = list(_pem(doc))
    for category, rx, conf, why in _TOKENS:
        out.extend(Span(m.start(), m.end(), category, conf, K.PATTERN, SOURCE, why) for m in rx.finditer(doc.text))
    out.extend(_labelled(doc))
    out.extend(_commands(doc))
    out.extend(_in_sentences(doc))
    for m in GENERIC.finditer(doc.text):
        if looks_random(m.group()) and not _INTEGRITY.match(m.group()):
            out.append(Span(m.start(), m.end(), C.API_KEY, 0.6, K.PATTERN, SOURCE,
                            "Long random-looking string, possibly a credential"))
    for m in IPV4.finditer(doc.text):
        try:
            ip = ipaddress.ip_address(m.group())
        except ValueError:
            continue  # looks like an address but is not one (for example 10.0.300.1): nothing to report
        if ip.is_private and not ip.is_loopback and not ip.is_unspecified and not _VERSION.search(doc.text, max(0, m.start() - 12), m.start()):
            out.append(Span(m.start(), m.end(), C.INTERNAL_HOST, 0.9, K.PATTERN, SOURCE, "Private network IP address"))
    for m in INTERNAL_HOST.finditer(doc.text):
        out.append(Span(m.start(), m.end(), C.INTERNAL_HOST, 0.85, K.PATTERN, SOURCE, "Internal host name"))
    starts = frozenset(s.start for s in out)
    return [_follow_wrap(doc, s, starts) if s.category in WRAPPABLE else s for s in out]
