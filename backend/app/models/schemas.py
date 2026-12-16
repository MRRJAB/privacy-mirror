"""Shared data contract. The TypeScript types are generated from these models through OpenAPI."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Severity(StrEnum):
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @property
    def rank(self) -> int:
        return list(Severity).index(self)


class Category(StrEnum):
    PERSON_NAME = "PERSON_NAME"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    ADDRESS = "ADDRESS"
    DATE_OF_BIRTH = "DATE_OF_BIRTH"
    ID_NUMBER = "ID_NUMBER"
    IBAN = "IBAN"
    BIC = "BIC"
    CREDIT_CARD = "CREDIT_CARD"
    BANK_ACCOUNT = "BANK_ACCOUNT"
    SALARY = "SALARY"
    FINANCIAL_AMOUNT = "FINANCIAL_AMOUNT"
    API_KEY = "API_KEY"
    ACCESS_TOKEN = "ACCESS_TOKEN"  # noqa: S105
    JWT = "JWT"
    PASSWORD = "PASSWORD"  # noqa: S105
    CONNECTION_STRING = "CONNECTION_STRING"
    PRIVATE_KEY = "PRIVATE_KEY"
    SESSION_ID = "SESSION_ID"
    SECRET_URL = "SECRET_URL"  # noqa: S105
    INTERNAL_HOST = "INTERNAL_HOST"
    FACE = "FACE"
    LICENSE_PLATE = "LICENSE_PLATE"
    QR_CODE = "QR_CODE"
    BARCODE = "BARCODE"
    MEDICAL = "MEDICAL"
    CLIENT_NAME = "CLIENT_NAME"
    PROJECT_NAME = "PROJECT_NAME"
    PERSONAL_DETAIL = "PERSONAL_DETAIL"  # place of birth, signature
    REFERENCE = "REFERENCE"  # customer, supplier, ticket, transaction and administrative numbers
    CONFIDENTIAL_MARKING = "CONFIDENTIAL_MARKING"
    CUSTOM_KEYWORD = "CUSTOM_KEYWORD"
    MANUAL = "MANUAL"


class Action(StrEnum):
    REDACT = "REDACT"
    REVIEW = "REVIEW"
    NONE = "NONE"


class ConfidenceKind(StrEnum):
    """Where a confidence number comes from. None of them is a calibrated probability."""

    CHECKSUM = "checksum"  # the value passes a checksum (Luhn, mod 97)
    PATTERN = "pattern"  # fixed weight of a distinctive format
    CONTEXT = "context"  # fixed weight of a label or column header
    MODEL = "model"  # raw score of a neural model
    USER = "user"


class Mode(StrEnum):
    FAST = "fast"
    INTELLIGENT = "intelligent"
    ADVANCED = "advanced"


Country = Literal["TN", "FR", "DE", "US"]
Script = Literal["auto", "latin", "arabic"]
Limit = Literal["no_text", "low_confidence", "unsupported_language", "incomplete", "detector_unavailable"]
ShortText = Annotated[str, Field(min_length=2, max_length=80)]
# "EMP-####": # is a digit, @ a letter, * a letter or a digit. Anything else is itself.
Mask = Annotated[str, Field(min_length=3, max_length=40, pattern=r"^[^\s].*[#@*]|^[#@*]")]


class DetectionOptions(BaseModel):
    """What the user adds to the policy for one analysis. Never stored."""

    model_config = ConfigDict(extra="forbid")

    script: Script = Field("auto", description="Alphabet of the picture. auto: Latin first, then Arabic where Latin fails.")
    countries: Annotated[list[Country], Field(max_length=10)] = Field([], description="Formats of these countries only. Empty: every country.")
    keywords: Annotated[list[ShortText], Field(max_length=200)] = []
    labels: Annotated[list[ShortText], Field(max_length=100)] = Field([], description="Labels of your organisation: the value next to them is reported.")
    identifiers: Annotated[list[Mask], Field(max_length=100)] = Field([], description="Formats such as EMP-####. # is a digit, @ a letter, * either.")


class BoundingBox(BaseModel):
    x: int
    y: int
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]


class Finding(BaseModel):
    """What every detection has in common, whatever the medium."""

    id: str
    category: Category
    confidence: Annotated[float, Field(ge=0, le=1)]
    confidence_kind: ConfidenceKind
    severity: Severity
    source: str
    explanation: str
    recommended_action: Action


class Detection(Finding):
    bounding_box: BoundingBox
    entity: str = Field("", description="Precise type when the rules know it, such as Tunisian RIB.")


class Reading(BaseModel):
    """How well the text was read. The text itself is only given by /images/extract-text, when the user asks to see it."""

    lines: int = 0
    confidence: Annotated[float, Field(ge=0, le=1)] = 0
    unread: int = Field(0, description="Areas that look like text and could not be read.")
    scripts: list[Literal["latin", "arabic", "other"]] = []


class TextDetection(Finding):
    start: int
    end: int


class EngineStatus(BaseModel):
    name: str
    status: Literal["ok", "failed", "unavailable", "skipped"]
    duration_ms: int = 0
    detail: str | None = None


class MetadataItem(BaseModel):
    category: Literal[
        "EXIF", "GPS", "DEVICE", "AUTHOR", "DATES", "COMMENT", "THUMBNAIL", "XMP", "IPTC", "ICC_PROFILE",
        "TRAILING_DATA", "EXTRA_FRAMES", "OTHER",
    ]
    severity: Severity
    fields: list[str] = Field(description="Field names only; values are never returned.")


class RiskScore(BaseModel):
    score: Annotated[int, Field(ge=0, le=100)]
    level: Severity
    remaining: int
    critical: int
    coverage_penalty: int = Field(description="Points added because a detector failed or was unavailable.")
    notes: list[str] = []


class DocumentContext(BaseModel):
    domain: Literal["developer", "banking", "healthcare", "hr", "general"]
    marked_confidential: bool = False


class ImageAnalysis(BaseModel):
    width: int
    height: int
    format: str
    mode: Mode
    policy_id: str
    detections: list[Detection]
    metadata: list[MetadataItem]
    engines: list[EngineStatus]
    context: DocumentContext
    risk: RiskScore
    duration_ms: int
    warnings: list[str] = []
    reading: Reading = Reading()
    limits: list[Limit] = Field([], description="Reasons not to trust an empty result. Shown next to the findings.")


class RedactionStyle(StrEnum):
    OPAQUE = "opaque"
    LABEL = "label"
    PIXELATE = "pixelate"
    BLUR = "blur"


class RedactionRegion(BaseModel):
    bounding_box: BoundingBox
    category: Category = Category.MANUAL


class ImageRedactionRequest(BaseModel):
    regions: Annotated[list[RedactionRegion], Field(max_length=2000)]
    style: RedactionStyle = RedactionStyle.OPAQUE
    padding: Annotated[int, Field(ge=0, le=40)] = 3
    format: Literal["png", "jpeg", "webp"] = "png"


class VerificationRequest(BaseModel):
    regions: Annotated[list[RedactionRegion], Field(max_length=2000)] = []
    style: RedactionStyle = RedactionStyle.OPAQUE
    policy_id: str = "default"
    mode: Mode = Mode.INTELLIGENT
    detection: DetectionOptions = DetectionOptions()


class VerificationCheck(BaseModel):
    name: Literal["masked_regions", "readable_content", "metadata", "engines", "reading"]
    status: Literal["pass", "warn", "fail"]
    detail: str


class VerificationReport(BaseModel):
    checks: list[VerificationCheck]
    residual: list[Detection]
    metadata: list[MetadataItem]
    risk: RiskScore
    disclaimer: str = (
        "Automated verification is an additional control, not a guarantee. Review the file before sharing it."
    )


class RiskItem(BaseModel):
    severity: Severity
    confidence: Annotated[float, Field(ge=0, le=1)]


class RiskRequest(BaseModel):
    remaining: Annotated[list[RiskItem], Field(max_length=5000)]
    engines: list[EngineStatus] = []
    metadata: list[Severity] = []
    limits: list[Limit] = []


class TextAnalyzeRequest(BaseModel):
    text: str
    policy_id: str = "default"
    mode: Mode = Mode.INTELLIGENT


class TextAnalysis(BaseModel):
    mode: Mode
    policy_id: str
    detections: list[TextDetection]
    engines: list[EngineStatus]
    context: DocumentContext
    risk: RiskScore
    duration_ms: int
    warnings: list[str] = []


class TextSpan(BaseModel):
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=0)]
    category: Category


class TextRedactRequest(BaseModel):
    text: str
    spans: Annotated[list[TextSpan], Field(max_length=20000)]
    policy_id: str = "default"
    mode: Mode = Mode.INTELLIGENT


class TextRedaction(BaseModel):
    text: str
    replacements: dict[str, int] = Field(description="Placeholder type -> number of distinct values replaced.")
    residual: list[TextDetection]
    risk: RiskScore


class ReadLine(BaseModel):
    text: str
    confidence: Annotated[float, Field(ge=0, le=1)]
    bounding_box: BoundingBox


class ExtractedText(BaseModel):
    text: str
    lines: int
    items: list[ReadLine] = Field([], description="The same text line by line, with the confidence of the recognition.")


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,47}$")]
    name: Annotated[str, Field(min_length=1, max_length=60)]
    description: Annotated[str, Field(max_length=300)] = ""
    builtin: bool = False
    severities: dict[Category, Severity] = {}
    disabled_categories: list[Category] = []
    keywords: Annotated[list[Annotated[str, Field(min_length=2, max_length=80)]], Field(max_length=200)] = []
    internal_domains: Annotated[list[Annotated[str, Field(min_length=3, max_length=120)]], Field(max_length=100)] = []
    min_confidence: Annotated[float, Field(ge=0, le=1)] = 0.4
    countries: Annotated[list[Country], Field(max_length=10)] = Field([], description="Formats of these countries only. Empty: every country.")
    labels: Annotated[list[ShortText], Field(max_length=100)] = []
    identifiers: Annotated[list[Mask], Field(max_length=100)] = []

    def extended(self, options: DetectionOptions) -> Policy:
        return self.model_copy(update={
            "countries": options.countries or self.countries, "keywords": [*self.keywords, *options.keywords],
            "labels": [*self.labels, *options.labels], "identifiers": [*self.identifiers, *options.identifiers]})


class VideoTrack(Finding):
    boxes: list[tuple[int, int, int, int, int]] = Field(
        description="(frame, x, y, width, height) key frames; a box holds until the next key frame."
    )
    first_frame: int
    last_frame: int


class VideoInfo(BaseModel):
    width: int
    height: int
    fps: float
    frames: int
    duration_s: float
    has_audio: bool


class VideoCoverage(BaseModel):
    frames_decoded: int
    frames_analyzed: int
    frames_reused: int = Field(description="Frames visually identical to the last analysed one.")
    note: str


class VideoAnalysis(BaseModel):
    video: VideoInfo
    tracks: list[VideoTrack]
    coverage: VideoCoverage
    engines: list[EngineStatus]
    risk: RiskScore
    policy_id: str
    mode: Mode


class VideoManualRegion(BaseModel):
    bounding_box: BoundingBox
    first_frame: Annotated[int, Field(ge=0)] = 0
    last_frame: Annotated[int, Field(ge=0)] = 2**31 - 1


class VideoRedactRequest(BaseModel):
    job_id: Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
    excluded_tracks: Annotated[list[str], Field(max_length=5000)] = []
    manual_regions: Annotated[list[VideoManualRegion], Field(max_length=200)] = []
    style: RedactionStyle = RedactionStyle.OPAQUE
    padding: Annotated[int, Field(ge=0, le=40)] = 4
    keep_audio: bool = False


class VideoVerification(BaseModel):
    frames_checked: int
    residual: int = Field(description="Frames where a masked region still shows varying pixels.")
    audio_present: bool
    metadata_tags: list[str]
    detail: str
    frames_reread: int = Field(0, description="Exported frames, spread over the video, where every detector ran again.")
    still_readable: list[Category] = Field([], description="Categories found again in those frames.")


class JobState(StrEnum):
    QUEUED = "queued"
    ANALYZING = "analyzing"
    ANALYZED = "analyzed"
    REDACTING = "redacting"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job(BaseModel):
    id: str
    state: JobState
    progress: Annotated[float, Field(ge=0, le=1)]
    stage: str
    error: str | None = None
    analysis: VideoAnalysis | None = None
    verification: VideoVerification | None = None


class Capability(BaseModel):
    name: str
    available: bool
    required: bool
    detail: str


class Capabilities(BaseModel):
    version: str
    platform: str
    capabilities: list[Capability]
    modes: dict[Mode, bool]
    limits: dict[str, int]


class Health(BaseModel):
    status: Literal["ok"]
    version: str
    packaged: bool = Field(description="True in the Windows package, false when started from the source code.")


class Component(BaseModel):
    """An optional part that the user can download."""

    id: str
    title: str
    purpose: str
    licence: str
    source: str
    size_mb: float
    installed: bool
    state: Literal["idle", "downloading", "failed"]
    progress: Annotated[float, Field(ge=0, le=1)]
    error: str | None = None


class Setup(BaseModel):
    packaged: bool
    components: list[Component]


class Session(BaseModel):
    token: str


class ErrorBody(BaseModel):
    code: str
    message: str


class StatsSummary(BaseModel):
    analyses: int
    files_protected: int
    by_category: dict[str, int]
    by_severity: dict[str, int]
    by_day: dict[str, int]
    median_duration_ms: int | None
