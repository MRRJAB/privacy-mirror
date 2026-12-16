"""Logging that cannot leak analysed content.

First line of defence: code logs counts, categories and durations, never values, and exception messages are dropped.
Second line: a filter scrubs anything that still looks like a credential or personal identifier.
"""

from __future__ import annotations

import logging
import re
import traceback

_SCRUB = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.]+"  # e-mail
    r"|\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,}"  # IBAN
    r"|\b\d(?:[ -]?\d){11,}"  # long digit runs
    r"|\b(?=[\w\-+/=.]*\d)(?=[\w\-+/=.]*[A-Za-z])[\w\-+/=.]{20,}"  # long tokens
)


class ScrubFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = _SCRUB.sub("[scrubbed]", record.getMessage())
        record.args = None
        record.exc_info = None  # exception text may quote user content: use describe_exception instead
        return True


def describe_exception(exc: BaseException) -> str:
    """Type and code location only. The exception message is deliberately omitted."""
    frames = traceback.extract_tb(exc.__traceback__)[-4:]
    where = " < ".join(f"{f.name}:{f.lineno}" for f in reversed(frames))
    return f"{type(exc).__name__} at {where}"


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.addFilter(ScrubFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger("privacy_mirror")
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    root.propagate = False
