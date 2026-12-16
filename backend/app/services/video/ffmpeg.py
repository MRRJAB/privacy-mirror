"""FFmpeg access. Arguments are always lists, never a shell string, and paths are ours: no user text reaches them."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path

import numpy as np

from app.core.config import settings
from app.core.errors import EngineUnavailable, InvalidFile, TooLarge, UnsupportedFile
from app.models.schemas import VideoInfo
from app.services.components import tools_dir

_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
# Local files only: a crafted playlist or reference inside the container cannot open a network connection.
_SAFE_INPUT = ["-protocol_whitelist", "file,pipe"]
_CONTAINERS = {"mov", "mp4", "matroska", "webm"}


def _find(name: str) -> str | None:
    """The copy added from the settings page first, then the one of the system."""
    return shutil.which(name, path=str(tools_dir())) or shutil.which(name)


def available() -> bool:
    return bool(_find("ffmpeg") and _find("ffprobe"))


def _tool(name: str) -> str:
    path = _find(name)
    if not path:
        raise EngineUnavailable("FFmpeg is not installed. Add it in Settings, or install ffmpeg and ffprobe.")
    return path


def _probe(path: Path) -> dict:
    result = subprocess.run(  # noqa: S603
        [_tool("ffprobe"), "-v", "error", *_SAFE_INPUT, "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, timeout=30, creationflags=_FLAGS, check=False)
    if result.returncode:
        raise UnsupportedFile("Unsupported or damaged video. Privacy Mirror reads MP4, MOV and WebM files.")
    return json.loads(result.stdout)


def has_video_signature(head: bytes) -> bool:
    return head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip") or head[:4] == b"\x1a\x45\xdf\xa3"


def probe(path: Path) -> VideoInfo:
    data = _probe(path)
    if not _CONTAINERS & set(data["format"].get("format_name", "").split(",")):
        raise UnsupportedFile("Unsupported container. Privacy Mirror reads MP4, MOV and WebM files.")
    streams = data.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise InvalidFile("The file contains no video track.")
    width, height = int(video["width"]), int(video["height"])
    rotation = next((int(s.get("rotation", 0)) for s in video.get("side_data_list", []) if "rotation" in s), 0)
    if rotation % 180:
        width, height = height, width
    if width * height > settings.max_video_pixels:
        raise TooLarge(f"The video resolution exceeds {settings.max_video_pixels // 10**6} megapixels.")
    rate = video.get("avg_frame_rate", "0/0")
    fps = float(Fraction(rate)) if rate.split("/")[-1] != "0" else 0.0
    if not 0 < fps <= 240:
        fps = 30.0
    duration = float(video.get("duration") or data["format"].get("duration") or 0)
    if duration > settings.max_video_seconds:
        raise TooLarge(f"The video is longer than the limit of {settings.max_video_seconds} seconds.")
    # H.264 4:2:0 needs even dimensions.
    return VideoInfo(width=width - width % 2, height=height - height % 2, fps=round(fps, 3),
                     frames=round(duration * fps), duration_s=round(duration, 3),
                     has_audio=any(s["codec_type"] == "audio" for s in streams))


def read_frames(path: Path, info: VideoInfo) -> Iterator[np.ndarray]:
    """Decode every frame at constant rate. Analysis and redaction use this same stream, so indexes always match."""
    max_frames = int(settings.max_video_seconds * info.fps) + 2
    command = [_tool("ffmpeg"), "-v", "error", "-nostdin", *_SAFE_INPUT, "-i", str(path), "-map", "0:V:0",
               "-vf", f"fps={info.fps},scale={info.width}:{info.height}:flags=area", "-frames:v", str(max_frames),
               "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    size = info.width * info.height * 3
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, creationflags=_FLAGS)  # noqa: S603
        assert process.stdout is not None
        count = 0
        try:
            while len(data := process.stdout.read(size)) == size:
                count += 1
                yield np.frombuffer(data, np.uint8).reshape(info.height, info.width, 3)
            if process.wait(timeout=30) or not count:
                raise InvalidFile("The video is damaged: no usable frame could be decoded." if not count
                                  else "The video is damaged and could not be decoded completely.")
        finally:
            process.stdout.close()
            if process.poll() is None:
                process.kill()
                process.wait()


class FrameWriter:
    """Encode protected frames to a new H.264 MP4 with no metadata, chapter, subtitle or data track."""

    def __init__(self, target: Path, info: VideoInfo, audio_from: Path | None):
        audio_in = [*_SAFE_INPUT, "-i", str(audio_from)] if audio_from else []
        audio_out = ["-map", "1:a:0", "-c:a", "aac", "-shortest"] if audio_from else ["-an"]
        self._errors = tempfile.TemporaryFile()  # noqa: SIM115 - closed in close()
        self._process = subprocess.Popen(  # noqa: S603
            [_tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{info.width}x{info.height}", "-r", str(info.fps), "-i", "pipe:0", *audio_in,
             "-map", "0:v:0", *audio_out, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p", "-map_metadata", "-1", "-map_chapters", "-1", "-sn", "-dn",
             "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact", "-movflags", "+faststart",
             "-f", "mp4", str(target)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self._errors, creationflags=_FLAGS)

    def write(self, frame: np.ndarray) -> None:
        assert self._process.stdin is not None
        try:
            self._process.stdin.write(frame.tobytes())
        except OSError as exc:
            raise EngineUnavailable("FFmpeg stopped while encoding the protected video.") from exc

    def close(self, abort: bool = False) -> None:
        assert self._process.stdin is not None
        try:
            if abort:
                self._process.kill()
                self._process.wait()
                return
            self._process.stdin.close()
            if self._process.wait(timeout=120):
                raise EngineUnavailable("FFmpeg could not finalise the protected video.")
        finally:
            self._errors.close()


# Written by our own encoder ("encoder" only says libx264).
_HARMLESS_TAGS = {"encoder", "major_brand", "minor_version", "compatible_brands", "language", "handler_name", "vendor_id"}


def leftover(path: Path) -> tuple[bool, list[str]]:
    """(audio present, unexpected metadata tags or tracks) of an exported file."""
    data = _probe(path)
    streams = data.get("streams", [])
    tags = set(data["format"].get("tags", {}))
    for s in streams:
        tags |= set(s.get("tags", {}))
        if s["codec_type"] not in ("video", "audio"):
            tags.add(f"{s['codec_type']} track")
    return any(s["codec_type"] == "audio" for s in streams), sorted(tags - _HARMLESS_TAGS)
