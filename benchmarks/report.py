"""Charts and BENCHMARK_REPORT.md, generated only from the measured results."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, MUTED, GRID = "#191919", "#666666", "#e5e7eb"
SERIES = ["#2563eb", "#0e9f8e", "#b45309", "#7c3aed"]  # validated for colour-vision deficiency on white


def _axes(width: float, height: float):
    fig, ax = plt.subplots(figsize=(width, height), dpi=160)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0, colors=MUTED)
    ax.set_axisbelow(True)
    return fig, ax


def _pct(v) -> str:
    return "n/a" if v is None else f"{100 * v:.1f} %"


def charts(data: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    modes = data["modes"]
    metrics = [("precision", "Precision"), ("recall", "Recall"), ("f1", "F1"), ("critical_recall", "Recall, credentials\nand cards"),
               ("effective_coverage", "Sensitive pixels\nhidden")]
    fig, ax = _axes(9, 4.2)
    width = 0.8 / len(modes)
    for i, (key, m) in enumerate(modes.items()):
        xs = [x + i * width for x in range(len(metrics))]
        ax.bar(xs, [m[k] for k, _ in metrics], width * 0.9, color=SERIES[i], label=f"{key}: {m['label']}")
        for x, (k, _) in zip(xs, metrics, strict=True):
            ax.text(x, m[k] + 0.015, f"{100 * m[k]:.0f}", ha="center", fontsize=8, color=INK)
    ax.set_xticks([x + width * (len(modes) - 1) / 2 for x in range(len(metrics))], [n for _, n in metrics], color=INK, fontsize=9)
    ax.set_ylim(0, 1.1)
    ax.set_yticks([])
    ax.set_title("Detection quality by mode, test split (%)", loc="left", fontsize=11, color=INK, pad=28)
    ax.legend(frameon=False, fontsize=8, ncols=len(modes), loc="lower left", bbox_to_anchor=(0, 1.0), labelcolor=INK)
    fig.tight_layout()
    fig.savefig(folder / "quality_by_mode.png")
    plt.close(fig)

    best = modes[list(modes)[-1]]
    for field, name, title in (("recall_by_category", "recall_by_category", "Recall by category"),
                               ("recall_by_difficulty", "recall_by_difficulty", "Recall by picture difficulty")):
        rows = sorted(best[field].items(), key=lambda kv: (kv[1]["recall"], kv[0]), reverse=True)[::-1]
        fig, ax = _axes(7.5, 0.6 + 0.28 * len(rows))
        ax.barh(range(len(rows)), [v["recall"] for _, v in rows], 0.62, color=SERIES[0])
        for y, (_, v) in enumerate(rows):
            ax.text(v["recall"] + 0.01, y, f"{100 * v['recall']:.0f} %   n={v['n']}", va="center", fontsize=8, color=INK)
        ax.set_yticks(range(len(rows)), [k.replace("_", " ").capitalize() for k, _ in rows], color=INK, fontsize=8)
        ax.set_xlim(0, 1.2)
        ax.set_xticks([])
        ax.set_title(f"{title}, {best['label']}, test split", loc="left", fontsize=10, color=INK)
        fig.tight_layout()
        fig.savefig(folder / f"{name}.png")
        plt.close(fig)


def _mode_table(modes: dict) -> str:
    rows = [("Images", lambda m: m["images"]), ("Annotated entities", lambda m: m["entities"]),
            ("Precision", lambda m: _pct(m["precision"])), ("Recall", lambda m: _pct(m["recall"])),
            ("F1", lambda m: _pct(m["f1"])), ("Missed entities", lambda m: f"{m['missed']} ({_pct(m['miss_rate'])})"),
            ("Recall on credentials and cards", lambda m: f"{_pct(m['critical_recall'])} (n={m['critical_entities']})"),
            ("Credentials and cards fully hidden", lambda m: _pct(m["critical_fully_hidden"])),
            ("Sensitive pixels hidden", lambda m: _pct(m["effective_coverage"])),
            ("Entities hidden at 98 % or more", lambda m: _pct(m["fully_hidden"])), ("Mean IoU of matches", lambda m: m["mean_iou"]),
            ("False positives", lambda m: m["false_positives"]),
            ("Harmless pictures with an alert", lambda m: f"{m['negative_images_with_alert']} / {m['negative_images']}"),
            ("Latency mean / median / p95", lambda m: " / ".join(f"{v} ms" for v in m["latency_ms"].values())),
            ("Peak memory (RSS)", lambda m: f"{m['peak_rss_mb']} MB")]
    head = "| | " + " | ".join(f"{k}: {m['label']}" for k, m in modes.items()) + " |\n|---|" + "---|" * len(modes) + "\n"
    return head + "\n".join(f"| {name} | " + " | ".join(str(f(m)) for m in modes.values()) + " |" for name, f in rows)


def _browser_sets(folder: Path) -> str:
    """Second measure, written by benchmarks/browser_set.py. Empty when it was never run."""
    rows = []
    for name, role in (("a_before", "a, version 0.1.0 before its audit"), ("b_before", "b, version 0.1.0 before its audit"), ("a", "a, after. Used for tuning"),
                       ("b", "b, after. Used for tuning"), ("c", "c. Used for tuning"),
                       ("d", "**d, new set, final detectors, never used for tuning**")):
        path = folder / "results" / f"browser_set_{name}.json"
        if path.is_file():
            m = json.loads(path.read_text(encoding="utf-8"))
            rows.append(f"| {role} | {m['pictures']} / {m['values']} | {_pct(m['precision'])} | {_pct(m['recall'])} | "
                        f"{_pct(m['critical_recall'])} (n={m['critical_entities']}) | {m['values_visible_after_export']} | "
                        f"{m['negative_images_with_alert']} / {m['negative_images']} |")
    if not rows:
        return ""
    return """
