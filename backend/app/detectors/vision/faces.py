"""Face *detection* with YuNet (MIT). No identity, embedding or attribute is ever computed."""

from __future__ import annotations

import threading

import cv2
import numpy as np

from app.core.config import settings
from app.core.errors import EngineUnavailable
from app.detectors.document import Box

MODEL_FILE = "face_detection_yunet_2023mar.onnx"
MAX_SIDE = 1600
_local = threading.local()


def available() -> bool:
    return (settings.models_dir / MODEL_FILE).exists()


def detect(image_rgb: np.ndarray) -> list[tuple[Box, float]]:
    if not available():
        raise EngineUnavailable("The face detection model is not installed. Add it in Settings.")
    detector = getattr(_local, "detector", None)
    if detector is None:
        detector = cv2.FaceDetectorYN.create(str(settings.models_dir / MODEL_FILE), "", (320, 320), 0.7)
        _local.detector = detector
    h, w = image_rgb.shape[:2]
    scale = min(1.0, MAX_SIDE / max(h, w))
    bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    if scale < 1:
        bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    detector.setInputSize((bgr.shape[1], bgr.shape[0]))
    _, faces = detector.detect(bgr)
    out = []
    for f in faces if faces is not None else []:
        x, y, fw, fh = (float(v) / scale for v in f[:4])
        # The network frames the face tightly; hair and chin are identifying too.
        out.append(((x - 0.12 * fw, y - 0.2 * fh, x + 1.12 * fw, y + 1.1 * fh), float(f[14])))
    return out
