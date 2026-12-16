from __future__ import annotations

import io
import os
import socket
import tempfile
from pathlib import Path

import pytest

# Isolated storage, decided before the application reads its configuration.
os.environ["PM_DATA_DIR"] = tempfile.mkdtemp(prefix="pm-test-")

from PIL import Image, ImageDraw, ImageFont

from app.core.platform import disable_power_throttling
from app.detectors.pii import ner
from app.detectors.vision import faces
from app.policies.builtin import BUILTIN_POLICIES

disable_power_throttling()


# Synthetic credentials are assembled at run time so that no scanner mistakes this repository for a leak.
class Fake:
    GITHUB = "gh" + "p_" + "a8Kd92LmQz71TnVbXw93RsYpEuHc45JfGi6W"
    AWS_ID = "AK" + "IA" + "Q3EXAMPLE7XW2B9T"
    AWS_SECRET = "wJalrXUtnFEMI" + "K7MDENGbPxRfiCYEXAMPLEKEY"
    STRIPE = "sk" + "_live_" + "4eC39HqLyjWDarjtT1zdp7dc"
    OPENAI = "s" + "k-proj-" + "Tz81kQpLm20xVbNc73RtYwEaSdFgHj45"
    JWT = "ey" + "JhbGciOiJIUzI1NiJ9" + "." + "ey" + "JzdWIiOiIxMjM0NTY3ODkwIn0" + "." + "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9P"
    SLACK = "xo" + "xb-" + "123456789012-abcdefGHIJ12345"
    DB = "postgres" + "://admin:" + "Tr0ub4dor" + "@db.example.com:5432/prod"
    PASSWORD = "Hunter2" + "!correct"
    IBAN = "FR76 3000 6000 0112 3456 7890 189"
    IBAN_DE = "DE89 3704 0044 0532 0130 00"
    CARD = "4242 4242 4242 4242"


@pytest.fixture
def fake() -> type[Fake]:
    return Fake


@pytest.fixture
def policy():
    return BUILTIN_POLICIES["default"]


FONT = Path(__import__("matplotlib").get_data_path()) / "fonts" / "ttf" / "DejaVuSansMono.ttf"


def render(lines: list[str], size: int = 18, width: int = 1100, fg="#111827", bg="#ffffff", step: int = 40) -> Image.Image:
    im = Image.new("RGB", (width, 40 + step * len(lines)), bg)
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONT), size)
    for i, line in enumerate(lines):
        draw.text((30, 20 + i * step), line, font=font, fill=fg)
    return im


def to_bytes(im: Image.Image, fmt: str = "PNG", **kwargs) -> bytes:
    buffer = io.BytesIO()
    im.save(buffer, fmt, **kwargs)
    return buffer.getvalue()


def synthetic_face(size: int = 360) -> Image.Image:
    """A procedurally drawn head: no real person is involved."""
    from PIL import ImageFilter

    im = Image.new("RGB", (size, size), (176, 190, 205))
    d = ImageDraw.Draw(im)
    s = size / 360

    def e(x0, y0, x1, y1, c):
        d.ellipse([v * s for v in (x0, y0, x1, y1)], fill=c)

    e(60, 290, 300, 480, (52, 74, 110))
    d.rectangle([150 * s, 240 * s, 210 * s, 310 * s], fill=(196, 148, 120))
    e(88, 40, 272, 250, (58, 40, 30))
    e(100, 66, 260, 284, (222, 176, 148))
    e(92, 40, 268, 120, (58, 40, 30))
    for x in (142, 218):
        e(x - 18, 152, x + 18, 172, (250, 250, 250))
        e(x - 8, 153, x + 8, 171, (50, 34, 24))
        d.line([((x - 20) * s, 138 * s), ((x + 20) * s, 136 * s)], fill=(58, 40, 30), width=max(1, round(6 * s)))
    d.line([(178 * s, 165 * s), (172 * s, 206 * s), (190 * s, 208 * s)], fill=(184, 134, 110), width=max(1, round(4 * s)))
    e(150, 226, 210, 246, (176, 84, 84))
    d.line([(150 * s, 236 * s), (210 * s, 236 * s)], fill=(120, 50, 54), width=max(1, round(3 * s)))
    return im.filter(ImageFilter.GaussianBlur(1.6 * s))


needs_models = pytest.mark.skipif(not (ner.available() and faces.available()),
                                  reason="models not installed: run scripts/download_models.py")


@pytest.fixture
def no_network(monkeypatch):
    """Fail the test if anything tries to reach a non-loopback address."""
    attempts: list = []
    original = socket.socket.connect

    def guarded(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and address[0] not in ("127.0.0.1", "::1", "localhost"):
            attempts.append(address)
            raise AssertionError(f"external connection attempted: {address}")
        return original(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)
    yield attempts
    assert not attempts


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.core.security import SESSION_TOKEN, TOKEN_HEADER
    from app.main import app

    with TestClient(app, base_url="http://127.0.0.1:8765", headers={TOKEN_HEADER: SESSION_TOKEN}) as c:
        yield c
