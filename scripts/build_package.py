"""Build a distributable KiCad 9+/10 PCM plugin zip archive.

Archive layout expected by KiCad's Plugin and Content Manager ("Install from File..."):
    metadata.json               # PCM v1 metadata with "runtime": "ipc"
    plugins/
        plugin.json             # KiCad IPC API manifest
        requirements.txt        # Python dependencies for KiCad's plugin venv
        README.md
        LICENSE
        src/kicad_toolkit/...
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "dist"


def build_package() -> Path:
    metadata = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
    version = metadata["versions"][0]["version"]
    archive_name = f"kicad-toolkit-{version}.zip"
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    archive_path = DIST_DIR / archive_name

    plugin_files = [
        ROOT / "plugin.json",
        ROOT / "requirements.txt",
        ROOT / "README.md",
        ROOT / "LICENSE",
    ]
    src_root = ROOT / "src"
    resources_root = ROOT / "resources"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(ROOT / "metadata.json", arcname="metadata.json")
        for file_path in plugin_files:
            if file_path.exists():
                rel = file_path.relative_to(ROOT).as_posix()
                zf.write(file_path, arcname=f"plugins/{rel}")
        if resources_root.exists():
            for res_file in sorted(resources_root.rglob("*")):
                if res_file.is_file():
                    rel = res_file.relative_to(ROOT).as_posix()
                    zf.write(res_file, arcname=f"plugins/{rel}")
        for py_file in sorted(src_root.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = py_file.relative_to(ROOT).as_posix()
            zf.write(py_file, arcname=f"plugins/{rel}")

    return archive_path


if __name__ == "__main__":
    out = build_package()
    print(f"Built PCM plugin package: {out}")
