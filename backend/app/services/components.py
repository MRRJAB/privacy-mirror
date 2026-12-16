"""Optional parts: what they are, where they come from, and their download. Nothing is fetched without an explicit request.

Standard library only: scripts/download_models.py uses this file too. Every file is pinned by SHA-256 and rejected when
the digest differs. Nothing about the user or the analysed files is sent: these are plain downloads.
"""

from __future__ import annotations

import hashlib
import logging
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings

log = logging.getLogger("privacy_mirror.components")

_NER = (
    "https://huggingface.co/Xenova/distilbert-base-multilingual-cased-ner-hrl/resolve/"
    "c2a4dbf593c57f47004c5bc2d3770d311aee9c43"
)
_FFMPEG = "https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip"


class ChecksumMismatch(Exception):
    pass


@dataclass(frozen=True)
class File:
    url: str
    sha256: str
    targets: dict[str, str]  # name inside the archive, or "" for the file itself -> path under the root folder


@dataclass(frozen=True)
class Component:
    title: str
    purpose: str
    licence: str
    source: str
    size_mb: float
    files: tuple[File, ...]
    root: Callable[[], Path] = lambda: settings.models_dir

    def installed(self) -> bool:
        return all((self.root() / t).exists() for f in self.files for t in f.targets.values())


def tools_dir() -> Path:
    return settings.data_dir / "ffmpeg"


COMPONENTS: dict[str, Component] = {
    "names": Component(
        "Name recognition", "Finds names of people that have no label. Needed for the default analysis.", "AFL-3.0",
        "huggingface.co", 136,
        (File(f"{_NER}/onnx/model_quantized.onnx", "24a0b98f4dd4cd92842f5a541272f86f760225a64a29928eddef14bdb2edb986",
              {"": "ner-multilingual/model.onnx"}),
         File(f"{_NER}/vocab.txt", "fe0fda7c425b48c516fc8f160d594c8022a0808447475c1a7c6d6479763f310c",
              {"": "ner-multilingual/vocab.txt"}))),
    "arabic": Component(
        "Arabic text", "Reads Arabic in screenshots, videos and shared windows.", "Apache-2.0", "modelscope.cn (RapidAI)", 8,
        (File("https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/rec/arabic_PP-OCRv5_rec_mobile.onnx",
              "c1192e632d0baa9146ae5b756a0e635e3dc63c1733737ebfd1629e87144e9295",
              {"": "ocr-arabic/arabic_PP-OCRv5_rec_mobile.onnx"}),)),
    "faces": Component(
        "Face detection", "Finds faces in pictures, videos and shared windows.", "MIT", "github.com", 0.2,
        (File("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
              "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
              {"": "face_detection_yunet_2023mar.onnx"}),)),
}
if sys.platform == "win32":  # other systems have a package manager for it
    COMPONENTS["video"] = Component(
        "Video tools", "FFmpeg, needed to open and write videos.", "GPL-3.0", "github.com (gyan.dev build)", 119,
        (File(_FFMPEG, "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd",
              {"bin/ffmpeg.exe": "ffmpeg.exe", "bin/ffprobe.exe": "ffprobe.exe", "LICENSE": "LICENSE.txt"}),),
        tools_dir)


def _fetch(file: File, root: Path, progress: Callable[[int], None]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    # In the target folder, so that the final rename stays on one disk. Deleted whatever happens.
    with tempfile.TemporaryDirectory(dir=root, prefix=".download-") as folder:
        part = Path(folder) / "file"
        digest = hashlib.sha256()
        with urllib.request.urlopen(file.url, timeout=60) as response, part.open("wb") as out:  # noqa: S310 - fixed https URLs above
            while chunk := response.read(1 << 20):
                digest.update(chunk)
                out.write(chunk)
                progress(len(chunk))
        if digest.hexdigest() != file.sha256:
            raise ChecksumMismatch
        ready = {"": part}
        if "" not in file.targets:
            with zipfile.ZipFile(part) as archive:
                names = {n.split("/", 1)[-1]: n for n in archive.namelist()}  # without the top folder
                for i, member in enumerate(file.targets):
                    ready[member] = Path(folder) / str(i)  # our own name: nothing in the archive chooses a path
                    with archive.open(names[member]) as src, ready[member].open("wb") as out:
                        while chunk := src.read(1 << 20):
                            out.write(chunk)
        for member, target in file.targets.items():
            (root / target).parent.mkdir(parents=True, exist_ok=True)
            ready[member].replace(root / target)  # an interrupted download never looks installed


def install(component: Component, progress: Callable[[int], None] = lambda _bytes: None) -> None:
    for file in component.files:
        if not all((component.root() / t).exists() for t in file.targets.values()):
            _fetch(file, component.root(), progress)


class Installer:
    """Downloads in the background, one thread per component."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._received: dict[str, int] = {}
        self._errors: dict[str, str] = {}

    def start(self, key: str) -> None:
        with self._lock:
            if key in self._received or COMPONENTS[key].installed():
                return
            self._received[key] = 0
            self._errors.pop(key, None)
        threading.Thread(target=self._run, args=(key,), name=f"download-{key}", daemon=True).start()

    def _run(self, key: str) -> None:
        def progress(count: int) -> None:
            self._received[key] += count

        error = None
        try:
            install(COMPONENTS[key], progress)
        except ChecksumMismatch:
            error = "The downloaded file is not the expected one. It was deleted."
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            error = "The download failed. Check the connection, then try again."
        except Exception as exc:  # shown in the settings page
            error = f"The installation failed ({type(exc).__name__})."
        with self._lock:
            self._received.pop(key)
            if error:
                self._errors[key] = error
                log.warning("component %s: %s", key, error)

    def status(self, key: str) -> tuple[str, float, str | None]:
        """State, progress from 0 to 1, and error message."""
        with self._lock:
            if key in self._received:
                return "downloading", min(1.0, self._received[key] / (COMPONENTS[key].size_mb * 1e6)), None
            if key in self._errors:
                return "failed", 0.0, self._errors[key]
            return "idle", 0.0, None


installer = Installer()
