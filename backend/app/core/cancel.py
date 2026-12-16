from __future__ import annotations

import threading
import time

from app.core.errors import AnalysisTimeout, Cancelled


class CancelToken:
    """Cooperative cancellation plus a deadline, checked between pipeline stages and video frames."""

    def __init__(self, timeout_s: float | None = None):
        self._event = threading.Event()
        self._deadline = time.monotonic() + timeout_s if timeout_s else None

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self._event.is_set():
            raise Cancelled("The analysis was cancelled.")
        if self._deadline and time.monotonic() > self._deadline:
            raise AnalysisTimeout("The analysis exceeded its time limit and was stopped.")
