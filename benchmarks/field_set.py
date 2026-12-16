"""Measure of labelled sensitive data in four languages, for both editions, on screens drawn by a real browser.

    python benchmarks/field_set.py --set tune --edition desktop --details
    python benchmarks/field_set.py --set final --edition web --save

Every screen of field_scenes.py is drawn four times, with other values, another theme, scale, size and compression.
Pictures stay in datasets/synthetic/fields_<set>, which Git ignores. The misses of "eval" were read after its
first run, which is kept in results/fields_eval_*_first.json. --details is refused on "final", which was written afterwards.
Reported: detection per category, share of the words that the OCR read, masks, and values still visible after export.
"""

from __future__ import annotations

import argparse
import base64
import html as markup
import io
import json
import platform
import random
import re
import statistics
import string
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.platform import disable_power_throttling  # noqa: E402
from app.engines.redaction.image import FILL  # noqa: E402
from benchmarks.browser_set import AuditValues  # noqa: E402
from benchmarks.field_scenes import EVAL, FINAL, TUNE  # noqa: E402
from benchmarks.metrics import evaluate, summarise  # noqa: E402

PEOPLE = {
    "tune": {
        "first": ["Salma", "Amine", "Nesrine"], "last": ["Trabelsi", "Jlassi", "Bouazizi"], "first_fr": ["Camille", "Lucas"], "last_fr": ["Fournier", "Girard"],
        "first_de": ["Jonas", "Lena"], "last_de": ["Schäfer", "Krüger"], "first_en": ["Emily", "Daniel"], "last_en": ["Carter", "Hughes"],
        "first_ar": ["سلمى", "أمين"], "last_ar": ["الطرابلسي", "الجلاصي"], "city_ar": ["تونس", "صفاقس"], "city_tn": ["Sfax", "Bizerte"], "city_en": ["Bristol"],
        "org": ["Norvik Maritime"], "project": ["Bluebird"], "street_tn": ["12 rue Ibn Khaldoun"], "zip": ["2080 Ariana"], "street_fr": ["8 rue des Lilas, 69003 Lyon"],
        "street_de": ["Gartenstraße 14, 50667 Köln"], "street_ar": ["12 شارع الحبيب بورقيبة، تونس"], "diag_fr": ["Asthme modéré"], "diag_de": ["Chronische Migräne"],
        "diag_en": ["Seasonal allergy"], "diag_ar": ["داء السكري"], "drug": ["Metformin 500 mg"], "words": ["jasmin", "bonjour", "Sommerregen", "ExamplePassword"],
    },
    "eval": {
        "first": ["Yasmine", "Hamza", "Rim", "Walid", "Emna", "Mehdi"], "last": ["Gharbi", "Mejri", "Chaabane", "Ayari", "Hammami", "Dridi"],
        "first_fr": ["Manon", "Théo", "Élodie", "Baptiste"], "last_fr": ["Lefèvre", "Moreau", "Perrin", "Chevalier"],
        "first_de": ["Greta", "Moritz", "Annika", "Felix"], "last_de": ["Böhm", "Weiß", "Hartmann", "Zimmermann"],
        "first_en": ["Harriet", "Owen", "Grace", "Marcus"], "last_en": ["Pemberton", "Lowell", "Sinclair", "Abbott"],
        "first_ar": ["ياسمين", "حمزة", "وليد", "آمنة"], "last_ar": ["الغربي", "الماجري", "العياري", "الدريدي"], "city_ar": ["سوسة", "القيروان", "قابس"],
        "city_tn": ["Monastir", "Gabès", "Kairouan"], "city_en": ["Leeds", "Cardiff", "Dublin"],
        "org": ["Solvane Pharma", "Quillon Logistics", "Meridian Textiles"], "project": ["Redwood", "Falconer", "Silverline"],
        "street_tn": ["27 avenue Habib Thameur", "5 rue de Carthage"], "zip": ["4000 Sousse", "3000 Sfax", "8000 Nabeul"],
        "street_fr": ["31 boulevard Voltaire, 35000 Rennes", "4 impasse du Moulin, 59800 Lille"],
        "street_de": ["Lindenallee 7, 04109 Leipzig", "Schulstraße 52, 55116 Mainz"], "street_ar": ["5 نهج قرطاج، سوسة", "27 شارع الجمهورية، قابس"],
        "diag_fr": ["Hypertension artérielle", "Anémie ferriprive"], "diag_de": ["Verdacht auf Bronchitis"], "diag_en": ["Moderate asthma", "Iron deficiency"],
        "diag_ar": ["ارتفاع ضغط الدم", "حساسية موسمية"], "drug": ["Salbutamol 100 mcg", "Amoxicillin 500 mg"],
        "words": ["tournesol", "Regenbogen", "myfavouritecat", "SunnyWindow", "chocolat"],
    },
    "final": {
        "first": ["Ghazi", "Amna", "Bechir", "Olfa", "Zouhair"], "last": ["Ben Youssef", "Khelifi", "Saidani", "Mabrouk", "Ferchichi"],
        "first_fr": ["Capucine", "Gaspard", "Solenn", "Ulysse"], "last_fr": ["Delacroix", "Vasseur", "Rolland", "Besson"],
        "first_de": ["Wiebke", "Hartmut", "Jule", "Benno"], "last_de": ["Möller", "Vogt", "Lindner", "Pfeiffer"],
        "first_en": ["Beatrix", "Desmond", "Tabitha", "Clive"], "last_en": ["Ashworth", "Fairley", "Holloway", "Trent"],
        "first_ar": ["الهادي", "منيرة", "بلال", "سنية"], "last_ar": ["السعيداني", "المبروك", "الخليفي"], "city_fr": ["Angers", "Colmar", "Quimper"],
        "org": ["Tarnwell Foods", "Ostrava Glass", "Bellmere Studios"], "project": ["Kingfisher", "Northlight"],
        "street_fr": ["18 rue de la République, 21000 Dijon", "62 allée des Tilleuls, 44000 Nantes"], "street_en": ["14 Harbour Road, Galway H91 X2P4", "230 Maple Street, Springfield IL 62704"],
        "street_de": ["Am Markt 3, 18055 Rostock", "Bergweg 19, 79098 Freiburg"], "diag_de": ["Akute Sinusitis", "Diabetes Typ 2"],
        "diag_ar": ["التهاب المفاصل", "الربو المزمن"], "drug": ["Ibuprofen 400 mg", "Ramipril 5 mg"],
        "words": ["papillon", "winterabend", "BlueKettle", "cinnamon", "Montagne"],
    },
}


