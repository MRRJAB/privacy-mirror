from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.formparsers import MultiPartParser

from app import __version__
from app.api import live, routes
from app.core.config import LOOPBACK_HOSTS, settings
from app.core.errors import PrivacyMirrorError
from app.core.logging import configure_logging, describe_exception
from app.core.platform import disable_power_throttling
from app.core.security import BodyLimit, LocalGuard
from app.core.tempfiles import purge_all
from app.services.jobs import JobManager

log = logging.getLogger("privacy_mirror")

# Starlette spools uploads above 1 MB to the system temp folder. Keep analysed pictures in memory instead: the body
# limit bounds the size.
MultiPartParser.spool_max_size = settings.max_image_bytes + 4_000_000


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    disable_power_throttling()
    purge_all()
    app.state.jobs = JobManager()
    log.info("Privacy Mirror %s ready", __version__)
    yield
    app.state.jobs.shutdown()


app = FastAPI(title="Privacy Mirror", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None,
              description="Local-first privacy firewall. Every endpoint runs on this machine.")
app.add_middleware(BodyLimit)
app.add_middleware(LocalGuard)
app.include_router(routes.router)
app.include_router(live.router)


@app.exception_handler(PrivacyMirrorError)
async def known_error(_: Request, exc: PrivacyMirrorError) -> JSONResponse:
    return JSONResponse({"code": exc.code, "message": exc.message}, exc.status)


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default body echoes the rejected input, which may be the user's confidential text.
    fields = sorted({".".join(str(p) for p in e["loc"][1:]) or "body" for e in exc.errors()})
    return JSONResponse({"code": "invalid_request", "message": "Invalid field(s): " + ", ".join(fields)}, 422)


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception) -> JSONResponse:
    log.error("unexpected error: %s", describe_exception(exc))
    return JSONResponse({"code": "internal_error", "message": "Something went wrong on the local server."}, 500)


if settings.frontend_dist.exists():
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="frontend")


def run() -> None:
    import uvicorn

    if settings.host not in LOOPBACK_HOSTS:
        raise SystemExit("Privacy Mirror only listens on the loopback interface (PM_HOST must be 127.0.0.1).")
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="warning", access_log=False)


if __name__ == "__main__":
    run()
