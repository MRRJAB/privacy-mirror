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
    ["aaron", "abigail", "achraf", "adam", "adele", "adrien", "agathe", "ahmed", "aicha", "aisha", "alan", "albert", "alex", "alexander", "alexandra", "alexandre", "alexis", "alfie", "ali", "alice", "amanda", "amandine", "amber", "amel", "amelia", "amina", "amira", "amy", "ana", "anais", "andrea", "andreas", "andrew", "angela", "angelika", "angus", "anis", "anja", "anke", "anna", "anne", "annika", "anthony", "antje", "antoine", "antonio", "archie", "arnaud", "arthur", "ashley", "asma", "astrid", "aurelie", "aurelien", "austin", "axel", "aymen", "aziz", "baptiste", "barbara", "bastien", "ben", "benjamin", "benoit", "bernard", "bernd", "bethany", "bettina", "bilel", "birgit", "bjorn", "blake", "brandon", "brenda", "brian", "brigitte", "brooke", "bruno", "caitlin", "callum", "cameron", "camille", "carl", "carla", "carlos", "carol", "caroline", "carsten", "catherine", "cecile", "celine", "chaima", "charlene", "charles", "charlotte", "cheryl", "chloe", "chris", "christian", "christine", "christoph", "christopher", "claire", "clara", "claude", "claudia", "clement", "connor", "corinne", "courtney", "craig", "cynthia", "cyril", "dale", "damien", "daniel", "darren", "david", "dean", "deborah", "debra", "delphine", "dennis", "derek", "detlef", "diana", "didier", "diego", "dieter", "dirk", "dominique", "donna", "dorothea", "dylan", "eberhard", "edith", "edward", "elaine", "eleanor", "elena", "elias", "elisabeth", "elizabeth", "elke", "ella", "ellen", "ellie", "elodie", "emil", "emilie", "emily", "emma", "emmanuel", "emna", "eric", "erik", "erika", "ernst", "estelle", "ethan", "eva", "evan", "evelyn", "fabien", "fabrice", "farah", "fares", "fatima", "felix", "ferdinand", "finley", "finn", "fiona", "florence", "florian", "francesca", "franck", "francois", "frank", "frederic", "freya", "frieda", "friedrich", "fritz", "gabriel", "gaelle", "gareth", "gary", "gavin", "geoffrey", "george", "georges", "georgia", "gerard", "gerd", "ghada", "gilles", "gillian", "gisela", "giulia", "gordon", "grace", "graham", "gregory", "greta", "guillaume", "gunter", "hamza", "hannah", "hans", "harold", "harriet", "harry", "hassan", "hatem", "hazel", "heather", "hedi", "heidi", "heike", "heinrich", "heinz", "helen", "helene", "helga", "helmut", "henda", "henri", "henry", "herve", "hildegard", "holger", "holly", "horst", "houda", "howard", "hugo", "ian", "ibrahim", "imen", "imogen", "ines", "ingeborg", "ingo", "ingrid", "isaac", "isabella", "isabelle", "isla", "iyed", "jack", "jacob", "jacques", "jade", "jake", "james", "jan", "jane", "janet", "jason", "jean", "jeanne", "jeffrey", "jennifer", "jens", "jeremy", "jerome", "jessica", "jihen", "jill", "joachim", "joan", "joanna", "jochen", "joel", "johann", "john", "jonas", "jonathan", "jordan", "jorg", "jose", "josef", "joseph", "joshua", "joyce", "juan", "judith", "jules", "julia", "julie", "julien", "juliette", "jurgen", "justin", "justine", "jutta", "kais", "karen", "karim", "karin", "karine", "karl", "katharina", "katherine", "kathleen", "katja", "keith", "kelly", "kenneth", "kerstin", "kevin", "khaled", "khalil", "kimberly", "klaus", "kurt", "kyle", "laetitia", "lamia", "lars", "laura", "lauren", "laurence", "laurent", "lea", "leah", "leila", "lena", "leo", "leon", "leonie", "lewis", "liam", "lina", "linda", "lionel", "lisa", "logan", "loic", "lorraine", "lotfi", "lothar", "louis", "louise", "luca", "lucas", "lucia", "lucie", "lucile", "lucy", "ludivine", "ludovic", "lukas", "luke", "lynn", "madeleine", "madison", "maelle", "maha", "malcolm", "manfred", "manon", "manuel", "marc", "marcel", "marco", "marcus", "mareike", "margaret", "maria", "marie", "mariem", "marine", "marion", "marjorie", "mark", "markus", "marlene", "marta", "martha", "martin", "marwa", "mary", "mason", "mateo", "mathieu", "mathilde", "mathis", "matthew", "matthias", "max", "maxime", "maya", "megan", "mehdi", "melanie", "melissa", "meriem", "mia", "michael", "michel", "michelle", "mickael", "miguel", "moez", "mohamed", "mohammed", "molly", "monica", "monika", "monique", "morgane", "moritz", "mouna", "mourad", "myriam", "nabil", "nadia", "nancy", "natalie", "nathalie", "nathan", "neil", "nesrine", "nicholas", "nicolas", "nigel", "niklas", "nina", "nizar", "noah", "nora", "norbert", "norman", "noura", "odile", "olfa", "olga", "oliver", "olivia", "olivier", "omar", "ons", "oscar", "otto", "oussama", "owen", "pablo", "pamela", "pascal", "patricia", "patrick", "paul", "paula", "pauline", "pedro", "peggy", "peter", "petra", "philip", "philippe", "phoebe", "pierre", "poppy", "quentin", "rachel", "rainer", "raja", "ralf", "ralph", "rania", "raphael", "raymond", "rebecca", "rebekah", "regis", "reinhard", "remi", "renate", "renaud", "rene", "rhys", "richard", "rim", "robert", "roberto", "roger", "roland", "rolf", "romain", "ronald", "rory", "rosa", "rosie", "roy", "rudolf", "russell", "ruth", "ryan", "rym", "sabine", "sabri", "sabrina", "salma", "sam", "samantha", "sami", "samir", "samuel", "sandra", "sandrine", "sara", "sarah", "scott", "sean", "sebastian", "sebastien", "selim", "severine", "shannon", "sharon", "shirley", "sihem", "silke", "simon", "simone", "skander", "slim", "sofia", "solene", "sondes", "sonia", "sophia", "sophie", "stacey", "stefan", "stefanie", "stephanie", "stephen", "steven", "stuart", "susan", "susanne", "suzanne", "sven", "swen", "sylvain", "sylvie", "syrine", "taher", "tanja", "tarek", "terence", "teresa", "theo", "theodore", "theresa", "thibault", "thomas", "thorsten", "tiffany", "timothy", "tobias", "toby", "tom", "torsten", "tracey", "tristan", "tyler", "udo", "ugo", "ulrich", "ulrike", "ursula", "uta", "uwe", "valentin", "valerie", "vanessa", "veronique", "victor", "victoria", "vincent", "virginia", "virginie", "volker", "wafa", "walid", "walter", "wassim", "wayne", "wendy", "werner", "wided", "william", "wolfgang", "xavier", "yacine", "yann", "yasmine", "yassine", "yosra", "youssef", "yusuf", "yves", "zied", "zoe"]
)
_NAME = r"[A-ZÀ-Ý][a-zà-ÿ'’]+(?:-[A-ZÀ-Ý][a-zà-ÿ]+)?"
FULL_NAME = re.compile(
    rf"(?<![\w@./])(?P<first>{_NAME})(?: [A-Z]\.)?(?: (?:de|van|von|der|el|al|ben|bin|da|di|la|le))*"
    r" (?P<last>[A-ZÀ-Ý][\w'’]+(?:-[A-ZÀ-Ý][\w]+)?)(?![\w@])"
)
TITLED = re.compile(rf"(?<!\w)(?:Mr|Mrs|Ms|Dr|Prof|Mme|Mlle|Herr|Frau)\.? {_NAME}(?: {_NAME})?")