class FieldValues(AuditValues):
    def __init__(self, rng: random.Random, which: str):
        super().__init__(rng, "d")
        self.people = PEOPLE[which]

    def one(self, key: str) -> str:
        return self.r.choice(self.people[key])

    def __getattr__(self, name: str):
        """name_tn, first_de, diag_fr... come straight from the lists above."""
        if name.startswith("__") or name == "people":
            raise AttributeError(name)
        if name.startswith("name_"):
            lang = name[4:].replace("_tn", "")
            return lambda: ("", f"{self.one('first' + lang)} {self.one('last' + lang)}")
        if name in self.people:
            return lambda: ("", self.one(name))
        raise AttributeError(name)

    def email(self): return "", f"{self.r.choice(['m.perrin', 'owen.lowell', 'g.boehm', 'contact.rim'])}@example.{self.r.choice(['net', 'org'])}"
    def word(self): return "", self.one("words")
    def digits8(self): return "", self.digits(8)
    def pw(self): return "", self.r.choice([self.one("words") + self.digits(2), self.one("words").title() + self.r.choice("!#@$") + self.digits(3), self.chars(10)])
    def pin(self): return "", self.digits(4)
    def pin6(self): return "", self.digits(6)
    def otp(self): return "", self.r.choice([self.digits(6), f"{self.digits(3)} {self.digits(3)}"])
    def camel(self): return "", "".join(w.title() if i else w for i, w in enumerate(self.r.sample(["arbitrary", "sample", "north", "river", "backup", "engine", "example"], 3)))
    def random24(self): return "", self.chars(24)
    def random10(self): return "", self.chars(10)
    def digits13(self): return "", self.digits(13)
    def addr_en(self): return "", self.one("street_en")
    def recovery(self): return "", f"{self.chars(5, string.ascii_lowercase)}-{self.digits(5)}"
    def phrase(self): return "", " ".join(self.r.sample(["violet", "tram", "lemon", "quartz", "river", "candle", "paper", "orbit"], 6))
    def account(self): return "", self.digits(self.r.choice([8, 11, 13]))
    def cin(self): return "", self.r.choice("01") + self.digits(7)

    def rib(self):
        body = f"{self.r.randint(1, 35):02d}{self.digits(3)}{self.digits(13)}"
        full = body + f"{97 - int(body + '00') % 97:02d}"
        return "", self.r.choice([full, f"{full[:2]} {full[2:5]} {full[5:18]} {full[18:]}"])

    def iban_of(self, country: str, bban: str) -> str:
        number = int("".join(str(int(c, 36)) for c in bban + country + "00"))
        full = f"{country}{98 - number % 97:02d}{bban}"
        return " ".join(full[i : i + 4] for i in range(0, len(full), 4))

    def iban_tn(self): return "", self.iban_of("TN", self.rib()[1].replace(" ", ""))
    def iban_de(self): return "", self.iban_of("DE", self.digits(18))
    def bic(self): return "", f"{self.chars(4, string.ascii_uppercase)}TNTT"
    def bic_de(self): return "", f"{self.chars(4, string.ascii_uppercase)}DEFF{self.r.choice(['', 'XXX'])}"
    def expiry(self): return "", f"{self.r.randint(1, 12):02d}/{self.r.randint(27, 32)}"
    def cvv(self): return "", self.digits(3)
    def tnd(self): return "", f"{self.r.randint(1, 4)} {self.digits(3)},{self.digits(3)} {self.r.choice(['TND', 'DT'])}"
    def tnd_ar(self): return "", f"{self.digits(4)} دينار"
    def eur_en(self): return "", f"{self.r.randint(28, 95)},{self.digits(3)} EUR"
    def eur_fr(self): return "", f"{self.r.randint(2, 9)} {self.digits(3)} €"
    def eur_de(self): return "", f"{self.r.randint(2, 9)}.{self.digits(3)},{self.digits(2)} €"
    def phone_tn_local(self): return "", f"{self.r.choice([20, 22, 55, 98])} {self.digits(3)} {self.digits(3)}"
    def phone_tn(self): return "", f"+216 {self.phone_tn_local()[1]}"
    def phone_fr(self): return "", "0" + str(self.r.choice([6, 7])) + "".join(f" {self.r.randint(10, 99)}" for _ in range(4))
    def phone_de(self): return "", f"01{self.r.choice([51, 60, 71])} {self.digits(8)}"
    def phone_en(self): return "", f"+44 7700 900{self.digits(3)}"
    def dob(self): return f"{self.r.randint(1, 28):02d}", f"{self.r.randint(1, 12):02d}", str(self.r.randint(1955, 2004))
    def dob_fr(self): return "", "/".join(self.dob())
    def dob_de(self): return "", ".".join(self.dob())
    def dob_en(self): return "", f"{self.r.randint(1, 28)} {self.r.choice(['March', 'July', 'October'])} {self.r.randint(1955, 2004)}"
    def addr_tn(self): return "", f"{self.one('street_tn')}, {self.one('zip')}"
    def addr_fr(self): return "", self.one("street_fr")
    def addr_de(self): return "", self.one("street_de")
    def addr_ar(self): return "", self.one("street_ar")
    def zip_tn(self): return "", self.one("zip")
    def passport(self): return "", self.chars(1, "KMPZ") + self.digits(6)
    def ausweis(self): return "", "L" + self.chars(8, "0123456789CFGHJKLMNPRTVWXYZ")
    def licence(self): return "", f"{self.digits(2)}/{self.digits(6)}"
    def residence(self): return "", self.digits(10)
    def matricule(self): return "", self.digits(5)
    def mf(self): return "", f"{self.digits(7)}{self.chars(1, 'ABCDEFGH')}/A/M/000"
    def ref(self): return "", self.r.choice([f"{self.digits(4)}-{self.digits(4)}", f"C{self.digits(6)}"])
    def trx(self): return "", f"TRX-{self.digits(8)}"
    def ticket(self): return "", self.r.choice([f"REQ-{self.digits(5)}", f"2026/{self.digits(5)}"])
    def patient(self): return "", self.digits(8)
    def kvnr(self): return "", self.chars(1, "ABCDEFGH") + self.digits(9)

    def steuer(self):
        digits = self.r.sample("0123456789", 9)
        digits.insert(self.r.randint(1, 9), digits[0])
        if digits[0] == "0":
            digits = [{"0": "1", "1": "0"}.get(d, d) for d in digits]
        product = 10
        for c in digits:
            product = ((int(c) + product) % 10 or 10) * 2 % 11
        full = "".join(digits) + str((11 - product) % 10)
        return "", self.r.choice([full, f"{full[:2]} {full[2:5]} {full[5:8]} {full[8:]}"])

    def rvnr(self):
        d, m, y = self.dob()
        letter, body = self.chars(1, string.ascii_uppercase), f"{self.r.randint(10, 80)}{d}{m}{y[2:]}"
        serial = self.digits(2)
        number = f"{body}{ord(letter) - 64:02d}{serial}"
        total = sum(sum(divmod(int(c) * f, 10)) for c, f in zip(number, (2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1), strict=True))
        return "", f"{body[:2]} {body[2:]} {letter} {serial}{total % 10}"


