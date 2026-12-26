"""Generate KiCad PCM custom repository files (packages.json & repository.json).

These files are uploaded as assets on every GitHub Release so KiCad's Plugin
and Content Manager can check for and install updates automatically from:
    https://github.com/sukhjeetsekhon/kicad-plugins/releases/latest/download/repository.json
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "dist"
REPO_SLUG = "sukhjeetsekhon/kicad-plugins"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _uncompressed_size(zip_path: Path) -> int:
    with zipfile.ZipFile(zip_path, "r") as zf:
        return sum(info.file_size for info in zf.infolist())


def generate_pcm_repo(
    zip_path: Path,
    out_dir: Path | None = None,
    repo_slug: str = REPO_SLUG,
) -> tuple[Path, Path]:
    """Generate `packages.json` and `repository.json` for a built PCM plugin zip."""
    target_dir = out_dir or DIST_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    metadata = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
    version = metadata["versions"][0]["version"]
    tag = f"v{version}"
    now = datetime.now(timezone.utc)
    update_time_utc = now.strftime("%Y-%m-%d %H:%M:%S")
    update_timestamp = int(now.timestamp())

    download_url = (
        f"https://github.com/{repo_slug}/releases/download/{tag}/{zip_path.name}"
    )
    download_sha256 = _sha256_file(zip_path)
    download_size = zip_path.stat().st_size
    install_size = _uncompressed_size(zip_path)

    version_entry = dict(metadata["versions"][0])
    version_entry.update(
        {
            "download_url": download_url,
            "download_sha256": download_sha256,
            "download_size": download_size,
            "install_size": install_size,
        }
    )

    package_entry = dict(metadata)
    package_entry["versions"] = [version_entry]

    packages_payload = {"packages": [package_entry]}
    packages_path = target_dir / "packages.json"
    packages_path.write_text(json.dumps(packages_payload, indent=2) + "\n", encoding="utf-8")

    packages_sha256 = _sha256_file(packages_path)
    packages_url = (
        f"https://github.com/{repo_slug}/releases/latest/download/packages.json"
    )
    repository_payload = {
        "$schema": "https://go.kicad.org/pcm/schemas/v1",
        "maintainer": metadata["maintainer"],
        "name": "KiCad Toolkit Repository",
        "packages": {
            "sha256": packages_sha256,
            "update_time_utc": update_time_utc,
            "update_timestamp": update_timestamp,
            "url": packages_url,
        },
        "resources": metadata.get("resources", {}),
    }
    repository_path = target_dir / "repository.json"
    repository_path.write_text(
        json.dumps(repository_payload, indent=2) + "\n",
        encoding="utf-8",
    )

    return packages_path, repository_path


if __name__ == "__main__":
    meta = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
    ver = meta["versions"][0]["version"]
    built_zip = DIST_DIR / f"kicad-toolkit-{ver}.zip"
    if not built_zip.exists():
        raise SystemExit(f"Expected built zip at {built_zip}. Run scripts/build_package.py first.")
    pkg_json, repo_json = generate_pcm_repo(built_zip)
    print(f"Generated PCM repo files: {pkg_json}, {repo_json}")