GREETING = re.compile(
    rf"(?i:\b(?:hello|hi|hey|dear|good (?:morning|afternoon|evening)|welcome(?: back)?|bonjour|bonsoir|cher|ch[eè]re|hallo"
    rf"|liebe[r]?|signed in as|logged in as|cordialement|bien à vous|sincères salutations|(?:best |kind |warm )?regards|sincerely|(?:freundlichen |vielen |liebe )?grü(?:ß|ss)en?)),?(?: |\n)(?P<name>{_NAME}(?: [A-ZÀ-Ý][\w'’\-]+){{1,2}})"
)

MAILBOX = re.compile(rf"(?P<name>{_NAME}(?: [A-ZÀ-Ý][\w'’\-]{{1,30}}){{1,3}}) ?<[^\s<>@]{{1,64}}@")  # From: Name <address>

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
    for m in MAILBOX.finditer(doc.text):
        if _plausible(m.group("name")):
            out.append(Span(m.start("name"), m.end("name"), C.PERSON_NAME, 0.85, K.CONTEXT, "name_rules", "Name in front of an e-mail address"))
    for start, end, score in _entities(doc.text):
        name = doc.text[start:end].strip(" .,:;-'\"")
        if score >= MIN_SCORE and _plausible(name):
            start += doc.text[start:end].index(name)
            # The raw softmax score is over-confident on interface text, so it is capped.
            out.append(Span(start, start + len(name), C.PERSON_NAME, round(min(score, 0.9), 3), K.MODEL, SOURCE,
                            "Recognised as a person name by the local language model"))
    return out
