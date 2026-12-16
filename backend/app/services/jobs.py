"""Long-running video jobs: one at a time, cancellable, with an owned workspace that is always removed."""

from __future__ import annotations

import contextlib
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from app.core.cancel import CancelToken
from app.core.config import settings
from app.core.errors import Conflict, NotFound, PrivacyMirrorError
from app.core.logging import describe_exception
from app.core.tempfiles import new_workspace, purge_all, remove_workspace
from app.models.schemas import Job, JobState, Mode, Policy, VideoRedactRequest
from app.services.store import get_store
from app.services.video import processor

log = logging.getLogger("privacy_mirror.jobs")
MAX_JOBS = 8
_BUSY = {JobState.QUEUED, JobState.ANALYZING, JobState.REDACTING}


@dataclass
class _Entry:
    job: Job
    folder: Path
    policy: Policy | None = None
    token: CancelToken = field(default_factory=CancelToken)
    touched: float = field(default_factory=time.monotonic)

    @property
    def source(self) -> Path:
        return self.folder / "source.bin"

    @property
    def output(self) -> Path:
        return self.folder / "protected.mp4"


class JobManager:
    def __init__(self) -> None:
        self._jobs: dict[str, _Entry] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video")
        self._closing = threading.Event()
        self._janitor = threading.Thread(target=self._expire_regularly, name="video-janitor", daemon=True)
        self._janitor.start()

    def _expire_regularly(self) -> None:
        """A forgotten video must not stay on the disk until somebody opens another one."""
        while not self._closing.wait(min(60.0, max(1.0, settings.job_ttl_s / 4))):
            try:
                self.expire()
            except Exception as exc:  # keep the janitor alive: the next round tries again
                log.error("could not delete an expired video: %s", describe_exception(exc))

    def create(self) -> tuple[str, Path]:
        self.expire()
        with self._lock:
            if len(self._jobs) >= MAX_JOBS:
                raise Conflict("Too many videos are open. Close one before adding another.")
            job_id, folder = new_workspace()
            entry = _Entry(Job(id=job_id, state=JobState.QUEUED, progress=0, stage="Receiving file"), folder)
            self._jobs[job_id] = entry
            return job_id, entry.source

    def _entry(self, job_id: str) -> _Entry:
        with self._lock:
            entry = self._jobs.get(job_id)
            if entry is None:
                raise NotFound("This job does not exist or has expired.")
            entry.touched = time.monotonic()
            return entry

    def get(self, job_id: str) -> Job:
        return self._entry(job_id).job.model_copy()

    def output(self, job_id: str) -> Path:
        entry = self._entry(job_id)
        if entry.job.state is not JobState.DONE:
            raise Conflict("The protected video is not ready.")
        return entry.output

    def start_analysis(self, job_id: str, policy: Policy, mode: Mode) -> Job:
        entry = self._entry(job_id)
        entry.policy = policy

        def work() -> None:
            t0 = time.perf_counter()
            self._step(entry, JobState.ANALYZING, "Checking every frame")
            result = processor.analyze_video(entry.source, policy, mode, entry.token, self._progress(entry))
            entry.job.analysis = result
            self._step(entry, JobState.ANALYZED, "Analysis complete", 1)
            get_store().record_analysis("video", result.tracks, round(1000 * (time.perf_counter() - t0)))

        self._pool.submit(self._guard, entry, work)
        return entry.job.model_copy()

    def start_redaction(self, request: VideoRedactRequest) -> Job:
        entry = self._entry(request.job_id)
        analysis = entry.job.analysis
        policy = entry.policy
        if analysis is None or policy is None or entry.job.state in _BUSY:
            raise Conflict("The analysis of this video is not finished.")
        entry.token = CancelToken()
        entry.job.verification = None
        entry.job.error = None
        self._step(entry, JobState.REDACTING, "Waiting", 0)

        def work() -> None:
            entry.output.unlink(missing_ok=True)
            partial = entry.folder / "partial.mp4"
            progress = self._progress(entry)
            self._step(entry, JobState.REDACTING, "Rewriting frames", 0)
            processor.redact_video(entry.source, partial, analysis, request, entry.token, lambda p: progress(p * 0.6))
            entry.job.stage = "Verifying the exported file"
            report = processor.verify_video(partial, analysis, request, entry.token, lambda p: progress(0.6 + p * 0.4), policy)
            partial.replace(entry.output)  # an interrupted export never looks finished
            entry.job.verification = report
            self._step(entry, JobState.DONE, "Protected video ready", 1)
            get_store().record_protected("video")

        self._pool.submit(self._guard, entry, work)
        return entry.job.model_copy()

    def _guard(self, entry: _Entry, work) -> None:
        try:
            entry.token.check()
            work()
        except PrivacyMirrorError as exc:
            state = JobState.CANCELLED if entry.token.cancelled else JobState.FAILED
            entry.job.error = exc.message
            self._step(entry, state, "Cancelled" if state is JobState.CANCELLED else "Failed")
        except Exception as exc:  # reported through the job state
            log.error("video job failed: %s", describe_exception(exc))
            entry.job.error = "The video could not be processed."
            self._step(entry, JobState.FAILED, "Failed")
        finally:
            if entry.token.cancelled or entry.job.state in (JobState.CANCELLED, JobState.FAILED):
                with self._lock:
                    known = entry.job.id in self._jobs
                if not known or entry.job.analysis is None:
                    remove_workspace(entry.job.id)

    @staticmethod
    def _step(entry: _Entry, state: JobState, stage: str, progress: float | None = None) -> None:
        entry.job.state, entry.job.stage = state, stage
        if progress is not None:
            entry.job.progress = progress

    @staticmethod
    def _progress(entry: _Entry):
        def update(value: float) -> None:
            entry.job.progress = value
            entry.touched = time.monotonic()

        return update

    def discard(self, job_id: str) -> None:
        """Cancel if running, forget the job and delete its files."""
        with self._lock:
            entry = self._jobs.pop(job_id, None)
        if entry is None:
            raise NotFound("This job does not exist or has expired.")
        entry.token.cancel()
        if entry.job.state not in _BUSY or not self._running(entry):
            remove_workspace(job_id)  # otherwise the worker removes it as soon as it stops

    @staticmethod
    def _running(entry: _Entry) -> bool:
        return entry.job.state in (JobState.ANALYZING, JobState.REDACTING)

    def expire(self) -> None:
        now = time.monotonic()
        with self._lock:
            old = [k for k, e in self._jobs.items()
                   if e.job.state not in _BUSY and now - e.touched > settings.job_ttl_s]
        for job_id in old:
            with contextlib.suppress(NotFound):  # closed by the user in the meantime
                self.discard(job_id)

    def shutdown(self) -> None:
        self._closing.set()
        with self._lock:
            entries = list(self._jobs.values())
            self._jobs.clear()
        for entry in entries:
            entry.token.cancel()
        self._pool.shutdown(wait=True, cancel_futures=True)
        purge_all()
