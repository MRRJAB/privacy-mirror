from __future__ import annotations


class PrivacyMirrorError(Exception):
    """Base error. Messages are shown to the user, so they must never quote analysed content."""

    status = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class InvalidFile(PrivacyMirrorError):
    status, code = 422, "invalid_file"


class UnsupportedFile(PrivacyMirrorError):
    status, code = 415, "unsupported_file"


class TooLarge(PrivacyMirrorError):
    status, code = 413, "too_large"


class NotFound(PrivacyMirrorError):
    status, code = 404, "not_found"


class Conflict(PrivacyMirrorError):
    status, code = 409, "conflict"


class EngineUnavailable(PrivacyMirrorError):
    status, code = 503, "engine_unavailable"


class AnalysisTimeout(PrivacyMirrorError):
    status, code = 504, "timeout"


class Cancelled(PrivacyMirrorError):
    status, code = 499, "cancelled"
