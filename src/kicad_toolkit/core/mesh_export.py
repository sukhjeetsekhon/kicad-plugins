"""Pure-Python 3D mesh exporters (`.stl`, `.3mf`, `.obj`, `.scad`) + optional `.step`.

Zero external dependencies: binary STL, Wavefront OBJ, OPC/3MF, and parametric
OpenSCAD are generated directly with Python's standard library. Native `.step`
export automatically uses `freecadcmd` or `build123d` when installed locally.
"""

from __future__ import annotations

import shutil
import struct
import zipfile
from collections.abc import Sequence
from pathlib import Path

Vec3f = tuple[float, float, float]
TriIdx = tuple[int, int, int]
MeshPart = tuple[str, list[Vec3f], list[TriIdx], tuple[int, int, int]]


def _triangle_normal(a: Vec3f, b: Vec3f, c: Vec3f) -> Vec3f:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    length = (nx * nx + ny * ny + nz * nz) ** 0.5
    if length <= 1e-12:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)


def export_binary_stl(
    path: Path,
    vertices: Sequence[Vec3f],
    triangles: Sequence[TriIdx],
    header_text: str = "KiCad Toolkit Case Generator",
) -> Path:
    """Write a standard little-endian binary STL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header = header_text.encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    chunks = [header, struct.pack("<I", len(triangles))]
    for i0, i1, i2 in triangles:
        a, b, c = vertices[i0], vertices[i1], vertices[i2]
        n = _triangle_normal(a, b, c)
        chunks.append(struct.pack("<12fH", *n, *a, *b, *c, 0))
    path.write_bytes(b"".join(chunks))
    return path


def export_obj(path: Path, parts: Sequence[MeshPart]) -> Path:
    """Write one or more named mesh parts to a Wavefront `.obj` file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Exported by KiCad Toolkit Case Generator (units: mm)"]
    v_offset = 1
    for name, verts, tris, _rgb in parts:
        lines.append(f"o {name}")
        for x, y, z in verts:
            lines.append(f"v {x:.4f} {y:.4f} {z:.4f}")
        for i0, i1, i2 in tris:
            lines.append(f"f {i0 + v_offset} {i1 + v_offset} {i2 + v_offset}")
        v_offset += len(verts)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def export_3mf(path: Path, parts: Sequence[MeshPart]) -> Path:
    """Write a valid 3MF (ZIP + XML) archive with millimeter units and part colors."""
    path.parent.mkdir(parents=True, exist_ok=True)
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" '
        'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        "</Relationships>"
    )

    obj_xml: list[str] = []
    build_items: list[str] = []
    for obj_id, (name, verts, tris, (r, g, b)) in enumerate(parts, start=1):
        v_xml = "".join(
            f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in verts
        )
        t_xml = "".join(
            f'<triangle v1="{i0}" v2="{i1}" v3="{i2}"/>' for i0, i1, i2 in tris
        )
        color_hex = f"#{r:02X}{g:02X}{b:02X}FF"
        obj_xml.append(
            f'<object id="{obj_id}" name="{name}" type="model" pid="1" pindex="{obj_id - 1}">'
            f"<mesh><vertices>{v_xml}</vertices><triangles>{t_xml}</triangles></mesh>"
            "</object>"
        )
        build_items.append(f'<item objectid="{obj_id}"/>')
        _ = color_hex

    base_colors = "".join(
        f'<base name="{name}" displaycolor="#{r:02X}{g:02X}{b:02X}FF"/>'
        for name, _v, _t, (r, g, b) in parts
    )
    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
        f'<resources><basematerials id="1">{base_colors}</basematerials>'
        f'{"".join(obj_xml)}</resources>'
        f'<build>{"".join(build_items)}</build>'
        "</model>"
    )

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
    return path


def find_freecad_cmd() -> Path | None:
    """Locate `freecadcmd` / `FreeCADCmd.exe` on PATH or standard install locations."""
    for name in ("freecadcmd", "FreeCADCmd", "freecadcmd.exe", "FreeCADCmd.exe"):
        found = shutil.which(name)
        if found:
            return Path(found)
    candidates: list[Path] = []
    local_app = Path.home() / "AppData" / "Local" / "Programs"
    if local_app.is_dir():
        candidates.extend(sorted(local_app.glob("FreeCAD*/bin/freecadcmd.exe"), reverse=True))
    prog_files = Path(r"C:\Program Files")
    if prog_files.is_dir():
        candidates.extend(sorted(prog_files.glob("FreeCAD*/bin/freecadcmd.exe"), reverse=True))
        candidates.extend(sorted(prog_files.glob("FreeCAD*/bin/FreeCADCmd.exe"), reverse=True))
    for p in (
        Path("/usr/bin/freecadcmd"),
        Path("/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"),
    ):
        candidates.append(p)
    for p in candidates:
        if p.is_file():
            return p
    return None


def detect_step_backend() -> str | None:
    """Return an installed local `.step` backend name (`'freecad'` or `'build123d'`), if any."""
    if find_freecad_cmd() is not None:
        return "freecad"
    try:
        import build123d  # noqa: F401

        return "build123d"
    except Exception:
        return None
