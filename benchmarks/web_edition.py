"""Measure the browser edition with the same pictures and the same metrics as the desktop engine.

    python benchmarks/web_edition.py --set browser_a --details     tuning pictures
    python benchmarks/web_edition.py --set test --save             the published measure

The engine runs in a real browser (Edge by default). A value counts as VISIBLE when the ink of its characters is not
fully replaced in the file that the browser exports. --details is refused on `test` and on `browser_d`, the control set.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import platform
import statistics
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.platform import disable_power_throttling  # noqa: E402
from app.engines.redaction.image import FILL  # noqa: E402
from benchmarks.metrics import CRITICAL, evaluate, summarise  # noqa: E402

UNSEEN = ("test", "browser_d")


def load(name: str) -> list[dict]:
    if name in ("dev", "test"):
        examples = json.loads((ROOT / f"datasets/annotations/{name}.json").read_text(encoding="utf-8"))["examples"]
        return [e | {"file": str(ROOT / e["file"])} for e in examples]
    folder = ROOT / "datasets/synthetic" / name
    return [e | {"file": str(folder / f"{e['id']}.png")} for e in json.loads((folder / "truth.json").read_text(encoding="utf-8"))]


def visible(original: np.ndarray, exported: np.ndarray, box: list[int]) -> float:
    x, y, w, h = box
    before, after = original[y : y + h, x : x + w].astype(int), exported[y : y + h, x : x + w].astype(int)
    ink = np.abs(before - np.median(before.reshape(-1, 3), axis=0)).max(axis=2) > 60
    return float((ink & (np.abs(after - np.array(FILL)).max(axis=2) > 2)).sum() / max(1, ink.sum()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", required=True, choices=("dev", "test", "browser_a", "browser_b", "browser_c", "browser_d"))
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--save", action="store_true", help="write benchmarks/results/web_<set>.json")
    parser.add_argument("--tuning", default="{}", help="JSON that replaces values of TUNING in frontend/src/web/ocr.ts")
    args = parser.parse_args()
    if args.details and args.set in UNSEEN:
        parser.error(f"{args.set} must stay unseen: its details would turn it into a tuning set")
    disable_power_throttling()
    examples = load(args.set)
    with tempfile.TemporaryDirectory() as folder:
        jobs, output = Path(folder) / "jobs.json", Path(folder) / "out.json"
        jobs.write_text(json.dumps([{"id": e["id"], "file": e["file"]} for e in examples]), encoding="utf-8")
        subprocess.run(["node", str(ROOT / "benchmarks/web_edition.mjs"), str(jobs), str(output), args.channel, args.tuning], check=True)  # noqa: S603, S607
        run = json.loads(output.read_text(encoding="utf-8"))
    results, shown, critical_shown = [], [], 0
    for e, r in zip(examples, run["results"], strict=True):
        original = np.asarray(Image.open(e["file"]).convert("RGB"))
        e["height"], e["width"] = original.shape[:2]
        score = evaluate(e, [{"category": d["category"], "box": [d["bounding_box"][k] for k in ("x", "y", "width", "height")]}
                             for d in r["detections"]])
        results.append(score)
        exported = np.asarray(Image.open(io.BytesIO(base64.b64decode(r["exported"]))).convert("RGB"))
        for t in e["entities"]:
            share = visible(original, exported, t["bounding_box"])
            if share > 0.02:
                shown.append((e["id"], t["category"], round(share, 2)))
                critical_shown += t["category"] in CRITICAL
        if args.details:
            missed = [c for c, d in zip(score["truth"], score["detected"], strict=True) if not d]
            if missed or score["false_positives"]:
                print(f"  {e['id']:30} truth={len(score['truth']):2} missed={missed} false={score['false_positives']}")
    if args.details:
        print("  visible after export:", shown)
    times = sorted(r["elapsed"] for r in run["results"])
    report = {"edition": "web", "set": args.set, "date": date.today().isoformat(), "browser": f"{args.channel} {run['browser']}",
              "os": platform.platform(), "pictures": len(examples), **summarise(results), "values_visible_after_export": len(shown),
              "critical_values_visible_after_export": critical_shown,
              "latency_ms": {"median": round(statistics.median(times)), "max": round(times[-1])}}
    for key in ("pictures", "entities", "precision", "recall", "f1", "critical_entities", "critical_recall", "critical_fully_hidden",
                "values_visible_after_export", "critical_values_visible_after_export", "negative_images", "negative_images_with_alert",
                "latency_ms", "recall_by_category"):
        print(f"{key}: {report.get(key)}")
    if args.save:
        target = ROOT / "benchmarks/results" / f"web_{args.set}.json"
        target.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