THEMES = [  # background, text, quiet text, line, panel
    ("#ffffff", "#1b1f24", "#667080", "#dde2e8", "#f4f6f8"), ("#1e1f22", "#e4e6ea", "#9aa1ab", "#3a3d43", "#292b2f"),
    ("#fbf8f1", "#2d2a24", "#7b7466", "#e2dccd", "#f1ecdf"), ("#0f2233", "#e2ecf5", "#8fa6ba", "#274058", "#17304a"),
]
# font of the page, size, scale, width, JPEG quality or None
LOOKS = [("'Segoe UI'", 14, 1, 900, None), ("Arial", 14, 1.5, 820, None), ("Verdana", 13, 1.25, 1150, 78), ("Calibri", 17, 2, 700, None)]
MONO = ["Consolas", "'Courier New'", "'Cascadia Mono',Consolas", "'Lucida Console'"]
TITLES = {"en": "Untitled - Notepad", "fr": "Sans titre - Bloc-notes", "de": "Unbenannt - Editor", "ar": "بدون عنوان - المفكرة"}


def page(kind: str, lang: str, body: str, variant: int) -> str:
    (bg, ink, quiet, line, panel), (font, size, *_rest) = THEMES[variant], LOOKS[variant]
    mono, rtl = MONO[variant], lang == "ar"
    rows = [[c.strip() for c in ln.split(" | ")] for ln in body.split("\n")]
    bar = f'<div style="background:{panel};padding:9px 14px;font-size:12px;color:{quiet}">{{}}</div>'
    if kind == "notepad":
        inner = bar.format(TITLES[lang]) + f'<div style="font:{size + 1}px {mono};white-space:pre-wrap;padding:10px 12px 220px">{body}</div>'
    elif kind in ("terminal", "ide"):
        if kind == "ide":
            body = "\n".join(f'<span style="color:{quiet}">{i:>3}  </span>{ln}' for i, ln in enumerate(body.split("\n"), 1))
        inner = bar.format("bash" if kind == "terminal" else "settings - Editor") + f'<div style="font:{size}px {mono};white-space:pre-wrap;word-break:break-all;line-height:1.5;padding:14px">{body}</div>'
    elif kind in ("mail", "doc"):
        inner = f'<div style="white-space:pre-wrap;line-height:1.7;padding:26px 34px">{body}</div>'
    elif kind == "form":
        inner = '<div style="padding:24px 30px">' + "".join(
            f'<div style="display:flex;padding:8px 0;border-bottom:1px solid {line}"><div style="width:270px;color:{quiet}">{a}{" :" if variant % 2 else ""}</div><div>{b}</div></div>' for a, b in rows) + "</div>"
    elif kind == "card":
        inner = f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:22px;padding:28px;margin:18px;background:{panel};border-radius:10px">' + "".join(
            f'<div><div style="color:{quiet};font-size:{size - 1}px;margin-bottom:5px">{a}</div><div>{b}</div></div>' for a, b in rows) + "</div>"
    elif kind in ("table", "sheet"):
        border = f"border:1px solid {line}" if kind == "sheet" else f"border-bottom:1px solid {line}"
        cells = lambda row, tag: "".join(f'<{tag} style="text-align:start;padding:8px 12px;{border}">{c}</{tag}>' for c in row)  # noqa: E731
        inner = '<table style="border-collapse:collapse;margin:20px">' + "".join(f"<tr>{cells(r, 'td' if i or kind == 'sheet' else 'th')}</tr>" for i, r in enumerate(rows)) + "</table>"
    else:  # chat
        inner = '<div style="padding:20px">' + "".join(
            f'<div style="width:fit-content;max-width:75%;margin:9px 0;{"margin-inline-start:auto;" if ln.startswith("&gt; ") else ""}padding:9px 14px;border-radius:14px;background:{panel}">{ln.removeprefix("&gt; ")}</div>'
            for ln in body.split("\n")) + "</div>"
    return (f'<!doctype html><meta charset=utf-8><style>*{{box-sizing:border-box}}body{{margin:0;min-height:300px;background:{bg};color:{ink};font:{size}px {font},\'Segoe UI\',sans-serif}}</style>'
            f'<div {"dir=rtl" if rtl else ""}>{inner}</div>')


