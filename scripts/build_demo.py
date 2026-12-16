"""Build the data of the static public demo by running the real engines on synthetic scenes.

    python scripts/build_demo.py

Writes demo/media/* and demo/demo.json. The demo page only replays these recorded results and says so.
"""

from __future__ import annotations

import io
import json
import random
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from PIL import Image, ImageDraw  # noqa: E402

from app.core.cancel import CancelToken  # noqa: E402
from app.core.platform import disable_power_throttling  # noqa: E402
from app.engines.detection.image_engine import analyze_image  # noqa: E402
from app.engines.redaction.image import encode, redact_pixels  # noqa: E402
from app.engines.verification.image import verify_image  # noqa: E402
from app.models.schemas import (  # noqa: E402
    Mode,
    RedactionRegion,
    RedactionStyle,
    TextSpan,
    VerificationRequest,
    VideoRedactRequest,
)
from app.policies.builtin import BUILTIN_POLICIES  # noqa: E402
from app.services.image.loader import load_image  # noqa: E402
from app.services.text import analyze_text, protect_text  # noqa: E402
from app.services.video import processor  # noqa: E402
from datasets.generator.render import Screen, font  # noqa: E402
from datasets.generator.values import Values  # noqa: E402

OUT = ROOT / "demo"
SCENES = [
    ("developer", "The API key in the code", "A developer shares an editor window to ask for help.", "developer", "mono", "dark",
     """# payments/client.py
import stripe

stripe.api_key = "«stripe»"
DATABASE_URL = "«db_url»"

def charge(order_id: str, amount: int):
    # retry twice, see ticket 4812
    return stripe.Charge.create(amount=amount, currency="eur")

# TODO(«name»): rotate the key before Friday
# deploy notes go to «email»"""),
    ("bank", "The customer behind the bug", "A bank employee reports a display problem with a screenshot.", "banking", "table", "light",
     """# Customer overview
Customer   «name»
Phone   «phone»
Main account   «iban»
Date\tBeneficiary\tReference\tAmount
12/03/2026\t«name»\tRent March\t«amount»
10/03/2026\t«name»\tInvoice 2231\t«amount»
08/03/2026\tCity Water\tBill\t«amount»"""),
    ("payroll", "The salary table", "Human resources show a new spreadsheet layout.", "hr", "table", "light",
     """# Payroll March 2026
Employee\tDepartment\tSalary\tE-mail
«name»\tSupport\t«salary»\t«email»
«name»\tFinance\t«salary»\t«email»
«name»\tDesign\t«salary»\t«email»
«name»\tLegal\t«salary»\t«email»"""),
]


def record_image(scene) -> dict:
    key, title, story, policy_id, kind, theme, text = scene
    policy = BUILTIN_POLICIES[policy_id]
    picture = Screen(kind, theme, 18, 1200, Values(random.Random(f"demo-{key}"), "dev")).render(text).image
    buffer = io.BytesIO()
    picture.save(buffer, "PNG")
    analysis, _ = analyze_image(buffer.getvalue(), policy, Mode.INTELLIGENT)
    pixels = load_image(buffer.getvalue()).pixels
    regions = [RedactionRegion(bounding_box=d.bounding_box, category=d.category) for d in analysis.detections]
    safe = encode(redact_pixels(pixels, regions, RedactionStyle.OPAQUE, 3), "png")
    report = verify_image(safe, VerificationRequest(regions=regions, policy_id=policy_id), policy)
    (OUT / "media" / f"{key}-before.png").write_bytes(encode(pixels, "png"))
    (OUT / "media" / f"{key}-after.png").write_bytes(safe)
    return {
        "type": "image", "id": key, "title": title, "story": story, "policy": policy.name, "width": analysis.width,
        "height": analysis.height, "before": analysis.risk.score, "after": report.risk.score, "duration_ms": analysis.duration_ms,
        "detections": [{"category": d.category.value, "severity": d.severity.value, "explanation": d.explanation,
                        "box": [d.bounding_box.x, d.bounding_box.y, d.bounding_box.width, d.bounding_box.height]}
                       for d in analysis.detections],
        "checks": [{"status": c.status, "detail": c.detail} for c in report.checks],
    }


