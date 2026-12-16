"""Build the Windows package: release/PrivacyMirror-<version>-Windows-x64.zip and its checksum. Needs Windows x64 and the
development environment (scripts/setup.ps1).

    backend\\.venv\\Scripts\\python scripts\\build_windows.py

The package is a folder: the official embeddable Python, signed by the Python Software Foundation, the pinned packages,
and the application. There is no executable of ours, so there is nothing that Windows would have to trust without a
signature. Nothing is installed, and no administrator right is used.
"""

from __future__ import annotations

import compileall
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from py_compile import PycInvalidationMode

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "release"
CACHE = OUT / "cache"
NAME = "PrivacyMirror"
PYTHON = {
    "url": "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip",
    "sha256": "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3",
}
# Same interpreter, other publisher of the file: the Visual C++ runtime that ONNX Runtime expects, signed by Microsoft.
VC_RUNTIME = ("msvcp140.dll", "msvcp140_1.dll")
LAUNCHER = """@echo off
rem Starts Privacy Mirror without a terminal and opens it in the browser. Nothing is installed.
cd /d "%~dp0"
if not exist "runtime\\pythonw.exe" (
  echo Extract the whole ZIP file first, then start Privacy Mirror from the extracted folder.
  pause
  exit /b 1
)
start "" "runtime\\pythonw.exe" -m app.desktop
"""


def run(*command: str | Path, **options) -> None:
    subprocess.run([str(c) for c in command], check=True, **options)  # noqa: S603


def python_runtime(target: Path) -> None:
    archive = CACHE / PYTHON["url"].rsplit("/", 1)[1]
    if not archive.exists():
        with urllib.request.urlopen(PYTHON["url"], timeout=120) as r:  # noqa: S310 - fixed https URL above
            archive.write_bytes(r.read())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != PYTHON["sha256"]:
        archive.unlink()
        raise SystemExit(f"Unexpected digest for the embeddable Python: {digest}")
    with zipfile.ZipFile(archive) as z:
        z.extractall(target)
    # This file switches the interpreter to isolated mode: no registry, no environment variable, no user package.
    (target / "python312._pth").write_text("python312.zip\n.\n..\\packages\n..\\app\\backend\n", encoding="ascii")


def packages(target: Path) -> None:
    run(sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--quiet", "--no-compile", "--require-hashes",
        "--only-binary", ":all:", "--target", target, "-r", ROOT / "backend/requirements-windows.lock")
    shutil.rmtree(target / "bin", ignore_errors=True)  # command line tools, with absolute paths of this computer
    for unused in target.glob("cv2/opencv_videoio_ffmpeg*.dll"):
        unused.unlink()  # 40 MB, LGPL: videos go through the separate FFmpeg program


def vc_runtime(folder: Path, runtime: Path) -> None:
    wheels = CACHE / "msvc"
    run(sys.executable, "-m", "pip", "download", "--disable-pip-version-check", "--quiet", "--no-deps", "--require-hashes",
        "--only-binary", ":all:", "--dest", wheels, "-r", ROOT / "backend/requirements-msvc.lock")
    with zipfile.ZipFile(next(wheels.glob("msvc_runtime-*.whl"))) as z:
        for dll in VC_RUNTIME:
            member = next(n for n in z.namelist() if n.lower().endswith("/" + dll))
            (runtime / dll).write_bytes(z.read(member))


def application(target: Path) -> None:
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(ROOT / "backend/app", target / "backend/app", ignore=ignore)
    (target / "backend/models").mkdir()
    shutil.copy2(ROOT / "backend/models/face_detection_yunet_2023mar.onnx", target / "backend/models")  # MIT, 0.2 MB
    (target / "backend/models/ocr-arabic").mkdir()
    shutil.copy2(ROOT / "backend/models/ocr-arabic/arabic_PP-OCRv5_rec_mobile.onnx", target / "backend/models/ocr-arabic")  # Apache-2.0, 8 MB
    shutil.copytree(ROOT / "frontend/dist", target / "frontend/dist")
    (target / "benchmarks/results").mkdir(parents=True)
    shutil.copy2(ROOT / "benchmarks/results/benchmark_results.json", target / "benchmarks/results")


