from __future__ import annotations

import asyncio
import json
import queue
import shutil
import sys
from collections.abc import AsyncIterator
from functools import partial
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app import __version__
from app.core.cancel import CancelToken
from app.core.config import REPO_DIR, settings
from app.core.errors import InvalidFile, NotFound, PrivacyMirrorError, TooLarge, UnsupportedFile
from app.core.logging import describe_exception
from app.core.security import SESSION_TOKEN
from app.core.tempfiles import remove_workspace
from app.detectors.contextual import llm
from app.detectors.ocr.arabic import arabic_reader
from app.detectors.ocr.layout import document_from_ocr
from app.detectors.pii import ner
from app.detectors.vision import faces
from app.engines.detection.image_engine import analyze_image, ocr_engine
from app.engines.detection.reading import read_lines
from app.engines.redaction.image import encode, redact_pixels
from app.engines.risk.score import score
from app.engines.verification.image import verify_image
from app.models.schemas import (
    Capabilities,
    Capability,
    Component,
    DetectionOptions,
    ErrorBody,
    ExtractedText,
    Health,
    ImageAnalysis,
    ImageRedactionRequest,
    Job,
    Mode,
    Policy,
    RiskRequest,
    RiskScore,
    Script,
    Session,
    Setup,
    StatsSummary,
    TextAnalysis,
    TextAnalyzeRequest,
    TextRedaction,
    TextRedactRequest,
    VerificationReport,
    VerificationRequest,
    VideoRedactRequest,
)
from app.services.components import COMPONENTS, installer
from app.services.image.loader import load_image
from app.services.jobs import JobManager
from app.services.store import get_store
from app.services.text import analyze_text, protect_text
from app.services.video import ffmpeg

router = APIRouter(prefix="/api/v1", responses={"4XX": {"model": ErrorBody}, "5XX": {"model": ErrorBody}})
Upload = Annotated[UploadFile, File(description="PNG, JPEG or WebP image")]
MIME = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}
BENCHMARK_FILE = REPO_DIR / "benchmarks" / "results" / "benchmark_results.json"


def jobs(request: Request) -> JobManager:
    return request.app.state.jobs


def _options[M: BaseModel](model: type[M], raw: str) -> M:
    try:
        return model.model_validate_json(raw)
    except ValidationError as exc:
        raise InvalidFile(f"Invalid options: {exc.error_count()} field(s) rejected.") from None


# --- status ---------------------------------------------------------------------------------------------------------
@router.get("/health", tags=["status"])
def health() -> Health:
    return Health(status="ok", version=__version__, packaged=settings.packaged)


@router.get("/session", tags=["status"])
def session() -> Session:
    """Token required by every other endpoint. Only same-origin pages can read this response."""
    return Session(token=SESSION_TOKEN)


@router.get("/capabilities", tags=["status"])
def capabilities() -> Capabilities:
    model = llm.pick_model()
    face, names, video = faces.available(), ner.available(), ffmpeg.available()
    missing = "Not installed. Add it in Settings."
    items = [
        Capability(name="ocr", available=ocr_engine.available(), required=True, detail="RapidOCR, PP-OCRv6 small, CPU. Latin alphabets"),
        Capability(name="arabic", available=arabic_reader.available(), required=False, detail="PP-OCRv5 Arabic, for lines in Arabic"),
        Capability(name="rules", available=True, required=True, detail="Secrets, personal and financial patterns"),
        Capability(name="context", available=True, required=False, detail="Labels, columns and document domain"),
        Capability(name="ner", available=names, required=False,
                   detail="Multilingual DistilBERT, int8, CPU" if names else missing),
        Capability(name="faces", available=face, required=False, detail="YuNet, CPU" if face else missing),
        Capability(name="codes", available=True, required=False, detail="ZXing-C++ for QR codes and barcodes"),
        Capability(name="video", available=video, required=False,
                   detail="FFmpeg" if video else "FFmpeg was not found. Add it in Settings or install it."),
        Capability(name="llm", available=model is not None, required=False,
                   detail=f"Ollama, {model}" if model else "Ollama is not running or has no local model. Optional."),
    ]
    return Capabilities(
        version=__version__, platform=sys.platform, capabilities=items,
        modes={Mode.FAST: True, Mode.INTELLIGENT: names, Mode.ADVANCED: names and model is not None},
        limits={"image_mb": settings.max_image_bytes // 2**20, "image_mp": settings.max_image_pixels // 10**6,
                "text_chars": settings.max_text_chars, "video_mb": settings.max_video_bytes // 2**20,
                "video_seconds": settings.max_video_seconds})


