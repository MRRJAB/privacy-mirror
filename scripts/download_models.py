"""Download the optional face, name and Arabic reading models, on explicit request only. Standard library only.

    python scripts/download_models.py          ask before downloading
    python scripts/download_models.py --yes    do not ask
    python scripts/download_models.py --check  report what is installed, never connect

The list, with the pinned SHA-256 of every file, is in backend/app/services/components.py. The settings page of the
application offers the same downloads. The other OCR models need no download: they ship inside the rapidocr Python package.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.services.components import COMPONENTS, ChecksumMismatch, install

MODELS = [COMPONENTS["faces"], COMPONENTS["names"], COMPONENTS["arabic"]]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--yes", action="store_true", help="download without asking")
    parser.add_argument("--check", action="store_true", help="only report what is installed")
    args = parser.parse_args()
    missing = [m for m in MODELS if not m.installed()]
    for m in MODELS:
        print(f"[{'missing' if m in missing else 'ok':>7}] {m.title} ({m.licence}, {m.size_mb} MB)")
    if args.check or not missing:
        return 1 if missing else 0
    if not args.yes:
        print("\nThese files will be downloaded from github.com, huggingface.co and modelscope.cn. Nothing about you or your files is sent.")
        if input("Download now? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Nothing downloaded. Names and faces will not be detected until the models are installed.")
            return 1
    for m in missing:
        print(f"downloading {m.title} ...")
        try:
            install(m)
        except ChecksumMismatch:
            raise SystemExit(f"Checksum mismatch for {m.title}: file rejected.") from None
    print(f"Models installed in {MODELS[0].root()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