SHOT = """
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
const [root, folder, channel] = process.argv.slice(1);
const { chromium } = createRequire(root + "/frontend/package.json")("@playwright/test");
const jobs = JSON.parse(readFileSync(folder + "/pages.json", "utf8"));
const browser = await chromium.launch({ channel });
for (const j of jobs) {
  const context = await browser.newContext({ viewport: { width: j.view, height: 300 }, deviceScaleFactor: j.scale, offline: true });
  const page = await context.newPage();
  await page.setContent(j.html);
  await page.screenshot({ path: folder + "/" + j.id + ".png", fullPage: true });
  j.text = await page.evaluate(() => document.body.innerText);
  j.entities = await page.locator("[data-cat]").evaluateAll((nodes, scale) => nodes.flatMap((n) => {
    const lines = []; // Arabic and digits in one value give several rectangles on the same line
    for (const r of n.getClientRects()) {
      if (r.width < 1) continue;
      const line = lines.find((l) => Math.abs(l.y - r.y) < 0.5 * r.height);
      if (line) [line.x, line.right] = [Math.min(line.x, r.x), Math.max(line.right, r.right)];
      else lines.push({ x: r.x, right: r.right, y: r.y, height: r.height });
    }
    return lines.map((l) => ({ category: n.dataset.cat, bounding_box: [l.x * scale, l.y * scale, (l.right - l.x) * scale, l.height * scale].map(Math.round) }));
  }), j.scale);
  await context.close();
}
await browser.close();
writeFileSync(folder + "/truth.json", JSON.stringify(jobs.map(({ html, ...rest }) => rest)));
"""


