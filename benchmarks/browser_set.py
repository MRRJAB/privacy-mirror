"""Second, independent measure: pages rendered by a real browser instead of the Pillow generator.

    python benchmarks/browser_set.py --set a --details       needs an installed Edge or Chrome (--channel)

For every picture: analyse, mask, export, then check the exported file itself. A value counts as LEAKED when its area is
not fully replaced in the exported pixels. Pictures stay in datasets/synthetic/browser_<set>, which Git ignores.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import string
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import numpy as np  # noqa: E402

from app.core.platform import disable_power_throttling  # noqa: E402
from app.engines.detection.image_engine import analyze_image  # noqa: E402
from app.engines.redaction.image import FILL, encode, redact_pixels  # noqa: E402
from app.models.schemas import Mode, RedactionRegion, RedactionStyle  # noqa: E402
from app.policies.builtin import BUILTIN_POLICIES  # noqa: E402
from app.services.image.loader import load_image  # noqa: E402
from benchmarks.browser_scenes import CSS, SCENES  # noqa: E402
from benchmarks.metrics import evaluate, summarise  # noqa: E402
from datasets.generator.values import POOLS, Values  # noqa: E402

PEOPLE = {
    "a": (["Maëlle", "Dorian", "Zeynep", "Callum", "Anouk", "Rashid", "Bronwyn", "Tobias"],
          ["Fontaine", "Aldridge", "Yilmaz", "Petrov", "Vasseur", "Mansour", "Pritchard", "Eklund"]),
    "b": (["Solène", "Garrett", "Nilufer", "Esteban", "Imogen", "Farid", "Wilhelm", "Keiko"],
          ["Charpentier", "Holloway", "Aksoy", "Navarro", "Thackeray", "Belhaj", "Brandt", "Morimoto"]),
    "c": (["Aurélie", "Desmond", "Elif", "Tadeo", "Rowena", "Samira", "Anselm", "Haruto"],
          ["Delacroix", "Fairbanks", "Kaya", "Quintero", "Ashworth", "Zouari", "Lehmann", "Takeda"]),
    "d": (["Capucine", "Malcolm", "Defne", "Joaquin", "Philippa", "Karim", "Ulrich", "Sakura"],
          ["Marchand", "Whitlock", "Demir", "Escobar", "Kingsley", "Trabelsi", "Vogt", "Nakagawa"]),
}


class AuditValues(Values):
    """Same checksummed formats as the dataset, other names, and formats the dataset does not have."""

    def __init__(self, rng: random.Random, which: str):
        super().__init__(rng, "test")
        first, last = PEOPLE[which]
        self.pool = {**POOLS["test"], "first": first, "last": last, "iban": ["FR", "ES"] if which == "a" else ["DE", "NL"] if which == "b" else ["FR", "NL"]}

    def nom(self):
        return self.name()

    def name_de(self):
        return self.name()

    def tel(self):
        return "PHONE", "0" + str(self.r.choice([6, 7])) + "".join(f" {self.r.randint(10, 99)}" for _ in range(4))

    def nir(self):
        body = f"1{self.r.randint(60, 99)}{self.r.randint(10, 12)}{self.r.randint(10, 89)}{self.digits(3)}{self.digits(3)}"
        return "ID_NUMBER", f"{body[0]} {body[1:3]} {body[3:5]} {body[5:7]} {body[7:10]} {body[10:13]} {97 - int(body) % 97:02d}"

    def empid(self):
        return "ID_NUMBER", f"EMP-{self.digits(5)}"

    def mrn(self):
        return "MEDICAL", self.digits(8)

    def openai(self):
        return "API_KEY", "s" + "k-proj-" + self.chars(40)

    def aws_secret(self):
        return "API_KEY", self.chars(40)

    def hexkey(self):
        return "API_KEY", self.chars(32, "0123456789abcdef")

    def opaque(self):
        return "ACCESS_TOKEN", self.chars(43)

    def session(self):
        return "SESSION_ID", self.chars(32, string.ascii_lowercase + string.digits)

    def gitlab(self):
        return "ACCESS_TOKEN", "gl" + "pat-" + self.chars(20)

    def password(self):
        return "PASSWORD", self.r.choice(["Maple", "Tiger", "Comet", "Walnut"]) + self.r.choice("!#$%") + self.digits(4)

    def db(self):
        return "CONNECTION_STRING", f"{'mysql'}://app:{self.chars(10)}@db.example.net:3306/shop"

    def redis(self):
        return "CONNECTION_STRING", f"{'redis'}://:{self.chars(14)}@cache.example.net:6379/0"

    def host(self):
        return "INTERNAL_HOST", "worker-3.prod.internal"

    def ip(self):
        return "INTERNAL_HOST", f"10.{self.r.randint(1, 250)}.{self.r.randint(1, 250)}.{self.r.randint(1, 250)}"

    def org(self):
        return self.client()

    def salaire(self):
        return "SALARY", f"{self.r.randint(28, 95)} {self.r.randint(1, 9)}00 €"

    def gehalt(self):
        return "SALARY", f"{self.r.randint(38, 95)}.{self.r.randint(1, 9)}00 €"

    def dob_de(self):
        return "DATE_OF_BIRTH", f"{self.r.randint(10, 28)}.{self.r.randint(10, 12)}.{self.r.randint(1950, 2002)}"


SHOT = """
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
const [root, folder, channel] = process.argv.slice(1);
const { chromium } = createRequire(root + "/frontend/package.json")("@playwright/test");
const jobs = JSON.parse(readFileSync(folder + "/pages.json", "utf8"));
const browser = await chromium.launch({ channel });
for (const j of jobs) {
  const context = await browser.newContext({ viewport: { width: j.width, height: j.height }, deviceScaleFactor: j.scale, offline: true });
  const page = await context.newPage();
  await page.setContent(j.html);
  await page.screenshot({ path: folder + "/" + j.id + ".png" });
  j.entities = await page.locator("[data-cat]").evaluateAll((nodes, scale) => nodes.flatMap((n) => [...n.getClientRects()].map((r) => ({
    category: n.dataset.cat, bounding_box: [r.x * scale, r.y * scale, r.width * scale, r.height * scale].map(Math.round) }))), j.scale);
  await context.close();
}
await browser.close();
writeFileSync(folder + "/truth.json", JSON.stringify(jobs.map(({ html, ...rest }) => rest)));
"""


def build(which: str, seed: int, channel: str) -> list[dict]:
    folder = ROOT / "datasets" / "synthetic" / f"browser_{which}"
    folder.mkdir(parents=True, exist_ok=True)
    pages = []
    for name, width, height, scale, body in SCENES[which]:
        values = AuditValues(random.Random(f"{seed}/{which}/{name}"), which)

        def insert(m: re.Match, v=values) -> str:
            text = getattr(v, m.group(2))()[1]
            return f'<span data-cat="{m.group(1)}">{text}</span>'

        html = re.sub(r"\[\[(\w+)\|(\w+)\]\]", insert, body)
        pages.append({"id": name, "width": width, "height": height, "scale": scale, "negative": name.startswith("neg_"),
                      "difficulty": "browser", "html": f"<!doctype html><meta charset=utf-8><style>{CSS}html,body{{height:100%}}</style>{html}"})
    (folder / "pages.json").write_text(json.dumps(pages), encoding="utf-8")
    subprocess.run(["node", "--input-type=module", "-e", SHOT, str(ROOT), str(folder), channel], check=True)  # noqa: S603, S607
    return json.loads((folder / "truth.json").read_text(encoding="utf-8"))


def measure(which: str, seed: int, channel: str, details: bool) -> dict:
    policy, results, leaked, total = BUILTIN_POLICIES["default"], [], [], 0
    for e in build(which, seed, channel):
        data = (ROOT / "datasets" / "synthetic" / f"browser_{which}" / f"{e['id']}.png").read_bytes()
        analysis, _ = analyze_image(data, policy, Mode.INTELLIGENT)
        assert all(s.status == "ok" for s in analysis.engines), analysis.engines
        e["width"], e["height"] = analysis.width, analysis.height
        r = evaluate(e, [{"category": d.category.value, "box": [d.bounding_box.x, d.bounding_box.y, d.bounding_box.width,
                                                               d.bounding_box.height]} for d in analysis.detections])
        results.append(r)
        regions = [RedactionRegion(bounding_box=d.bounding_box, category=d.category) for d in analysis.detections]
        exported = load_image(encode(redact_pixels(load_image(data).pixels, regions, RedactionStyle.OPAQUE, 3), "png")).pixels
        original = load_image(data).pixels
        for t in e["entities"]:
            x, y, w, h = t["bounding_box"]
            area, before = exported[y : y + h, x : x + w].astype(int), original[y : y + h, x : x + w].astype(int)
            # Only ink matters: the line box of a browser also contains empty background above and below the glyphs.
            ink = np.abs(before - np.median(before.reshape(-1, 3), axis=0)).max(axis=2) > 60
            visible = ink & (np.abs(area - np.array(FILL)).max(axis=2) > 2)
            total += 1
            share = float(visible.sum() / max(1, ink.sum()))
            if share > 0.02:
                leaked.append((e["id"], t["category"], round(share, 2)))
        if details:
            missed = [c for c, d in zip(r["truth"], r["detected"], strict=True) if not d]
            print(f"  {e['id']:18} truth={len(r['truth']):2} missed={missed} false={r['false_positives']}")
    if details:
        print("  still visible in the exported file:", leaked)
    summary = summarise(results)
    summary |= {"set": which, "seed": seed, "pictures": len(results), "values": total, "values_visible_after_export": len(leaked)}
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", choices=sorted(SCENES), default="a")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--details", action="store_true", help="refused on set d, which must stay unseen")
    args = parser.parse_args()
    if args.details and args.set == "d":
        parser.error("set d is the control set: its details would turn it into a tuning set")
    disable_power_throttling()
    report = measure(args.set, args.seed, args.channel, args.details)
    for key in ("pictures", "values", "precision", "recall", "f1", "critical_entities", "critical_recall", "values_visible_after_export",
                "negative_images", "negative_images_with_alert", "recall_by_category"):
        print(f"{key}: {report[key]}")
    target = ROOT / "benchmarks" / "results" / f"browser_set_{args.set}.json"
    target.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