def licences(folder: Path) -> None:
    target = folder / "licences"
    target.mkdir()
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / name, folder / name)
    shutil.copy2(ROOT / "demo/fonts/LICENSE-Geist-OFL.txt", target)
    shutil.copy2(folder / "runtime/LICENSE.txt", target / "LICENSE-Python.txt")
    run("node", "-e", NODE_LICENCES, ROOT / "frontend", target / "LICENSES-interface.txt")


# The licence text of every package that the interface is built from.
NODE_LICENCES = """
const { readFileSync, readdirSync, writeFileSync } = require("fs"), { join } = require("path");
const [root, out] = process.argv.slice(1);
const lock = JSON.parse(readFileSync(join(root, "package-lock.json"), "utf8")).packages;
const parts = Object.entries(lock).filter(([p, v]) => p && !v.dev && !v.optional && !v.devOptional).map(([p, v]) => {
  const folder = join(root, p), file = readdirSync(folder).find((f) => /^licen[cs]e/i.test(f));
  return `${p.replace(/.*node_modules\\//, "")} ${v.version} (${v.license})\\n\\n${file ? readFileSync(join(folder, file), "utf8") : "Licence text not included by the package."}`;
});
writeFileSync(out, parts.join("\\n\\n" + "=".repeat(80) + "\\n\\n"));
"""


def check_content(folder: Path) -> None:
    """Last barrier before publication: no path of this computer, no user data, no large model."""
    home = str(Path.home())
    needles = [s.encode(e) for s in (home, home.replace("\\", "/"), str(ROOT)) for e in ("utf-8", "utf-16-le")]
    for path in folder.rglob("*"):
        if path.is_dir():
            continue
        relative = path.relative_to(folder).as_posix()
        if relative.startswith(("app/data", "app/backend/data")) or path.name in (".env", "stats.json", "policies.json"):
            raise SystemExit(f"Unexpected file in the package: {relative}")
        content = path.read_bytes()
        if any(n in content for n in needles):
            raise SystemExit(f"A path of this computer is written in {relative}")


def main() -> None:
    if sys.platform != "win32":
        raise SystemExit("The Windows package is built on Windows.")
    version = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))["version"]
    folder = OUT / "build" / NAME
    shutil.rmtree(folder.parent, ignore_errors=True)
    folder.mkdir(parents=True)
    CACHE.mkdir(exist_ok=True)
    print("interface")
    run("npm.cmd", "run", "build", "--silent", cwd=ROOT / "frontend")
    print("python")
    python_runtime(folder / "runtime")
    print("packages")
    packages(folder / "packages")
    print("visual c++ runtime")
    vc_runtime(folder, folder / "runtime")
    print("application"), application(folder / "app")
    licences(folder)
    (folder / "Start Privacy Mirror.cmd").write_text(LAUNCHER, encoding="ascii", newline="\r\n")
    readme = (ROOT / "docs/WINDOWS_README.txt").read_text(encoding="utf-8").replace("{version}", version)
    (folder / "README.txt").write_text(readme, encoding="utf-8", newline="\r\n")
    # Compiled once here, with paths relative to the package: a faster first start, and nothing about this computer.
    for part in ("packages", "app/backend"):
        compileall.compile_dir(folder / part, quiet=2, workers=os.cpu_count() or 1, stripdir=folder,
                               invalidation_mode=PycInvalidationMode.UNCHECKED_HASH)
    check_content(folder)
    archive = OUT / f"{NAME}-{version}-Windows-x64.zip"
    print("archive")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(folder.parent).as_posix())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (OUT / "SHA256SUMS.txt").write_text(f"{digest}  {archive.name}\n", encoding="ascii", newline="\n")
    unpacked = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    print(f"{archive}\n{archive.stat().st_size / 1e6:.0f} MB, {unpacked / 1e6:.0f} MB once extracted\nSHA-256 {digest}")


if __name__ == "__main__":
    main()