def build(which: str, channel: str) -> list[dict]:
    folder = ROOT / "datasets/synthetic" / f"fields_{which}"
    if (folder / "truth.json").exists():
        return json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    folder.mkdir(parents=True, exist_ok=True)
    pages = []
    for name, kind, lang, body in {"tune": TUNE, "eval": EVAL, "final": FINAL}[which]:
        for variant, (_, _, scale, view, quality) in enumerate(LOOKS):
            values = FieldValues(random.Random(f"fields/{which}/{name}/{variant}"), which)

            def insert(m: re.Match, v=values) -> str:
                return f'<span data-cat="{m.group(1)}">{markup.escape(getattr(v, m.group(2))()[1])}</span>'

            content = re.sub(r"\[\[(\w+)\|(\w+)\]\]", insert, markup.escape(body, quote=False).replace("&amp;", "&"))
            pages.append({"id": f"{name}_{variant}", "kind": kind, "language": lang, "view": view, "scale": scale, "quality": quality, "negative": name.startswith("neg_"),
                          "difficulty": kind, "html": page(kind, lang, content, variant)})
    (folder / "pages.json").write_text(json.dumps(pages), encoding="utf-8")
    subprocess.run(["node", "--input-type=module", "-e", SHOT, str(ROOT), str(folder), channel], check=True)  # noqa: S603, S607
    truth = json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    for e in truth:
        png = folder / f"{e['id']}.png"
        with Image.open(png) as picture:
            e["width"], e["height"] = picture.size
            e["file"] = str(png if e["quality"] is None else png.with_suffix(".jpg"))
            if e["quality"]:
                picture.convert("RGB").save(e["file"], quality=e["quality"])
    (folder / "truth.json").write_text(json.dumps(truth, ensure_ascii=False), encoding="utf-8")
    return truth