## Pages rendered by a browser

Made for the audit of version 0.1.0 with `benchmarks/browser_set.py`, measured again with the current version: web pages drawn by Edge (other fonts, layouts and wording than the
dataset), default mode. A value is *visible after export* when more than 2 % of its glyph pixels are not replaced in the exported file.

| Set | Pictures / values | Precision | Recall | Credentials and cards | Visible after export | Harmless pages with an alert |
|---|---|---|---|---|---|---|
""" + "\n".join(rows) + """

Only set d is a fair estimate: the misses of a, b and c were read and corrected. The sets are small and written
by the same author as the detectors. In set d, one value changes recall by 2.5 points.
"""


def _web_edition(folder: Path) -> str:
    """Privacy Mirror Web, written by benchmarks/web_edition.py --save. Empty when it was never run."""
    rows = []
    for name, role in (("test", "`test` split"), ("browser_d", "set d, pages rendered by a browser")):
        path = folder / "results" / f"web_{name}.json"
        if path.is_file():
            m = json.loads(path.read_text(encoding="utf-8"))
            rows.append(f"| {role} | {m['pictures']} / {m['entities']} | {_pct(m['precision'])} | {_pct(m['recall'])} | "
                        f"{_pct(m['critical_fully_hidden'])} (n={m['critical_entities']}) | {m['values_visible_after_export']} | "
                        f"{m['negative_images_with_alert']} / {m['negative_images']} | {m['latency_ms']['median'] / 1000:.1f} s |")
    if not rows:
        return ""
    return """
## Privacy Mirror Web

The browser edition has another text recognition (Tesseract.js, English, French, German and Arabic models), the same rules, and no name model, face detector or code
reader. Measured in Edge with `benchmarks/web_edition.py`, once on each set for each version. It was adjusted on `dev`, on the sets a, b and c, and on the sets `tune` and `eval` above.

| Set | Pictures / values | Precision | Recall | Credentials fully hidden | Visible after export | Harmless pictures with an alert | Median time |
|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + "\n"


