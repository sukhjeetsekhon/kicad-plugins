"""Build a distributable KiCad 9+/10 IPC plugin zip archive."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "dist"


def build_package() -> Path:
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    version = manifest.get("version") or "0.1.0"
    archive_name = f"kicad-toolkit-{version}.zip"
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    archive_path = DIST_DIR / archive_name

    include_files = [
        ROOT / "plugin.json",
        ROOT / "requirements.txt",
        ROOT / "README.md",
        ROOT / "LICENSE",
    ]
    src_root = ROOT / "src"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in include_files:
            if file_path.exists():
                zf.write(file_path, arcname=file_path.relative_to(ROOT).as_posix())
        for py_file in sorted(src_root.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            zf.write(py_file, arcname=py_file.relative_to(ROOT).as_posix())

    return archive_path


if __name__ == "__main__":
    out = build_package()
    print(f"Built plugin package: {out}")
