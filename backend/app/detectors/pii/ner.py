"""Person names: multilingual DistilBERT (ONNX) filtered for interface text, plus a first-name list for short labels.

spaCy was evaluated first and dropped: its native extension is refused by Windows 11 Smart App Control, whereas ONNX
Runtime is signed and already needed by the OCR.
"""

from __future__ import annotations

import re
import threading
from pathlib import Path

import numpy as np
import onnxruntime as ort

from app.core.config import settings
from app.core.errors import EngineUnavailable
from app.detectors.document import Span, TextDocument
from app.detectors.pii.wordpiece import Token, WordPiece
from app.models.schemas import Category as C
from app.models.schemas import ConfidenceKind as K

SOURCE = "distilbert_ner"
MODEL_DIR = "ner-multilingual"
PERSON = (3, 4)  # B-PER, I-PER in the model configuration
MAX_TOKENS = 254  # per window, plus [CLS] and [SEP]
MIN_SCORE = 0.6

# Widely used first names of several languages: statistical NER is weak on isolated table cells.
FIRST_NAMES = frozenset(
    ["adam", "ahmed", "aisha", "alan", "albert", "alex", "alexander", "alexandra", "ali", "alice", "amanda", "amelia", "amina", "amy", "ana", "andrea", "andrew", "angela", "anna", "anne", "anthony", "antoine", "antonio", "arthur", "barbara", "ben", "benjamin", "brian", "bruno", "camille", "carl", "carla", "carlos", "carol", "caroline", "catherine", "charles", "charlotte", "chloe", "chris", "christian", "christine", "christopher", "claire", "clara", "claude", "daniel", "david", "deborah", "diana", "diego", "dominique", "donna", "edward", "elena", "elias", "elisabeth", "elizabeth", "ella", "emil", "emily", "emma", "eric", "erik", "eva", "fatima", "felix", "fiona", "florian", "francesca", "francois", "frank", "franck", "gabriel", "george", "giulia", "grace", "greta", "guillaume", "hannah", "hans", "hassan", "heather", "helen", "helene", "henri", "henry", "hugo", "ibrahim", "ines", "ingrid", "isabella", "isabelle", "jack", "jacob", "jacques", "james", "jan", "jane", "jason", "jean", "jennifer", "jessica", "joan", "johann", "john", "jonas", "jonathan", "jose", "joseph", "juan", "julia", "julie", "julien", "karen", "karim", "katharina", "kevin", "khaled", "klaus", "lars", "laura", "lea", "leila", "lena", "leo", "leon", "lina", "linda", "lisa", "louis", "louise", "luca", "lucas", "lucia", "lucie", "lucy", "ludovic", "lukas", "manuel", "marc", "marco", "margaret", "maria", "marie", "marion", "mark", "markus", "marta", "martin", "mary", "mateo", "matthew", "matthias", "max", "maya", "mehdi", "mia", "michael", "michel", "michelle", "miguel", "mohamed", "mohammed", "monica", "nadia", "nathalie", "nathan", "nicholas", "nicolas", "nina", "noah", "nora", "olga", "oliver", "olivia", "omar", "oscar", "pablo", "patricia", "patrick", "paul", "paula", "pedro", "peter", "philip", "philippe", "pierre", "rachel", "rebecca", "richard", "robert", "roberto", "romain", "rosa", "ryan", "sabrina", "salma", "sam", "samir", "samuel", "sandra", "sara", "sarah", "scott", "sebastian", "sofia", "sonia", "sophia", "sophie", "stefan", "stephanie", "stephen", "steven", "susan", "sven", "sylvie", "theo", "thomas", "timothy", "tom", "valerie", "vanessa", "victor", "victoria", "vincent", "walid", "walter", "werner", "william", "yasmine", "youssef", "yusuf", "zoe"]
)
_NAME = r"[A-ZÀ-Ý][a-zà-ÿ'’]+(?:-[A-ZÀ-Ý][a-zà-ÿ]+)?"
FULL_NAME = re.compile(
    rf"(?<![\w@./])(?P<first>{_NAME})(?: [A-Z]\.)?(?: (?:de|van|von|der|el|al|ben|bin|da|di|la|le))*"
    r" (?P<last>[A-ZÀ-Ý][\w'’]+(?:-[A-ZÀ-Ý][\w]+)?)(?![\w@])"
)
TITLED = re.compile(rf"(?<!\w)(?:Mr|Mrs|Ms|Dr|Prof|Mme|Mlle|Herr|Frau)\.? {_NAME}(?: {_NAME})?")

GREETING = re.compile(
    rf"(?i:\b(?:hello|hi|hey|dear|good (?:morning|afternoon|evening)|welcome(?: back)?|bonjour|bonsoir|cher|ch[eè]re|hallo"
    rf"|liebe[r]?|signed in as|logged in as)),?(?: |\n)(?P<name>{_NAME}(?: [A-ZÀ-Ý][\w'’\-]+){{1,2}})"
)

