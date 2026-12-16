"""Generate the synthetic dataset: pictures in datasets/synthetic/<split>, annotations in datasets/annotations.

    python scripts/generate_dataset.py --seed 2026 --variants 4
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from datasets.generator.render import DIFFICULTIES, make  # noqa: E402
from datasets.generator.templates import TEMPLATES  # noqa: E402
from datasets.generator.values import Values  # noqa: E402


def generate(seed: int, variants: int) -> None:
    for split, templates in TEMPLATES.items():
        folder = ROOT / "datasets" / "synthetic" / split
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.iterdir():
            old.unlink()
        examples = []
        for t, (scenario, kind, text) in enumerate(templates):
            for v in range(variants):
                # Every template meets different difficulties; across templates each one is used equally often.
                difficulty = DIFFICULTIES[(t * 3 + v * (len(DIFFICULTIES) // variants or 1)) % len(DIFFICULTIES)]
                rng = random.Random(f"{seed}/{split}/{scenario}/{v}")
                data, ext, drawing = make(kind, text, difficulty, Values(rng, split), rng)
                name = f"{split}_{scenario}_{v}"
                (folder / f"{name}.{ext}").write_bytes(data)
                examples.append({
                    "id": name, "file": f"datasets/synthetic/{split}/{name}.{ext}", "scenario": scenario,
                    "layout": kind, "difficulty": difficulty, "width": drawing.image.width,
                    "height": drawing.image.height, "negative": scenario.startswith("negative"),
                    "entities": drawing.entities})
        target = ROOT / "datasets" / "annotations" / f"{split}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({
            "version": 1, "seed": seed, "split": split, "variants": variants,
            "note": "Synthetic data. Boxes are [x, y, width, height]. Values are deliberately not stored.",
            "examples": examples}, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"{split}: {len(examples)} pictures, {sum(len(e['entities']) for e in examples)} annotated entities")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--variants", type=int, default=4, choices=(1, 2, 4, 8))
    args = parser.parse_args()
    generate(args.seed, args.variants)