def words(text: str) -> list[str]:
    flat = "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) not in ("Cf", "Mn"))
    return re.findall(r"[^\s:|=•·]+", flat)


def visible(original: np.ndarray, exported: np.ndarray, box: list[int]) -> float:
    x, y, w, h = box
    before, after = original[y : y + h, x : x + w].astype(int), exported[y : y + h, x : x + w].astype(int)
    ink = np.abs(before - np.median(before.reshape(-1, 3), axis=0)).max(axis=2) > 60
    return float((ink & (np.abs(after - np.array(FILL)).max(axis=2) > 2)).sum() / max(1, ink.sum()))


def run_desktop(examples: list[dict]) -> list[dict]:
    from app.engines.detection.image_engine import analyze_image
    from app.engines.redaction.image import encode, redact_pixels
    from app.models.schemas import Mode, RedactionRegion, RedactionStyle
    from app.policies.builtin import BUILTIN_POLICIES
    from app.services.image.loader import load_image

    out = []
    analyze_image(Path(examples[0]["file"]).read_bytes(), BUILTIN_POLICIES["default"], Mode.INTELLIGENT)  # loads the models
    for e in examples:
        data = Path(e["file"]).read_bytes()
        t0 = time.perf_counter()
        analysis, doc = analyze_image(data, BUILTIN_POLICIES["default"], Mode.INTELLIGENT)
        elapsed = 1000 * (time.perf_counter() - t0)
        assert all(s.status == "ok" for s in analysis.engines), analysis.engines
        regions = [RedactionRegion(bounding_box=d.bounding_box, category=d.category) for d in analysis.detections]
        out.append({"elapsed": elapsed, "text": doc.text, "detections": [d.model_dump(mode="json") for d in analysis.detections],
                    "exported": encode(redact_pixels(load_image(data).pixels, regions, RedactionStyle.OPAQUE, 3), "png")})
    return out