# --- setup ----------------------------------------------------------------------------------------------------------
@router.get("/setup", tags=["setup"])
def setup() -> Setup:
    """Optional parts, and the progress of the downloads. This never connects."""
    items = []
    for key, c in COMPONENTS.items():
        state, progress, error = installer.status(key)
        installed = c.installed() or (key == "video" and ffmpeg.available())
        items.append(Component(id=key, title=c.title, purpose=c.purpose, licence=c.licence, source=c.source, size_mb=c.size_mb,
                               installed=installed, state=state, progress=progress, error=error))
    return Setup(packaged=settings.packaged, components=items)


@router.post("/setup/{key}", tags=["setup"], status_code=202)
def install_component(key: str) -> Setup:
    """Download one optional part. The interface calls it only when the user presses its button."""
    if key not in COMPONENTS:
        raise NotFound("Unknown component.")
    installer.start(key)
    return setup()


@router.post("/quit", tags=["setup"], status_code=202)
def quit_application(request: Request) -> Response:
    """Stop the Windows package. Started from a terminal, the application stops with Ctrl+C."""
    if not settings.packaged:
        raise NotFound("Only the Windows package can be stopped from the interface.")
    request.app.state.stop()
    return Response(status_code=202)


# --- images ---------------------------------------------------------------------------------------------------------
@router.post("/images/analyze", tags=["images"])
async def images_analyze(file: Upload, policy_id: Annotated[str, Form()] = "default",
                         mode: Annotated[Mode, Form()] = Mode.INTELLIGENT,
                         options: Annotated[str, Form(description="DetectionOptions as JSON")] = "{}") -> ImageAnalysis:
    data, policy, extra = await file.read(), get_store().policy(policy_id), _options(DetectionOptions, options)
    result, _ = await run_in_threadpool(partial(analyze_image, data, policy, mode, CancelToken(settings.analysis_timeout_s), options=extra))
    get_store().record_analysis("image", result.detections, result.duration_ms)
    return result


@router.post("/images/analyze/stream", tags=["images"], response_class=StreamingResponse)
async def images_analyze_stream(file: Upload, policy_id: Annotated[str, Form()] = "default",
                                mode: Annotated[Mode, Form()] = Mode.INTELLIGENT,
                                options: Annotated[str, Form(description="DetectionOptions as JSON")] = "{}") -> StreamingResponse:
    """Same analysis as /images/analyze, as newline-delimited JSON events emitted while the detectors run.

    Closing the connection cancels the analysis.
    """
    data, policy, extra = await file.read(), get_store().policy(policy_id), _options(DetectionOptions, options)
    token = CancelToken(settings.analysis_timeout_s)
    events: queue.Queue[dict[str, Any] | None] = queue.Queue()

    def work() -> None:
        try:
            result, _ = analyze_image(data, policy, mode, token, events.put, options=extra)
            get_store().record_analysis("image", result.detections, result.duration_ms)
            events.put({"type": "result", "result": result.model_dump(mode="json")})
        except PrivacyMirrorError as exc:
            events.put({"type": "error", "code": exc.code, "message": exc.message})
        except Exception as exc:  # turned into an error event for the client
            _log().error("streamed analysis failed: %s", describe_exception(exc))
            events.put({"type": "error", "code": "internal_error", "message": "The analysis failed unexpectedly."})
        finally:
            events.put(None)

    async def stream() -> AsyncIterator[bytes]:
        worker = asyncio.get_running_loop().run_in_executor(None, work)
        try:
            while (event := await run_in_threadpool(events.get)) is not None:
                yield json.dumps(event).encode() + b"\n"
            await worker
        finally:
            token.cancel()

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@router.post("/images/redact", tags=["images"], response_class=Response,
             responses={200: {"content": {"image/png": {}, "image/jpeg": {}, "image/webp": {}}}})
async def images_redact(file: Upload, options: Annotated[str, Form(description="ImageRedactionRequest as JSON")]) -> Response:
    data, request = await file.read(), _options(ImageRedactionRequest, options)

    def work() -> bytes:
        pixels = redact_pixels(load_image(data).pixels, request.regions, request.style, request.padding)
        return encode(pixels, request.format)

    result = await run_in_threadpool(work)
    return Response(result, media_type=MIME[request.format])


@router.post("/images/verify", tags=["images"])
async def images_verify(file: Upload, options: Annotated[str, Form(description="VerificationRequest as JSON")]) -> VerificationReport:
    data, request = await file.read(), _options(VerificationRequest, options)
    policy = get_store().policy(request.policy_id)
    report = await run_in_threadpool(verify_image, data, request, policy, CancelToken(settings.analysis_timeout_s))
    get_store().record_protected("image")
    return report


