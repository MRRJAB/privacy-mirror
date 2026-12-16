"""Temporal association of detections.

Safety rule: a track covers more than what was seen, never less. It is extended a few frames on both sides (fades,
motion blur), short gaps caused by OCR flicker are filled, and between two positions both rectangles are masked.
"""

from __future__ import annotations

import itertools
from bisect import bisect_right
from dataclasses import dataclass, field

from app.engines.detection.fusion import iou
from app.models.schemas import BoundingBox, Category, Detection, VideoTrack

XYWH = tuple[int, int, int, int]
EXTEND_S = 0.15  # seconds masked before the first and after the last sighting
GAP_S = 0.6  # a detection lost for less than this is considered still present


def _xyxy(b: XYWH):
    return b[0], b[1], b[0] + b[2], b[1] + b[3]


def _hull(a: XYWH, b: XYWH) -> XYWH:
    x, y = min(a[0], b[0]), min(a[1], b[1])
    return x, y, max(a[0] + a[2], b[0] + b[2]) - x, max(a[1] + a[3], b[1] + b[3]) - y


def _near(a: XYWH, b: XYWH) -> bool:
    """Same region, possibly moving: overlap, or similar size within about two heights."""
    if iou(_xyxy(a), _xyxy(b)) > 0.2:
        return True
    similar = 0.6 < a[2] / b[2] < 1.67 and 0.6 < a[3] / b[3] < 1.67
    reach = 2 * max(a[3], b[3])
    dx = abs((a[0] + a[2] / 2) - (b[0] + b[2] / 2))
    dy = abs((a[1] + a[3] / 2) - (b[1] + b[3] / 2))
    return similar and dx <= max(reach, 0.25 * a[2]) and dy <= reach


@dataclass
class Track:
    category: Category
    best: Detection
    boxes: dict[int, XYWH] = field(default_factory=dict)  # frame -> box, for every frame where it was seen

    @property
    def last(self) -> int:
        return max(self.boxes)


class Tracker:
    def __init__(self, fps: float):
        self.gap = max(2, round(GAP_S * fps))
        self.extend = max(2, round(EXTEND_S * fps))
        self.tracks: list[Track] = []

    def update(self, frame: int, detections: list[Detection]) -> None:
        free = [t for t in self.tracks if frame - t.last <= self.gap]
        for d in detections:
            b = d.bounding_box
            box = (b.x, b.y, b.width, b.height)
            candidates = [t for t in free if t.category is d.category and _near(t.boxes[t.last], box)]
            if candidates:
                track = max(candidates, key=lambda t: iou(_xyxy(t.boxes[t.last]), _xyxy(box)))
                free.remove(track)
                if (d.severity.rank, d.confidence) > (track.best.severity.rank, track.best.confidence):
                    track.best = d
            else:
                track = Track(d.category, d)
                self.tracks.append(track)
            track.boxes[frame] = box

    def finish(self, total_frames: int) -> list[VideoTrack]:
        out = []
        for n, t in enumerate(sorted(self.tracks, key=lambda t: (min(t.boxes), -t.best.severity.rank)), 1):
            seen = sorted(t.boxes)
            keys = [(seen[0], *t.boxes[seen[0]])]
            for prev, f in itertools.pairwise(seen):
                box = t.boxes[f]
                if box == keys[-1][1:]:
                    continue
                if f - prev > 1:  # lost in between: mask everything from the old to the new position
                    keys.append((prev + 1, *_hull(t.boxes[prev], box)))
                keys.append((f, *box))
            out.append(VideoTrack(
                **t.best.model_dump(exclude={"bounding_box", "id"}), id=f"track_{n:03d}", boxes=keys,
                first_frame=max(0, seen[0] - self.extend), last_frame=min(total_frames - 1, seen[-1] + self.extend)))
        return out


def boxes_at(track: VideoTrack, frame: int, reach: int = 2) -> list[BoundingBox]:
    """Rectangles to mask at one frame: the current position, plus the ones `reach` frames away (motion blur)."""
    if not track.first_frame <= frame <= track.last_frame:
        return []
    current = max(0, bisect_right([k[0] for k in track.boxes], frame) - 1)
    chosen = [track.boxes[current]]
    for i in range(current + 1, len(track.boxes)):
        if track.boxes[i][0] - frame > reach:
            break
        chosen.append(track.boxes[i])
    for i in range(current, 0, -1):
        if frame - track.boxes[i][0] >= reach:
            break
        chosen.append(track.boxes[i - 1])
    return [BoundingBox(x=k[1], y=k[2], width=k[3], height=k[4]) for k in chosen]
