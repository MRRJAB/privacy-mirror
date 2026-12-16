"""Managed temporary storage, used by the video pipeline only (images and text stay in memory)."""

from __future__ import annotations

import logging
import re
import shutil
import uuid
from pathlib import Path

from app.core.config import settings

log = logging.getLogger("privacy_mirror.tempfiles")
_ID = re.compile(r"^[0-9a-f]{32}$")


def new_workspace() -> tuple[str, Path]:
    job_id = uuid.uuid4().hex
    path = settings.tmp_dir / job_id
    path.mkdir(parents=True, mode=0o700)
    return job_id, path


def remove_workspace(job_id: str) -> bool:
    """Delete one workspace. The id is validated so that no caller-supplied path can reach the file system."""
    if not _ID.match(job_id):
        raise ValueError("invalid workspace id")
    path = settings.tmp_dir / job_id
    shutil.rmtree(path, ignore_errors=True)
    if path.exists():
        log.warning("a temporary workspace is still locked; it will be purged at next start")
        return False
    return True


def purge_all() -> None:
    """Remove leftovers of a previous run (crash, power loss)."""
    if not settings.tmp_dir.exists():
        return
    for child in settings.tmp_dir.iterdir():
        if _ID.match(child.name):
            remove_workspace(child.name)