@router.post("/images/extract-text", tags=["images"])
async def images_extract_text(file: Upload, script: Annotated[Script, Form()] = "auto") -> ExtractedText:
    """Local OCR only: for the text inspection panel, and to bring a screenshot into the AI firewall. Nothing is kept."""
    data = await file.read()

    def work() -> ExtractedText:
        pixels = load_image(data).pixels
        lines = ocr_engine.read(pixels, script)
        doc = document_from_ocr(lines)
        return ExtractedText(text=doc.text, lines=len(doc.rows()), items=read_lines(lines, pixels.shape[1], pixels.shape[0]))

    return await run_in_threadpool(work)


@router.post("/risk", tags=["images"])
def risk(request: RiskRequest) -> RiskScore:
    return score(request.remaining, request.engines, request.metadata, request.limits)


# --- text -----------------------------------------------------------------------------------------------------------
@router.post("/text/analyze", tags=["text"])
def text_analyze(request: TextAnalyzeRequest) -> TextAnalysis:
    result = analyze_text(request.text, get_store().policy(request.policy_id), request.mode,
                          CancelToken(settings.analysis_timeout_s))
    get_store().record_analysis("text", result.detections, result.duration_ms)
    return result


@router.post("/text/redact", tags=["text"])
def text_redact(request: TextRedactRequest) -> TextRedaction:
    result = protect_text(request.text, request.spans, get_store().policy(request.policy_id), request.mode)
    get_store().record_protected("text")
    return result


# --- videos ---------------------------------------------------------------------------------------------------------
@router.post("/videos/analyze", tags=["videos"], status_code=202,
             openapi_extra={"requestBody": {"required": True, "content": {
                 "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}})
async def videos_analyze(request: Request, policy_id: Annotated[str, Query()] = "default",
                         mode: Annotated[Mode, Query()] = Mode.INTELLIGENT) -> Job:
    """The raw file is the request body, streamed straight to a private workspace that the job owns."""
    policy, manager = get_store().policy(policy_id), jobs(request)
    job_id, target = manager.create()
    try:
        await _receive(request, target)
        return manager.start_analysis(job_id, policy, mode)
    except BaseException:
        try:
            manager.discard(job_id)
        except NotFound:
            remove_workspace(job_id)
        raise


async def _receive(request: Request, target: Path) -> None:
    checked = False
    try:
        with target.open("wb") as fh:
            head = b""
            async for chunk in request.stream():
                if not checked:
                    head += chunk
                    if len(head) >= 12:
                        checked = True
                        if not ffmpeg.has_video_signature(head):
                            raise UnsupportedFile("Unsupported file. Privacy Mirror reads MP4, MOV and WebM videos.")
                await run_in_threadpool(fh.write, chunk)
                if shutil.disk_usage(target.parent).free < 500 * 2**20:
                    raise TooLarge("Not enough free disk space to process this video.")
    except ClientDisconnect:
        raise TooLarge("The upload was interrupted or exceeds the size limit.") from None
    if not checked:
        raise InvalidFile("The file is empty.")


@router.post("/videos/redact", tags=["videos"], status_code=202)
def videos_redact(request: Request, body: VideoRedactRequest) -> Job:
    return jobs(request).start_redaction(body)


@router.get("/jobs/{job_id}", tags=["videos"])
def job_status(request: Request, job_id: str) -> Job:
    return jobs(request).get(job_id)


@router.get("/jobs/{job_id}/output", tags=["videos"], response_class=FileResponse)
def job_output(request: Request, job_id: str) -> FileResponse:
    return FileResponse(jobs(request).output(job_id), media_type="video/mp4", filename="protected.mp4")


@router.delete("/jobs/{job_id}", tags=["videos"], status_code=204)
def job_delete(request: Request, job_id: str) -> None:
    """Cancel the processing if needed and delete every temporary file of the job."""
    jobs(request).discard(job_id)


# --- policies, statistics, benchmarks -------------------------------------------------------------------------------
@router.get("/policies", tags=["policies"])
def policies() -> list[Policy]:
    return get_store().policies()


@router.post("/policies", tags=["policies"])
def save_policy(policy: Policy) -> Policy:
    return get_store().save_policy(policy)


@router.delete("/policies/{policy_id}", tags=["policies"], status_code=204)
def delete_policy(policy_id: str) -> None:
    get_store().delete_policy(policy_id)


@router.get("/stats", tags=["statistics"])
def stats() -> StatsSummary:
    return get_store().stats()


@router.delete("/stats", tags=["statistics"], status_code=204)
def clear_stats() -> None:
    get_store().clear_stats()


@router.get("/benchmarks", tags=["statistics"])
def benchmarks() -> dict[str, Any]:
    if not BENCHMARK_FILE.exists():
        raise NotFound("No benchmark has been run on this installation yet.")
    return json.loads(BENCHMARK_FILE.read_text(encoding="utf-8"))


def _log():
    import logging

    return logging.getLogger("privacy_mirror.api")
