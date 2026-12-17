"""Optional downloads and the launcher of the Windows package. No test reaches the Internet."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import pytest

from app.services import components
from app.services.components import ChecksumMismatch, Component, File, Installer, install

BACKEND = Path(__file__).resolve().parents[1]


def part(root: Path, url: str, content: bytes, targets: dict[str, str]) -> Component:
    return Component("Test", "", "", "", len(content) / 1e6, (File(url, hashlib.sha256(content).hexdigest(), targets),), lambda: root)


def test_a_downloaded_file_is_installed_only_when_its_digest_matches(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"model" * 1000)
    good = part(tmp_path / "models", source.as_uri(), source.read_bytes(), {"": "sub/model.onnx"})
    install(good)
    assert good.installed() and (tmp_path / "models/sub/model.onnx").read_bytes() == source.read_bytes()

    bad = part(tmp_path / "other", source.as_uri(), b"something else", {"": "model.onnx"})
    with pytest.raises(ChecksumMismatch):
        install(bad)
    assert list((tmp_path / "other").iterdir()) == []  # neither the file nor a partial download remains


def test_only_the_expected_members_leave_an_archive(tmp_path):
    archive = tmp_path / "tools.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("build-9/bin/tool.exe", b"tool")
        z.writestr("build-9/../../evil.exe", b"evil")
    c = part(tmp_path / "tools", archive.as_uri(), archive.read_bytes(), {"bin/tool.exe": "tool.exe"})
    install(c)
    assert [p.name for p in (tmp_path / "tools").iterdir()] == ["tool.exe"]
    assert not list(tmp_path.rglob("evil.exe"))


def test_a_failed_download_is_reported_and_can_be_started_again(tmp_path, monkeypatch):
    missing = part(tmp_path, (tmp_path / "nothing").as_uri(), b"x", {"": "m"})
    monkeypatch.setitem(components.COMPONENTS, "names", missing)
    installer = Installer()
    for _ in range(2):
        installer.start("names")
        for _ in range(100):
            state, _, error = installer.status("names")
            if state != "downloading":
                break
            time.sleep(0.02)
        assert state == "failed" and "download failed" in error


def test_every_official_download_is_pinned_and_encrypted():
    for c in components.COMPONENTS.values():
        for f in c.files:
            assert f.url.startswith("https://") and len(f.sha256) == 64
            assert all(not Path(t).is_absolute() and ".." not in t for t in f.targets.values())
    assert dataclasses.is_dataclass(File)


def test_setup_lists_the_parts_without_connecting(client, no_network):
    body = client.get("/api/v1/setup").json()
    assert body["packaged"] is False and {"names", "faces"} <= {c["id"] for c in body["components"]}
    assert client.post("/api/v1/setup/unknown").status_code == 404
    assert client.post("/api/v1/quit").status_code == 404  # started from the source code: Ctrl+C


def test_every_model_of_the_package_is_copied_and_an_existing_one_is_kept(tmp_path):
    """The Arabic model is in a subfolder: it was in the package, and never used."""
    from app.desktop import copy_models

    bundled, models = tmp_path / "bundled", tmp_path / "data/models"
    (bundled / "ocr-arabic").mkdir(parents=True)
    (bundled / "faces.onnx").write_bytes(b"new")
    (bundled / "ocr-arabic/arabic.onnx").write_bytes(b"arabic")
    models.mkdir(parents=True)
    (models / "faces.onnx").write_bytes(b"kept")
    copy_models(bundled, models)
    assert (models / "ocr-arabic/arabic.onnx").read_bytes() == b"arabic" and (models / "faces.onnx").read_bytes() == b"kept"


@pytest.mark.skipif(sys.platform != "win32", reason="the package is for Windows")
def test_the_launcher_starts_once_and_stops_cleanly(tmp_path):
    env = os.environ | {"PM_DATA_DIR": str(tmp_path / "data"), "PYTHONPATH": str(BACKEND), "PM_OLLAMA_URL": "http://127.0.0.1:9"}
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<title>Privacy Mirror</title>", encoding="utf-8")
    env["PM_FRONTEND_DIST"] = str(dist)
    process = subprocess.Popen([sys.executable, "-m", "app.desktop", "--no-browser"], env=env, cwd=tmp_path)
    try:
        from app.desktop import running_instance

        port = None
        for _ in range(240):
            port = running_instance()
            if port or process.poll() is not None:
                break
            time.sleep(0.25)
        assert port, "the launcher did not start"
        base = f"http://127.0.0.1:{port}"
        assert b"Privacy Mirror" in urllib.request.urlopen(base).read()
        token = json.load(urllib.request.urlopen(f"{base}/api/v1/session"))["token"]
        refused = urllib.request.Request(f"{base}/api/v1/quit", method="POST")
        with pytest.raises(urllib.error.HTTPError):  # another program or site cannot stop it
            urllib.request.urlopen(refused)
        urllib.request.urlopen(urllib.request.Request(f"{base}/api/v1/quit", method="POST", headers={"X-PM-Token": token}))
        assert process.wait(timeout=30) == 0
    finally:
        if process.poll() is None:
            process.kill()