def _fields(folder: Path) -> str:
    """Labelled data in four languages, written by benchmarks/field_set.py --save. Empty when it was never run."""
    rows, results = [], {}
    for name, role in (("eval_desktop_first", "`eval`, first run, desktop"), ("eval_web_first", "`eval`, first run, web"),
                       ("eval_desktop", "`eval`, after corrections, desktop"), ("eval_web", "`eval`, after corrections, web"),
                       ("final_desktop_first", "`final`, first run, desktop"), ("final_web_first", "`final`, first run, web"),
                       ("final_desktop", "**`final`, released rules, desktop**"), ("final_web", "**`final`, released rules, web**")):
        path = folder / "results" / f"fields_{name}.json"
        if path.is_file():
            m = results[name] = json.loads(path.read_text(encoding="utf-8"))
            rows.append(f"| {role} | {m['pictures']} / {m['entities']} | {_pct(m['precision'])} | {_pct(m['recall'])} | {_pct(m['f1'])} | "
                        f"{_pct(m['critical_recall'])} (n={m['critical_entities']}) | {m['values_visible_after_export']} | "
                        f"{m['negative_images_with_alert']} / {m['negative_images']} | {m['mean_iou']} | {m['latency_ms']['median']} / {m['latency_ms']['p95']} ms |")
    if not {"final_desktop", "final_web"} <= results.keys():
        return ""
    desktop, web = results["final_desktop"], results["final_web"]

    def cell(m: dict, key: str) -> str:
        v = m["recall_by_category"][key]
        return f"{round(v['recall'] * v['n'])} of {v['n']}, {m['false_positives_by_category'].get(key, 0)}"

    categories = "\n".join(f"| `{c}` | {cell(desktop, c)} | {cell(web, c)} |" for c in desktop["recall_by_category"])
    names = {"ar": "Arabic", "de": "German", "en": "English", "fr": "French"}
    languages = "\n".join(
        f"| {names[k]} | {v['n']} | " + " | ".join(f"{_pct(m['recall_by_language'][k]['recall'])} | {_pct(m['words_read'][k])}" for m in (desktop, web)) + " |"
        for k, v in desktop["recall_by_language"].items())
    return """
## Labelled data in four languages

Made for version 0.2.0 with `benchmarks/field_set.py`: notes, forms, cards, tables, terminals, code, chats and mails drawn by Edge in English,
French, German and Arabic. Each template is drawn four times with other values, theme, scale, size and compression.
Credentials and cards count as *critical*. A value is *visible after export* when more than 2 % of its glyph pixels are not replaced.

| Set | Pictures / values | Precision | Recall | F1 | Critical recall | Visible after export | Harmless pictures with an alert | Mean IoU | Median / p95 |
|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + f"""

The misses of `eval` were read after its first run and the rules were corrected, so its second result is optimistic. The templates, labels
and names of `final` were written afterwards; its misses were never read. After its first run, one rule was corrected because of another picture, a Notepad window
(a stray mark read before a colon), so everything was measured again. The very first web run on `final` stopped on a crash
of the browser tab and gave no result. The cause is unknown, and it did not happen again in 140 further pictures.

The target of 95 % recall for clearly labelled critical values was **not reached** on `final`: {_pct(desktop['critical_recall'])} on desktop, {_pct(web['critical_recall'])} on the web.

### By category, `final`: found, false alerts

| Category | Desktop | Web |
|---|---|---|
{categories}

### By language, `final`

*Words read* is the share of the words of the picture that the text recognition returned exactly, apart from separators.

| Language | Values | Recall, desktop | Words read, desktop | Recall, web | Words read, web |
|---|---|---|---|---|---|
{languages}
"""


def write_report(data: dict, folder: Path) -> None:
    charts(data, folder / "results" / "charts")
    env, subset, video, live = data["environment"], data["llm_subset"], data["video"], data["live"]
    last = data["modes"][list(data["modes"])[-1]]
    missed = [(c, v) for c, v in last["recall_by_category"].items() if v["recall"] < 1]
    parts = [f"""# Benchmark report

Generated by `scripts/run_benchmarks.py` on {env['date']}. Every number below was measured on the machine described here;
nothing is extrapolated. Raw data: [results/benchmark_results.json](results/benchmark_results.json).

## Setup

| | |
|---|---|
| Operating system | {env['os']} |
| Processor | {env['cpu']}, {env['logical_cores']} logical cores, OCR limited to 4 threads |
| Memory | {env['ram_gb']} GB |
| GPU | not used (except by Ollama in mode D, which decides on its own) |
| Python, ONNX Runtime, OpenCV | {env['python']}, {env['onnxruntime']}, {env['opencv']} |
| OCR | {env['models']['ocr']} |
| Names | {env['models']['ner']} |
| Faces and codes | {env['models']['faces']}, {env['models']['codes']} |
| LLM (mode D) | {env['models']['llm']} |
| Dataset | synthetic, seed {env['seed']}, `{env['split']}` split |
| First analysis, extra time to load the models | {data['model_loading_ms']} ms |