def record_video() -> dict:
    values, mono, frames = Values(random.Random("demo-recording"), "dev"), font(True, 22), []
    token_line, mail = f"$ export GITHUB_TOKEN={values.github()[1]}", values.email()[1]
    for i in range(75):
        im = Image.new("RGB", (1120, 420), "#0f172a")
        d = ImageDraw.Draw(im)
        d.text((36, 40), "# release checklist, recorded for the team", font=mono, fill="#94a3b8")
        d.text((36, 100), token_line[: max(2, i * 2)], font=mono, fill="#e2e8f0")
        if i > 45:
            d.text((36, 160), "$ git push origin main", font=mono, fill="#e2e8f0")
        if i > 55:
            d.text((36, 220), f"mail sent to {mail}", font=mono, fill="#e2e8f0")
        frames.append(im.tobytes())
    ffmpeg, cancel = shutil.which("ffmpeg"), CancelToken()
    if ffmpeg is None:
        raise SystemExit("FFmpeg is needed to record the video scene.")
    with tempfile.TemporaryDirectory() as tmp:
        source, target = Path(tmp) / "in.mp4", Path(tmp) / "out.mp4"
        subprocess.run([ffmpeg, "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1120x420", "-r", "15",  # noqa: S603
                        "-i", "pipe:0", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        str(source)], input=b"".join(frames), check=True)
        policy, request = BUILTIN_POLICIES["developer"], VideoRedactRequest(job_id="0" * 32)
        analysis = processor.analyze_video(source, policy, Mode.INTELLIGENT, cancel, lambda p: None)
        processor.redact_video(source, target, analysis, request, cancel, lambda p: None)
        report = processor.verify_video(target, analysis, request, cancel, lambda p: None, BUILTIN_POLICIES[analysis.policy_id])
        shutil.copyfile(source, OUT / "media" / "recording-before.mp4")
        shutil.copyfile(target, OUT / "media" / "recording-after.mp4")
    return {
        "type": "video", "id": "recording", "title": "The token typed on camera", "story": "A tutorial is recorded in a terminal.",
        "policy": policy.name, "before": analysis.risk.score, "frames": analysis.coverage.frames_decoded,
        "detections": [{"category": t.category.value, "severity": t.severity.value, "explanation": t.explanation,
                        "frames": [t.first_frame, t.last_frame]} for t in analysis.tracks],
        "checks": [{"status": "pass" if report.residual == 0 else "fail", "detail": report.detail}],
    }


def record_prompt() -> dict:
    values = Values(random.Random("demo-prompt"), "dev")
    name = values.name()[1]
    # A label-based key without a vendor prefix: this text is committed, and must not look like a live credential.
    text = (f"Write a polite answer to this customer.\n\nClient: {name}\nIBAN: {values.iban()[1]}\nPhone: {values.phone()[1]}\n"
            f"Password: demo-{values.digits(4)}-Orchid\n\n{name} says that two invoices were charged twice in March.\n"
            f"Reply to {values.email()[1]} before Friday.")
    policy = BUILTIN_POLICIES["default"]
    analysis = analyze_text(text, policy, Mode.INTELLIGENT)
    safe = protect_text(text, [TextSpan(start=d.start, end=d.end, category=d.category) for d in analysis.detections], policy,
                        Mode.INTELLIGENT)
    return {
        "type": "text", "id": "prompt", "title": "The prompt for an AI assistant", "story": "Support asks a chatbot to draft an answer.",
        "policy": policy.name, "before": analysis.risk.score, "after": safe.risk.score, "duration_ms": analysis.duration_ms,
        "text": text, "protected": safe.text,
        "detections": [{"category": d.category.value, "severity": d.severity.value, "explanation": d.explanation,
                        "range": [d.start, d.end]} for d in analysis.detections],
        "checks": [],
    }


def main() -> None:
    disable_power_throttling()
    (OUT / "media").mkdir(parents=True, exist_ok=True)
    results = json.loads((ROOT / "benchmarks" / "results" / "benchmark_results.json").read_text(encoding="utf-8"))
    keep = ("label", "images", "entities", "precision", "recall", "f1", "critical_recall", "critical_fully_hidden",
            "effective_coverage", "negative_images", "negative_images_with_alert", "latency_ms")
    demo = {
        "recorded": datetime.now(UTC).date().isoformat(),
        "scenes": [*(record_image(s) for s in SCENES), record_video(), record_prompt()],
        "benchmark": {"environment": {k: results["environment"][k] for k in ("date", "cpu", "os", "split")},
                      "modes": {k: {f: m[f] for f in keep} for k, m in results["modes"].items()}},
    }
    (OUT / "demo.json").write_text(json.dumps(demo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for s in demo["scenes"]:
        print(f"{s['id']:10} before={s['before']} after={s.get('after')} findings={[d['category'] for d in s['detections']]} "
              f"checks={[c['status'] for c in s['checks']]}")


if __name__ == "__main__":
    main()
