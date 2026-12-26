"""Tests validating the KiCad PCM .zip package structure."""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_build_package():
    script_path = ROOT / "scripts" / "build_package.py"
    spec = importlib.util.spec_from_file_location("build_package", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_package_has_valid_pcm_layout(tmp_path, monkeypatch) -> None:
    builder = _load_build_package()
    monkeypatch.setattr(builder, "DIST_DIR", tmp_path)

    archive_path = builder.build_package()
    assert archive_path.exists()

    with zipfile.ZipFile(archive_path, "r") as zf:
        names = set(zf.namelist())
        assert "metadata.json" in names
        assert "plugins/plugin.json" in names
        assert "plugins/requirements.txt" in names
        assert "plugins/src/kicad_toolkit/__main__.py" in names

        metadata = json.loads(zf.read("metadata.json").decode("utf-8"))
        plugin_manifest = json.loads(zf.read("plugins/plugin.json").decode("utf-8"))

    assert metadata["$schema"] == "https://go.kicad.org/pcm/schemas/v1"
    assert metadata["type"] == "plugin"
    assert metadata["identifier"] == plugin_manifest["identifier"]
    assert metadata["versions"][0]["runtime"] == "ipc"
    assert metadata["versions"][0]["kicad_version"] == "9.0"
