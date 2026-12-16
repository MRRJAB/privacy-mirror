"""Live Shield: turn one captured frame into one protected frame, or into nothing.

Fail-closed contract: the only picture that can come out of this module is the exact frame that was analysed, with
its own detections masked. Any failure, timeout or missing mandatory detector yields a refusal, never a picture.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from app.core.cancel import CancelToken
from app.core.errors import PrivacyMirrorError
from app.core.logging import describe_exception
from app.detectors.ocr.base import OcrEngine
from app.engines.detection import image_engine
from app.engines.detection.text_engine import Pipeline
from app.engines.redaction.image import encode, redact_pixels
from app.models.schemas import Action, Detection, Mode, Policy, RedactionRegion, RedactionStyle
from app.services.image.loader import load_image
from app.services.video.incremental import IncrementalReader

log = logging.getLogger("privacy_mirror.live")
FRAME_TIMEOUT_S = 6.0
PADDING = 6


@dataclass(frozen=True)
class ShieldResult:
    frame: bytes | None  # JPEG, or None when the frame must not be shown
    reason: str
    masked: int
    reused: bool
    analysis_ms: int


class LiveShield:
    def __init__(self, policy: Policy, engine: OcrEngine | None = None, timeout_s: float = FRAME_TIMEOUT_S):
        self._policy = policy
        self._reader = IncrementalReader(engine or image_engine.ocr_engine)
        self._detections: list[Detection] | None = None
        self._pipeline = Pipeline.for_mode(Mode.INTELLIGENT)
        self._timeout = timeout_s

    def process(self, data: bytes) -> ShieldResult:
        t0 = time.perf_counter()

        def refuse(reason: str) -> ShieldResult:
            self._detections = None
            return ShieldResult(None, reason, 0, False, round(1000 * (time.perf_counter() - t0)))

        try:
            pixels = load_image(data).pixels
            # Old masks are reused only when the new frame shows the same pixels.
            reused = self._detections is not None and self._reader.unchanged(pixels)
            if not reused:
                self._detections = None
                result = image_engine.analyze_pixels(pixels, self._policy, self._pipeline, CancelToken(self._timeout),
                                                     reader=self._reader.read)
                broken = [e.name for e in result.engines if e.status in ("failed", "unavailable")]
                if broken:
                    return refuse("detector_unavailable: " + ", ".join(broken))
                if time.perf_counter() - t0 > self._timeout:
                    return refuse("timeout")
                self._detections = result.detections
            detections = self._detections or []
            regions = [RedactionRegion(bounding_box=d.bounding_box, category=d.category) for d in detections
                       if d.recommended_action is not Action.NONE]
            frame = encode(redact_pixels(pixels, regions, RedactionStyle.OPAQUE, PADDING), "jpeg")
            return ShieldResult(frame, "ok", len(regions), reused, round(1000 * (time.perf_counter() - t0)))
        except PrivacyMirrorError as exc:
            return refuse(exc.code)
        except Exception as exc:  # fail closed: the viewer shows the opaque shield
            log.error("live frame refused: %s", describe_exception(exc))
            return refuse("internal_error")
