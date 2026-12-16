"""Video analysis and redaction. Every decoded frame is checked and every exported frame is rewritten."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from app.core.cancel import CancelToken
from app.core.errors import EngineUnavailable, InvalidFile
from app.engines.detection.image_engine import analyze_pixels, ocr_engine
from app.engines.detection.text_engine import Pipeline
from app.engines.redaction.image import FILL, padded, redact_pixels
from app.engines.risk.score import score
from app.engines.verification.image import covered
from app.models.schemas import (
    Action,
    Category,
    EngineStatus,
    Mode,
    Policy,
    RedactionRegion,
    RedactionStyle,
    RiskItem,
    VideoAnalysis,
    VideoCoverage,
    VideoRedactRequest,
    VideoVerification,
)
from app.services.video import ffmpeg
from app.services.video.incremental import IncrementalReader
from app.services.video.tracking import Tracker, boxes_at

Progress = Callable[[float], None]
REREAD = 10  # exported frames read again by every detector


def analyze_video(path: Path, policy: Policy, mode: Mode, token: CancelToken, progress: Progress) -> VideoAnalysis:
    info = ffmpeg.probe(path)
    # One LLM call per frame is not realistic: the advanced mode falls back to the intelligent one for videos.
    effective = Mode.INTELLIGENT if mode is Mode.ADVANCED else mode
    pipeline = Pipeline.for_mode(effective)
    reader, tracker = IncrementalReader(ocr_engine), Tracker(info.fps)
    worst: dict[str, EngineStatus] = {}
    detections = []
    total = analyzed = 0
    for index, frame in enumerate(ffmpeg.read_frames(path, info)):
        token.check()
        total = index + 1
        if not reader.unchanged(frame):
            result = analyze_pixels(frame, policy, pipeline, token, reader=reader.read)
            detections = result.detections
            analyzed += 1
            for e in result.engines:
                known = worst.get(e.name)
                if known is None:
                    worst[e.name] = e
                else:
                    known.duration_ms += e.duration_ms
                    if known.status == "ok" and e.status != "ok":
                        known.status, known.detail = e.status, e.detail
        tracker.update(index, detections)
        progress(min(0.99, total / max(info.frames, total)))
    info.frames = total
    info.duration_s = round(total / info.fps, 3)
    tracks = tracker.finish(total)
    engines = list(worst.values())
    note = "Every decoded frame was checked. Identical frames reused the result of the frame they repeat."
    if mode is Mode.ADVANCED:
        note += " The local language model is not used for videos."
    return VideoAnalysis(
        video=info, tracks=tracks, engines=engines, policy_id=policy.id, mode=effective,
        coverage=VideoCoverage(frames_decoded=total, frames_analyzed=analyzed, frames_reused=total - analyzed, note=note),
        risk=score([RiskItem(severity=t.severity, confidence=t.confidence) for t in tracks], engines))


def regions_for(analysis: VideoAnalysis, request: VideoRedactRequest, frame: int) -> list[RedactionRegion]:
    excluded = set(request.excluded_tracks)
    out = [RedactionRegion(bounding_box=b, category=t.category)
           for t in analysis.tracks if t.id not in excluded for b in boxes_at(t, frame)]
    out += [RedactionRegion(bounding_box=m.bounding_box) for m in request.manual_regions
            if m.first_frame <= frame <= m.last_frame]
    return out


def redact_video(source: Path, target: Path, analysis: VideoAnalysis, request: VideoRedactRequest,
                 token: CancelToken, progress: Progress) -> None:
    info = analysis.video
    writer = ffmpeg.FrameWriter(target, info, source if request.keep_audio and info.has_audio else None)
    done = False
    try:
        count = 0
        for index, frame in enumerate(ffmpeg.read_frames(source, info)):
            token.check()
            regions = regions_for(analysis, request, index)
            writer.write(redact_pixels(frame, regions, request.style, request.padding))
            count = index + 1
            progress(min(0.99, count / info.frames))
        if count != info.frames:
            raise InvalidFile("The video did not decode to the same frames twice; the export was cancelled.")
        done = True
    finally:
        writer.close(abort=not done)


def verify_video(target: Path, analysis: VideoAnalysis, request: VideoRedactRequest, token: CancelToken,
                 progress: Progress, policy: Policy) -> VideoVerification:
    """Decode the exported file, check the masked area of every frame, and read a sample of frames again."""
    info = analysis.video
    sample = {round(i * (info.frames - 1) / max(1, REREAD - 1)) for i in range(REREAD)}
    readable: set[Category] = set()
    reread = 0
    audio, tags = ffmpeg.leftover(target)
    opaque = request.style in (RedactionStyle.OPAQUE, RedactionStyle.LABEL)
    checked = residual = 0
    for index, frame in enumerate(ffmpeg.read_frames(target, info)):
        token.check()
        if index >= info.frames:
            break
        checked += 1
        regions = regions_for(analysis, request, index)
        if opaque and not all(_flat(frame, r, request) for r in regions):
            residual += 1
        if index in sample:
            reread += 1
            again = analyze_pixels(frame, policy, Pipeline.for_mode(analysis.mode), token)
            if any(e.status in ("failed", "unavailable") and e.name in ("ocr", "rules") for e in again.engines):
                raise EngineUnavailable("The exported video could not be read again, so it was not verified.")
            labels = (Category.CONFIDENTIAL_MARKING, Category.PERSON_NAME)  # what our own text labels may look like
            readable |= {d.category for d in again.detections if d.recommended_action is Action.REDACT
                         and not (request.style is RedactionStyle.LABEL and d.category in labels and covered(d, regions))}
        progress(min(0.99, checked / info.frames))
    if checked < info.frames:
        residual += info.frames - checked
    detail = ("Every masked area of every exported frame is free of original pixels."
              if opaque and not residual else
              f"{residual} frame(s) still show picture content in a masked area." if opaque else
              "Blur and pixelation are visual effects that can sometimes be reversed.")
    return VideoVerification(frames_checked=checked, residual=residual, audio_present=audio, metadata_tags=tags,
                             detail=detail, frames_reread=reread, still_readable=sorted(readable))


def _flat(frame: np.ndarray, region: RedactionRegion, request: VideoRedactRequest) -> bool:
    box = padded(region.bounding_box, request.padding, frame.shape[1], frame.shape[0])
    if box is None:
        return True
    x0, y0, x1, y1 = box
    inner = frame[y0 + 3 : y1 - 3, x0 + 3 : x1 - 3]
    if not inner.size:
        return True
    # 4:2:0 subsampling and H.264 move flat areas by a few levels: compare a lightly smoothed luminance.
    luma = cv2.blur(cv2.cvtColor(inner, cv2.COLOR_RGB2GRAY), (3, 3)).astype(int)
    reference = int(0.299 * FILL[0] + 0.587 * FILL[1] + 0.114 * FILL[2])
    off = float((np.abs(luma - reference) > 24).mean())
    return off < (0.6 if request.style is RedactionStyle.LABEL else 0.01)