## Results on the test split

{_mode_table(data['modes'])}

![Quality by mode](results/charts/quality_by_mode.png)
![Recall by category](results/charts/recall_by_category.png)
![Recall by difficulty](results/charts/recall_by_difficulty.png)
"""]
    if missed:
        parts.append(f"\n### Categories the full local pipeline ({last['label']}) does not fully detect\n\n"
                     + "\n".join(f"- `{c}`: {_pct(v['recall'])} of {v['n']}" for c, v in missed) + "\n")
    if subset:
        parts.append(f"\n## Local LLM\n\n{subset['note']}\n\n{_mode_table(subset['modes'])}\n")
    if video:
        parts.append(f"""
## Video

One synthetic {video['resolution']} recording with typing, a still part, a scene change and scrolling.

| | |
|---|---|
| Frames decoded / read again / identical | {video['frames']} / {video['frames_read_again']} / {video['frames_identical']} |
| Frames showing the secret, not covered by a track | {video['frames_with_secret_not_tracked']} of {video['frames_with_secret']} |
| Exported frames where OCR can still read the secret | {video['exported_frames_with_readable_secret']} of {video['frames']} |
| Analysis speed | {video['analysis_fps']} frames per second |
| Export speed | {video['export_fps']} frames per second |

No frame is skipped. Speed depends on how much of the picture changes: a moving picture is read again at every frame.
""")
    parts.append(_fields(folder))
    parts.append(_browser_sets(folder))
    parts.append(_web_edition(folder))
    parts.append(f"""
## Live Shield

| | |
|---|---|
| Frames sent / refused | {live['frames']} / {live['blocked']} |
| New scene, median / maximum | {live['new_scene_ms_median']} ms / {live['new_scene_ms_max']} ms |
| Unchanged picture, median | {live['still_frame_ms_median']} ms |
| Rate on this mix (one new scene out of three frames) | {live['fps_mixed']} frames per second |
| Rate when every frame is a new scene | {live['fps_worst_case']} frames per second |

This is suitable for slides, documents and code, not for fluid motion. Times exclude the browser and the local socket.

## Definitions

- **Detected entity**: one prediction of the same category family covers at least 80 % of the annotated box with an
  IoU of at least 0.3. Families: credentials, names (person, client, project), accounts and cards, amounts,
  identifiers (identity, medical). Other categories must match exactly.
- **False positive**: less than 30 % of the predicted area lies on an annotated entity of any category.
- **Precision** = detected entities / (detected entities + false positives). **Recall** = detected / annotated.
- **Sensitive pixels hidden**: share of annotated pixels covered by all masks with the default 3 px padding, whatever
  the category. This is what a reader of the exported file could still see.
- **False positive rate** is reported per harmless picture, the only place where a negative unit is well defined.
- **IoU** is moderate by design: masks are larger than the glyphs. In mode D the model often quotes more text than the
  rule did. The mask grows, the value stays hidden, but the IoU can fall under 0.3 and the entity then counts as missed.
  Compare "fully hidden" between C and D to see what a reader could really see.

## Protocol and limits

- Detectors were tuned on the `dev` split, on the browser sets a, b and c, and on the labelled sets `tune` and `eval`. The `test` split has its own templates, wording, layouts, languages and
  value pools, and `--details` is refused on it.
- Both splits come from the same author and the same drawing engine (one font family, clean layouts). Results on real
  screenshots will be lower. No claim is made about real-world recall.
- {last['images']} pictures is a small sample: one entity changes recall by about {100 / last['entities']:.1f} points.
- The face is a drawing, so face recall says nothing about real photographs.
- Confidence values are weights of rules or raw model scores, not calibrated probabilities.
- Latency was measured on a laptop in normal use, not on an isolated machine.
""")
    (folder / "BENCHMARK_REPORT.md").write_text("".join(parts), encoding="utf-8", newline="\n")
