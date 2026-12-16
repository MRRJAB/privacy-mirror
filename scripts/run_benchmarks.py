"""Measure the real engines on the synthetic dataset.

    python scripts/run_benchmarks.py --split dev --modes C --details     tuning loop (never writes the report)
    python scripts/run_benchmarks.py                                     test split, modes A B C, report and charts
    python scripts/run_benchmarks.py --llm-examples 20                   also mode D, next to mode C on the same subset
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import sys
import threading
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psutil  # noqa: E402

from app.core.platform import disable_power_throttling  # noqa: E402
from app.detectors.contextual import llm  # noqa: E402
from app.engines.detection.image_engine import analyze_image  # noqa: E402
from app.engines.detection.text_engine import Pipeline  # noqa: E402
from app.models.schemas import Mode  # noqa: E402
from app.policies.builtin import BUILTIN_POLICIES  # noqa: E402
from benchmarks.metrics import evaluate, summarise  # noqa: E402

MODES = {
    "A": ("OCR + rules", Pipeline(ner=False, context=False, vision=False)),
    "B": ("OCR + rules + NER", Pipeline(ner=True, context=False, vision=False)),
    "C": ("OCR + rules + NER + vision + context", Pipeline()),
    "D": ("Mode C + local LLM", Pipeline(llm=True)),
}


class PeakMemory:
    """Peak resident memory of this process while the block runs."""

    def __enter__(self):
        self.peak, self._stop = 0, threading.Event()
        self._thread = threading.Thread(target=self._watch, daemon=True)
        self._thread.start()
        return self

    def _watch(self):
        process = psutil.Process()
        while not self._stop.is_set():
            self.peak = max(self.peak, process.memory_info().rss)
            self._stop.wait(0.05)

    def __exit__(self, *_):
        self._stop.set()
        self._thread.join()


def run_mode(key: str, examples: list[dict], details: bool) -> dict:
    policy, results, times, failures = BUILTIN_POLICIES["default"], [], [], []
    with PeakMemory() as memory:
        for e in examples:
            data = (ROOT / e["file"]).read_bytes()
            t0 = time.perf_counter()
            analysis, _ = analyze_image(data, policy, Mode.INTELLIGENT, pipeline=MODES[key][1])
            times.append(time.perf_counter() - t0)
            failures += [f"{e['id']}: {s.name} {s.status}" for s in analysis.engines if s.status in ("failed", "unavailable")]
            predictions = [{"category": d.category.value, "source": d.source, "box": [
                d.bounding_box.x, d.bounding_box.y, d.bounding_box.width, d.bounding_box.height]} for d in analysis.detections]
            r = evaluate(e, predictions)
            results.append(r)
            if details:
                missed = [c for c, d in zip(r["truth"], r["detected"], strict=True) if not d]
                if missed or r["false_positives"]:
                    print(f"  {e['id']:34} {e['difficulty']:12} missed={missed} false={r['false_positives']}")
    ordered = sorted(times)
    summary = {"label": MODES[key][0], "images": len(examples), **summarise(results), "engine_failures": failures,
               "latency_ms": {"mean": round(1000 * statistics.fmean(times)), "median": round(1000 * statistics.median(times)),
                              "p95": round(1000 * ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))])},
               "peak_rss_mb": round(memory.peak / 2**20)}
    show = ("precision", "recall", "f1", "critical_recall", "critical_fully_hidden", "effective_coverage", "mean_iou",
            "false_positive_rate", "latency_ms", "peak_rss_mb")
    print(f"{key} {MODES[key][0]}: " + ", ".join(f"{k}={summary[k]}" for k in show), flush=True)
    return summary


def video_benchmark(frames: int = 90) -> dict | None:
    """A synthetic 1280x720 screen recording: typing, one scene change and a scrolling part."""
    import shutil
    import subprocess
    import tempfile

    import numpy as np
    from PIL import Image

    from app.core.cancel import CancelToken
    from app.models.schemas import VideoRedactRequest
    from app.services.video import ffmpeg, processor
    from datasets.generator.render import font

    if not ffmpeg.available():
        return None
    from PIL import ImageDraw

    key = "gh" + "p_" + "Zk31LmQz71TnVbXw93RsYpEuHc45JfGi6WqA"
    typed = f"export GITHUB_TOKEN={key}"
    mono, secret, pictures = font(True, 20), [], []
    for i in range(frames):
        im = Image.new("RGB", (1280, 720), "#0f172a")
        d = ImageDraw.Draw(im)
        if i < 60:  # typing, then a still picture
            n = min(len(typed), i * 2)
            d.text((40, 60), "$ " + typed[:n], font=mono, fill="#e2e8f0")
            d.text((40, 120), "Deploy notes for the weekly release", font=mono, fill="#e2e8f0")
            secret.append(n == len(typed))
        else:  # scrolling page
            y = 600 - (i - 60) * 12
            d.text((40, y), f"token: {key}", font=mono, fill="#e2e8f0")
            d.text((40, y + 60), "Nothing else to see here", font=mono, fill="#e2e8f0")
            secret.append(True)
        pictures.append(np.asarray(im).tobytes())
    with tempfile.TemporaryDirectory() as tmp:
        source, target = Path(tmp) / "in.mp4", Path(tmp) / "out.mp4"
        subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1280x720", "-r",  # noqa: S603
                        "15", "-i", "pipe:0", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(source)],
                       input=b"".join(pictures), check=True)
        token, t0 = CancelToken(), time.perf_counter()
        analysis = processor.analyze_video(source, BUILTIN_POLICIES["default"], Mode.INTELLIGENT, token, lambda p: None)
        t1 = time.perf_counter()
        request = VideoRedactRequest(job_id="0" * 32)
        processor.redact_video(source, target, analysis, request, token, lambda p: None)
        t2 = time.perf_counter()
        report = processor.verify_video(target, analysis, request, token, lambda p: None, BUILTIN_POLICIES["default"])
        covered = set()
        for t in analysis.tracks:
            if t.category.value in ("ACCESS_TOKEN", "API_KEY"):
                covered |= set(range(t.first_frame, t.last_frame + 1))
        exposed = [i for i, s in enumerate(secret) if s and i not in covered]
        # Independent check: read every exported frame again and look for the key.
        from app.engines.detection.image_engine import ocr_engine

        readable = sum(key[4:16] in "".join(ln.text for ln in ocr_engine.read(f)).replace(" ", "")
                       for f in ffmpeg.read_frames(target, analysis.video))
    result = {"resolution": "1280x720", "frames": analysis.coverage.frames_decoded,
              "frames_read_again": analysis.coverage.frames_analyzed, "frames_identical": analysis.coverage.frames_reused,
              "frames_with_secret": sum(secret), "frames_with_secret_not_tracked": len(exposed),
              "exported_frames_with_readable_secret": readable, "masked_area_failures": report.residual,
              "analysis_fps": round(len(secret) / (t1 - t0), 2), "export_fps": round(len(secret) / (t2 - t1), 2)}
    print("video", result, flush=True)
    return result


def live_benchmark() -> dict:
    """Frames of the test pictures sent one after the other, as the browser does."""
    import io

    from PIL import Image

    from app.services.live.shield import LiveShield

    shield, changed, still, blocked = LiveShield(BUILTIN_POLICIES["default"]), [], [], 0
    files = sorted((ROOT / "datasets" / "synthetic" / "test").glob("*_0.*"))
    total0 = time.perf_counter()
    for f in files:
        im = Image.open(f).convert("RGB")
        im.thumbnail((1280, 1280))
        buffer = io.BytesIO()
        im.save(buffer, "JPEG", quality=92)
        for repeat in range(3):
            r = shield.process(buffer.getvalue())
            blocked += r.frame is None
            (still if repeat else changed).append(r.analysis_ms)
    total = time.perf_counter() - total0
    result = {"frames": 3 * len(files), "blocked": blocked, "new_scene_ms_median": statistics.median(changed),
              "new_scene_ms_max": max(changed), "still_frame_ms_median": statistics.median(still),
              "fps_mixed": round(3 * len(files) / total, 2), "fps_worst_case": round(1000 / statistics.median(changed), 2)}
    print("live", result, flush=True)
    return result


def environment(args) -> dict:
    return {
        "date": datetime.now(UTC).strftime("%Y-%m-%d"), "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "cpu": os.environ.get("PM_BENCH_CPU") or platform.processor(), "logical_cores": psutil.cpu_count(),
        "ram_gb": round(psutil.virtual_memory().total / 2**30), "gpu_used": False, "python": platform.python_version(),
        "seed": json.loads((ROOT / "datasets/annotations/test.json").read_text(encoding="utf-8"))["seed"], "split": args.split,
        "models": {"ocr": "PP-OCRv6 small (rapidocr " + version("rapidocr") + ")",
                   "ner": "distilbert-base-multilingual-cased-ner-hrl, int8", "faces": "YuNet 2023mar",
                   "codes": "zxing-cpp " + version("zxing-cpp"), "llm": llm.pick_model()},
        "onnxruntime": version("onnxruntime"), "opencv": version("opencv-python-headless")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), default="test")
    parser.add_argument("--modes", default="ABC")
    parser.add_argument("--details", action="store_true", help="print every miss and false alarm (dev split only)")
    parser.add_argument("--llm-examples", type=int, default=0)
    args = parser.parse_args()
    if args.details and args.split == "test":
        parser.error("--details is refused on the test split: it must not be used for tuning")
    disable_power_throttling()
    examples = json.loads((ROOT / f"datasets/annotations/{args.split}.json").read_text(encoding="utf-8"))["examples"]

    first = (ROOT / examples[0]["file"]).read_bytes()
    t0 = time.perf_counter()
    analyze_image(first, BUILTIN_POLICIES["default"], Mode.INTELLIGENT)
    cold = time.perf_counter() - t0
    t0 = time.perf_counter()
    analyze_image(first, BUILTIN_POLICIES["default"], Mode.INTELLIGENT)
    loading = round(1000 * (cold - (time.perf_counter() - t0)))

    modes = {k: run_mode(k, examples, args.details) for k in args.modes}
    if args.split == "dev":
        return
    subset = None
    if args.llm_examples:
        chosen = examples[:: max(1, len(examples) // args.llm_examples)][: args.llm_examples]
        subset = {"images": len(chosen), "note": "Modes C and D measured on the same subset, because mode D is slow.",
                  "modes": {k: run_mode(k, chosen, False) for k in "CD"}}
    out = {"environment": environment(args), "model_loading_ms": loading, "modes": modes, "llm_subset": subset,
           "video": video_benchmark(), "live": live_benchmark()}
    folder = ROOT / "benchmarks" / "results"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "benchmark_results.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (folder / "benchmark_results.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        columns = ["precision", "recall", "f1", "miss_rate", "critical_recall", "critical_fully_hidden", "mean_iou",
                   "effective_coverage", "fully_hidden", "false_positive_rate", "false_positives", "peak_rss_mb"]
        writer.writerow(["set", "mode", "label", "images", *columns, "latency_mean_ms", "latency_median_ms", "latency_p95_ms"])
        for name, group in (("full", modes), ("llm_subset", (subset or {}).get("modes", {}))):
            for k, m in group.items():
                writer.writerow([name, k, m["label"], m["images"], *(m[c] for c in columns), *m["latency_ms"].values()])
    from benchmarks.report import write_report

    write_report(out, ROOT / "benchmarks")
    print(f"results written to {folder}")


if __name__ == "__main__":
    main()
