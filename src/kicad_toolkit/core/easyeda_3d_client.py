"""Stdlib-only EasyEDA/LCSC 3D model fetcher with local cache.

Saves downloaded `.step` and converted `.wrl` models into
`~/.cache/kicad-toolkit/3dmodels/` so footprints can reference them directly
with absolute paths and zero extra dependencies inside KiCad's plugin venv.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_MODELS_DIR = Path.home() / ".cache" / "kicad-toolkit" / "3dmodels"
EASYEDA_COMPONENT_API = (
    "https://easyeda.com/api/products/{lcsc}/components?version=6.4.19.5"
)
EASYEDA_STEP_URL = "https://modules.easyeda.com/qAxj6KHrDKw4blvCG8QJPs7Y/{uuid}"
EASYEDA_OBJ_URL = "https://modules.easyeda.com/3dmodel/{uuid}"
_USER_AGENT = "Mozilla/5.0 KiCad-Toolkit"

_MODEL_UUID_RE = re.compile(r'"uuid"\s*:\s*"([0-9a-fA-F]{32})"')


def extract_easyeda_3d_uuid(payload: dict[str, Any]) -> str | None:
    """Extract the 3D model UUID from an EasyEDA component API JSON payload."""
    result = payload.get("result")
    if not isinstance(result, dict):
        return None
    pkg = result.get("packageDetail")
    if not isinstance(pkg, dict):
        return None
    data_str = (pkg.get("dataStr") or {})
    if isinstance(data_str, dict):
        for shape in data_str.get("shape") or ():
            if isinstance(shape, str) and shape.startswith("SVGNODE~"):
                json_part = shape[len("SVGNODE~") :]
                try:
                    node = json.loads(json_part)
                    attrs = node.get("attrs") or {}
                    uuid = str(attrs.get("uuid") or "").strip()
                    if uuid:
                        return uuid
                except Exception:
                    match = _MODEL_UUID_RE.search(json_part)
                    if match:
                        return match.group(1)
    # Fallback regex search inside packageDetail.dataStr
    blob = json.dumps(pkg)
    if "3dmodel" in blob.lower() or "c_para" in blob.lower():
        matches = _MODEL_UUID_RE.findall(blob)
        if matches:
            return matches[-1]
    return None


def _http_get_bytes(url: str, timeout: float = 12.0) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            return resp.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def convert_easyeda_obj_to_vrml(obj_text: str) -> str | None:
    """Convert a simple EasyEDA OBJ mesh (with optional `newmtl` blocks) to VRML 2.0.

    EasyEDA OBJ units are 1 unit = 0.1 inch (2.54 mm), which matches KiCad's
    native VRML convention (`1 unit = 0.1 inch`), so vertices can be emitted
    directly without rescaling.
    """
    vertices: list[tuple[float, float, float]] = []
    materials: dict[str, tuple[float, float, float]] = {}
    current_mtl = "_default"
    active_mtl_def: str | None = None
    faces_by_mtl: dict[str, list[list[int]]] = {}

    for raw_line in obj_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("newmtl "):
            active_mtl_def = line[7:].strip() or "_default"
            materials.setdefault(active_mtl_def, (0.6, 0.6, 0.62))
        elif line.startswith("Kd ") and active_mtl_def is not None:
            parts = line.split()
            if len(parts) >= 4:
                try:
                    materials[active_mtl_def] = (
                        float(parts[1]),
                        float(parts[2]),
                        float(parts[3]),
                    )
                except ValueError:
                    pass
        elif line.startswith("endmtl"):
            active_mtl_def = None
        elif line.startswith("usemtl "):
            current_mtl = line[7:].strip() or "_default"
        elif line.startswith("v "):
            parts = line.split()
            if len(parts) >= 4:
                try:
                    vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
                except ValueError:
                    continue
        elif line.startswith("f "):
            idxs: list[int] = []
            for tok in line.split()[1:]:
                first = tok.split("/")[0]
                try:
                    idx = int(first)
                except ValueError:
                    continue
                if idx > 0:
                    idxs.append(idx - 1)
                elif idx < 0:
                    idxs.append(len(vertices) + idx)
            if len(idxs) >= 3:
                faces_by_mtl.setdefault(current_mtl, []).append(idxs)

    if not vertices or not faces_by_mtl:
        return None

    lines = ["#VRML V2.0 utf8", "# Converted by KiCad Toolkit from EasyEDA OBJ"]
    for mtl_name, faces in faces_by_mtl.items():
        r, g, b = materials.get(mtl_name, (0.55, 0.55, 0.58))
        used_map: dict[int, int] = {}
        local_pts: list[tuple[float, float, float]] = []
        coord_indices: list[str] = []
        for face in faces:
            local_face: list[str] = []
            for orig_idx in face:
                if orig_idx < 0 or orig_idx >= len(vertices):
                    continue
                if orig_idx not in used_map:
                    used_map[orig_idx] = len(local_pts)
                    local_pts.append(vertices[orig_idx])
                local_face.append(str(used_map[orig_idx]))
            if len(local_face) >= 3:
                coord_indices.append(", ".join(local_face) + ", -1")
        if not coord_indices:
            continue
        pts_str = ",\n          ".join(f"{x:.5f} {y:.5f} {z:.5f}" for x, y, z in local_pts)
        idx_str = ",\n          ".join(coord_indices)
        lines.extend(
            [
                "Shape {",
                "  appearance Appearance {",
                "    material Material {",
                f"      diffuseColor {r:.3f} {g:.3f} {b:.3f}",
                "      specularColor 0.25 0.25 0.25",
                "      shininess 0.3",
                "    }",
                "  }",
                "  geometry IndexedFaceSet {",
                "    solid FALSE",
                "    coord Coordinate {",
                "      point [",
                f"          {pts_str}",
                "      ]",
                "    }",
                "    coordIndex [",
                f"          {idx_str}",
                "    ]",
                "  }",
                "}",
            ]
        )
    return "\n".join(lines) + "\n" if len(lines) > 2 else None


def fetch_easyeda_3d_model(
    lcsc: str,
    models_dir: Path | None = None,
    timeout: float = 12.0,
) -> tuple[Path, str] | None:
    """Download a 3D model for `lcsc` from EasyEDA.

    Returns `(path, kind)` where `kind` is `'step'` or `'wrl'`, or `None` if
    unavailable. Cached files on disk are reused immediately.
    """
    code = lcsc.strip().upper()
    if not code or not code.startswith("C"):
        return None
    out_dir = models_dir or DEFAULT_MODELS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    step_path = out_dir / f"{code}.step"
    if step_path.exists() and step_path.stat().st_size > 200:
        return step_path, "step"
    wrl_path = out_dir / f"{code}.wrl"
    if wrl_path.exists() and wrl_path.stat().st_size > 100:
        return wrl_path, "wrl"

    meta_bytes = _http_get_bytes(EASYEDA_COMPONENT_API.format(lcsc=code), timeout=timeout)
    if not meta_bytes:
        return None
    try:
        payload = json.loads(meta_bytes.decode("utf-8", errors="ignore"))
    except Exception:
        return None
    uuid = extract_easyeda_3d_uuid(payload)
    if not uuid:
        return None

    # 1. Try STEP first (best fidelity in KiCad 3D viewer)
    step_bytes = _http_get_bytes(EASYEDA_STEP_URL.format(uuid=uuid), timeout=timeout)
    if step_bytes and (b"ISO-10303-21" in step_bytes[:256] or len(step_bytes) > 500):
        step_path.write_bytes(step_bytes)
        return step_path, "step"

    # 2. Fallback to OBJ -> VRML 2.0
    obj_bytes = _http_get_bytes(EASYEDA_OBJ_URL.format(uuid=uuid), timeout=timeout)
    if obj_bytes:
        vrml = convert_easyeda_obj_to_vrml(obj_bytes.decode("utf-8", errors="ignore"))
        if vrml:
            wrl_path.write_text(vrml, encoding="utf-8")
            return wrl_path, "wrl"
    return None