# Capitalised interface vocabulary that the model likes to call a person.
_UI = frozenset(
    ["dashboard", "settings", "overview", "account", "accounts", "balance", "transfer", "report", "reports", "total", "status", "active", "pending", "closed", "open", "project", "projects", "team", "teams", "support", "ticket", "tickets", "invoice", "invoices", "payment", "payments", "order", "orders", "customer", "customers", "client", "clients", "employee", "employees", "patient", "patients", "manager", "department", "engineering", "marketing", "finance", "sales", "human", "resources", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "inbox", "sent", "draft", "drafts", "trash", "search", "new", "home", "profile", "logout", "login", "sign", "print", "export", "import", "save", "cancel", "submit", "next", "back", "edit", "delete", "view", "file", "files", "help", "window", "terminal", "build", "release", "version", "server", "cloud", "bank", "street", "avenue", "road", "city", "data", "base", "salary", "hire", "date", "name", "email", "phone", "address", "card", "number", "weather", "forecast", "recipe", "summer", "winter", "spring", "autumn", "welcome", "thank", "thanks", "dear", "hello", "regards", "best", "quarterly", "weekly", "monthly", "daily", "annual", "public", "private", "docs", "documentation", "roadmap", "meeting", "notes", "agenda"]
)

_lock = threading.Lock()
_model: tuple[ort.InferenceSession, WordPiece] | None = None


def model_path() -> Path:
    return settings.models_dir / MODEL_DIR


def available() -> bool:
    return (model_path() / "model.onnx").exists() and (model_path() / "vocab.txt").exists()


def _load() -> tuple[ort.InferenceSession, WordPiece]:
    global _model
    with _lock:
        if _model is None:
            if not available():
                raise EngineUnavailable("The name recognition model is not installed. Add it in Settings.")
            options = ort.SessionOptions()
            options.intra_op_num_threads = settings.ocr_threads
            options.log_severity_level = 3
            session = ort.InferenceSession(model_path() / "model.onnx", options, providers=["CPUExecutionProvider"])
            _model = session, WordPiece(model_path() / "vocab.txt")
        return _model


def _windows(text: str, tokenizer: WordPiece) -> list[list[Token]]:
    """Group whole lines into windows that fit the model, so that a name is never cut between two windows."""
    windows: list[list[Token]] = [[]]
    offset = 0
    for line in text.split("\n"):
        tokens = [Token(t.id, t.start + offset, t.end + offset, t.first) for t in tokenizer.encode(line)]
        offset += len(line) + 1
        for i in range(0, len(tokens), MAX_TOKENS):
            part = tokens[i : i + MAX_TOKENS]
            if len(windows[-1]) + len(part) > MAX_TOKENS:
                windows.append([])
            windows[-1].extend(part)
    return [w for w in windows if w]


def _entities(text: str) -> list[tuple[int, int, float]]:
    """(start, end, score) of every person found by the model."""
    session, tokenizer = _load()
    names = {i.name for i in session.get_inputs()}
    out: list[tuple[int, int, float]] = []
    for window in _windows(text, tokenizer):
        ids = np.array([[tokenizer.cls, *(t.id for t in window), tokenizer.sep]], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": np.ones_like(ids), "token_type_ids": np.zeros_like(ids)}
        logits = session.run(None, {k: v for k, v in feed.items() if k in names})[0][0][1:-1]
        exp = np.exp(logits - logits.max(axis=1, keepdims=True))
        probs = exp / exp.sum(axis=1, keepdims=True)
        current: list | None = None
        for token, p in zip(window, probs, strict=True):
            label = int(p.argmax())
            # Later pieces of a word follow its first piece: the model is only trained on first pieces.
            if not token.first:
                if current and current[1] == token.start:
                    current[1] = token.end
                continue
            gap = text[current[1] : token.start] if current else ""
            joins = current is not None and "\n" not in gap and len(gap) <= 1
            if label in PERSON or (joins and text[token.start : token.end] in "-'\u2019."):
                if joins and label != PERSON[0]:
                    current[1] = token.end
                    if label in PERSON:
                        current[2].append(float(p[label]))
                else:
                    current = [token.start, token.end, [float(p[label])]]
                    out.append(current)  # type: ignore[arg-type]
            else:
                current = None
    return [(s, e, sum(scores) / len(scores)) for s, e, scores in out]


def _plausible(name: str) -> bool:
    words = [w for w in re.split(r"[\s\-]+", name) if w]
    if not 2 <= len(words) <= 5 or any(c.isdigit() or c in "@/_=<>{}()[]#:;|\\" for c in name):
        return False
    # Scripts without capital letters (Arabic, Hebrew, ...) pass: upper() leaves them unchanged.
    return all(w[0] == w[0].upper() or len(w) <= 3 for w in words) and not any(w.lower().strip(".,'") in _UI for w in words)


def detect(doc: TextDocument) -> list[Span]:
    out: list[Span] = []
    for m in FULL_NAME.finditer(doc.text):
        if re.split(r"-", m.group("first").lower())[0] in FIRST_NAMES and m.group("last").lower() not in _UI:
            out.append(Span(m.start(), m.end(), C.PERSON_NAME, 0.8, K.PATTERN, "name_rules",
                            "Common first name followed by a surname"))
    for m in TITLED.finditer(doc.text):
        out.append(Span(m.start(), m.end(), C.PERSON_NAME, 0.85, K.PATTERN, "name_rules", "Name after a title"))
    for m in GREETING.finditer(doc.text):
        if _plausible(m.group("name")):
            out.append(Span(m.start("name"), m.end("name"), C.PERSON_NAME, 0.75, K.CONTEXT, "name_rules",
                            "Name after a greeting"))
    for start, end, score in _entities(doc.text):
        name = doc.text[start:end].strip(" .,:;-'\"")
        if score >= MIN_SCORE and _plausible(name):
            start += doc.text[start:end].index(name)
            # The raw softmax score is over-confident on interface text, so it is capped.
            out.append(Span(start, start + len(name), C.PERSON_NAME, round(min(score, 0.9), 3), K.MODEL, SOURCE,
                            "Recognised as a person name by the local language model"))
    return out