def run_web(examples: list[dict], channel: str, tuning: str) -> list[dict]:
    with tempfile.TemporaryDirectory() as folder:
        jobs, output = Path(folder) / "jobs.json", Path(folder) / "out.json"
        jobs.write_text(json.dumps([{"id": e["id"], "file": e["file"], "text": True} for e in examples]), encoding="utf-8")
        subprocess.run(["node", str(ROOT / "benchmarks/web_edition.mjs"), str(jobs), str(output), channel, tuning], check=True)  # noqa: S603, S607
        results = json.loads(output.read_text(encoding="utf-8"))["results"]
    return [r | {"exported": base64.b64decode(r["exported"])} for r in results]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", choices=("tune", "eval", "final"), required=True)
    parser.add_argument("--edition", choices=("desktop", "web"), required=True)
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--tuning", default="{}")
    parser.add_argument("--only", default="", help="names that contain this text")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.set == "final" and (args.details or args.only):
        parser.error("final must stay unseen: its details would turn it into a tuning set")
    disable_power_throttling()
    examples = [e for e in build(args.set, args.channel) if args.only in e["id"]]
    runs = run_desktop(examples) if args.edition == "desktop" else run_web(examples, args.channel, args.tuning)
    results, shown, read, by_language = [], 0, defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for e, r in zip(examples, runs, strict=True):
        score = evaluate(e, [{"category": d["category"], "box": [d["bounding_box"][k] for k in ("x", "y", "width", "height")]} for d in r["detections"]])
        results.append(score)
        with Image.open(e["file"]) as a, Image.open(io.BytesIO(r["exported"])) as b:
            original, exported = np.asarray(a.convert("RGB")), np.asarray(b.convert("RGB"))
        left = [t["category"] for t in e["entities"] if visible(original, exported, t["bounding_box"]) > 0.02]
        shown += len(left)
        have, want = words(r["text"]), words(e["text"])
        joined = "".join(have)
        read[e["language"]][0] += sum(w in joined for w in want)
        read[e["language"]][1] += len(want)
        by_language[e["language"]][0] += sum(score["detected"])
        by_language[e["language"]][1] += len(score["detected"])
        if args.details:
            missed = [c for c, d in zip(score["truth"], score["detected"], strict=True) if not d]
            if missed or score["false_positives"] or left:
                print(f"== {e['id']:18} missed={missed} false={score['false_positives']} visible={left}")
                print("   " + r["text"].replace("\n", "\n   "))
    times = sorted(r["elapsed"] for r in runs)
    report = {
        "edition": args.edition, "set": args.set, "date": date.today().isoformat(), "os": platform.platform(), "pictures": len(examples), **summarise(results),
        "values_visible_after_export": shown, "words_read": {k: round(a / b, 4) for k, (a, b) in sorted(read.items())},
        "recall_by_language": {k: {"n": b, "recall": round(a / b, 4)} for k, (a, b) in sorted(by_language.items()) if b},
        "latency_ms": {"median": round(statistics.median(times)), "p95": round(times[int(0.95 * (len(times) - 1))]), "max": round(times[-1])},
    }
    for key in ("pictures", "entities", "precision", "recall", "f1", "critical_entities", "critical_recall", "critical_fully_hidden", "mean_iou", "fully_hidden",
                "values_visible_after_export", "negative_images", "negative_images_with_alert", "words_read", "recall_by_language", "latency_ms"):
        print(f"{key}: {report[key]}")
    for c, v in report["recall_by_category"].items():
        print(f"   {c:20} n={v['n']:3} recall={v['recall']:.2f} false={report['false_positives_by_category'].get(c, 0)}")
    print("   other false positives:", {c: n for c, n in report["false_positives_by_category"].items() if c not in report["recall_by_category"]})
    if args.save:
        target = ROOT / "benchmarks/results" / f"fields_{args.set}_{args.edition}.json"
        target.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
