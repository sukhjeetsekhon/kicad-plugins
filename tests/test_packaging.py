"""Tests validating the KiCad PCM .zip package structure."""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_script(name: str):
    script_path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(name.removesuffix(".py"), script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_versions_are_in_sync() -> None:
    import re

    from kicad_toolkit import __version__

    metadata = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
    pyproject_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, re.MULTILINE)
    assert match is not None
    assert metadata["versions"][0]["version"] == __version__
    assert match.group(1) == __version__


def test_build_package_has_valid_pcm_layout(tmp_path, monkeypatch) -> None:
    builder = _load_script("build_package.py")
    monkeypatch.setattr(builder, "DIST_DIR", tmp_path)

    archive_path = builder.build_package()
    assert archive_path.exists()

    with zipfile.ZipFile(archive_path, "r") as zf:
        names = set(zf.namelist())
        assert "metadata.json" in names
        assert "plugins/plugin.json" in names
        assert "plugins/requirements.txt" in names
        assert "plugins/src/kicad_toolkit/__main__.py" in names
        assert "plugins/resources/icon_light.png" in names
        assert "plugins/resources/icon_dark.png" in names

        metadata = json.loads(zf.read("metadata.json").decode("utf-8"))
        plugin_manifest = json.loads(zf.read("plugins/plugin.json").decode("utf-8"))

    assert metadata["$schema"] == "https://go.kicad.org/pcm/schemas/v1"
    assert metadata["type"] == "plugin"
    assert metadata["identifier"] == plugin_manifest["identifier"]
    assert metadata["versions"][0]["runtime"] == "ipc"
    assert metadata["versions"][0]["kicad_version"] == "9.0"


def test_generate_pcm_repo_outputs_valid_json(tmp_path, monkeypatch) -> None:
    builder = _load_script("build_package.py")
    repo_gen = _load_script("generate_pcm_repo.py")
    monkeypatch.setattr(builder, "DIST_DIR", tmp_path)

    archive_path = builder.build_package()
    packages_path, repository_path = repo_gen.generate_pcm_repo(archive_path, out_dir=tmp_path)

    packages = json.loads(packages_path.read_text(encoding="utf-8"))
    repository = json.loads(repository_path.read_text(encoding="utf-8"))

    version_info = packages["packages"][0]["versions"][0]
    assert version_info["download_size"] == archive_path.stat().st_size
    assert version_info["install_size"] > 0
    assert len(version_info["download_sha256"]) == 64
    assert version_info["download_url"].endswith(archive_path.name)
    assert repository["packages"]["url"].endswith("/releases/latest/download/packages.json")
    assert len(repository["packages"]["sha256"]) == 64
    assert "resources" not in repository
