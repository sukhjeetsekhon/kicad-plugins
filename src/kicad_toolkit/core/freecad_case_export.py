"""Headless FreeCAD B-Rep enclosure generator for filleted STEP/STL/3MF exports.

Generates true B-Rep solids with:
- Rounded vertical outer corners (3 mm default fillet)
- Top & bottom exterior chamfers (0.8 mm default)
- Real snap-fit mechanism (inner skirt lip + 4 raised snap beads on lid,
  matching internal catch grooves inside the bottom tray walls, + thumb pry-notch)
- Screw-together option (through-lid corner bores matching standoffs)
- Exact side-wall openings (USB/ports/terminals/side vents) and lid cutouts
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

from ..tools.case_generator import (
    CaseCutout,
    CaseParams,
    Standoff,
    generate_vent_holes,
    screw_head_dims,
    thread_spec_for_hole,
)
from .mesh_export import MeshPart, export_3mf, export_obj, find_freecad_cmd


def build_freecad_script(
    params: CaseParams,
    standoffs: Sequence[Standoff],
    cutouts: Sequence[CaseCutout],
    out_dir: Path,
    export_step: bool = True,
    export_stl: bool = True,
    export_mesh_json: bool = False,
) -> str:
    """Build a self-contained FreeCAD `Part` Python script for headless execution."""
    inner_w = params.board_w_mm + 2.0 * params.clearance_mm
    inner_h = params.board_h_mm + 2.0 * params.clearance_mm
    outer_w = inner_w + 2.0 * params.wall_mm
    outer_h = inner_h + 2.0 * params.wall_mm
    pcb_top_z = params.floor_mm + params.standoff_height_mm + params.pcb_thickness_mm
    tray_top_z = params.floor_mm + params.standoff_height_mm + params.inner_height_mm

    top_holes = [
        (
            c.x_mm - c.width_mm / 2.0,
            c.y_mm - c.height_mm / 2.0,
            c.x_mm + c.width_mm / 2.0,
            c.y_mm + c.height_mm / 2.0,
        )
        for c in cutouts
        if c.enabled and c.side == "top"
    ]
    vent_holes = generate_vent_holes(
        params.vent_pattern,
        inner_w,
        inner_h,
        top_holes,
        standoffs=standoffs,
        zone_x=params.vent_x_mm,
        zone_y=params.vent_y_mm,
        zone_w=params.vent_w_mm,
        zone_h=params.vent_h_mm,
    )

    spec = {
        "inner_w": inner_w,
        "inner_h": inner_h,
        "outer_w": outer_w,
        "outer_h": outer_h,
        "wall": params.wall_mm,
        "floor": params.floor_mm,
        "lid_t": params.lid_thickness_mm,
        "pcb_t": params.pcb_thickness_mm,
        "standoff_h": params.standoff_height_mm,
        "inner_h_z": params.inner_height_mm,
        "pcb_top_z": pcb_top_z,
        "tray_top_z": tray_top_z,
        "corner_r": min(params.corner_radius_mm, outer_w * 0.2, outer_h * 0.2),
        "chamfer": min(params.chamfer_mm, params.floor_mm * 0.45, params.lid_thickness_mm * 0.45),
        "lid_style": params.lid_style.value,
        "screw_head": params.screw_head_style.value,
        "lid_screws_on_snap": params.lid_screw_holes_on_snap,
        "snap_lip_h": params.snap_lip_height_mm,
        "snap_lip_clr": params.snap_lip_clearance_mm,
        "snap_bead_d": params.snap_bead_depth_mm,
        "side_vents": params.side_vents,
        "standoffs": [
            {
                "x": s.x_mm,
                "y": s.y_mm,
                "od": s.outer_dia_mm,
                "id": s.hole_dia_mm,
                "major": thread_spec_for_hole(s.hole_dia_mm)[1],
                "pitch": thread_spec_for_hole(s.hole_dia_mm)[2],
                "pilot": thread_spec_for_hole(s.hole_dia_mm)[3],
                "head_d": screw_head_dims(s.hole_dia_mm)[0],
                "head_depth": screw_head_dims(s.hole_dia_mm)[1],
            }
            for s in standoffs
            if s.enabled
        ],
        "side_cutouts": [
            {
                "side": c.side,
                "u": c.x_mm,
                "w": c.width_mm,
                "h": c.height_mm,
                "zb": max(params.floor_mm, pcb_top_z + c.z_bottom_mm),
            }
            for c in cutouts
            if c.enabled and c.side in ("front", "back", "left", "right")
        ],
        "top_holes": top_holes,
        "vent_holes": vent_holes,
        "vent_pattern": params.vent_pattern.value,
        "out_dir": str(out_dir),
        "export_step": export_step,
        "export_stl": export_stl,
        "export_mesh_json": export_mesh_json,
    }
    spec_json = json.dumps(spec)

    return f'''import json
import os
import FreeCAD as App
import Part
import Mesh

S = json.loads({spec_json!r})

def rounded_box(w, h, z0, z1, r):
    box = Part.makeBox(w, h, z1 - z0, App.Vector(-w / 2.0, -h / 2.0, z0))
    if r > 0.2:
        verts = [
            e for e in box.Edges
            if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) < 1e-4
            and abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) < 1e-4
        ]
        if verts:
            try:
                box = box.makeFillet(r, verts)
            except Exception:
                pass
    return box

def chamfer_bottom_or_top(shape, z_target, ch):
    if ch <= 0.05:
        return shape
    edges = [
        e for e in shape.Edges
        if abs(e.BoundBox.ZMin - z_target) < 1e-3 and abs(e.BoundBox.ZMax - z_target) < 1e-3
    ]
    if edges:
        try:
            return shape.makeChamfer(ch, edges)
        except Exception:
            pass
    return shape

iw, ih = S["inner_w"], S["inner_h"]
ow, oh = S["outer_w"], S["outer_h"]
wall, fl, lid_t = S["wall"], S["floor"], S["lid_t"]
tray_h = S["tray_top_z"]
r_out = S["corner_r"]
r_in = max(0.3, r_out - wall)
ch = S["chamfer"]

# --- Bottom tray ---
tray = rounded_box(ow, oh, 0.0, tray_h, r_out)
cavity = rounded_box(iw, ih, fl, tray_h + 1.0, r_in)
tray = tray.cut(cavity)
tray = chamfer_bottom_or_top(tray, 0.0, ch)

# Side cutouts
for c in S["side_cutouts"]:
    side, u, w, h, zb = c["side"], c["u"], c["w"], c["h"], c["zb"]
    if zb + h > tray_h - 0.6:
        h = max(0.5, tray_h - 0.6 - zb)
    if side in ("front", "back"):
        y0 = -oh / 2.0 - 1.0 if side == "front" else ih / 2.0 - 1.0
        cutter = Part.makeBox(w, wall + 2.0, h, App.Vector(u - w / 2.0, y0, zb))
    else:
        x0 = -ow / 2.0 - 1.0 if side == "left" else iw / 2.0 - 1.0
        cutter = Part.makeBox(wall + 2.0, w, h, App.Vector(x0, u - w / 2.0, zb))
    tray = tray.cut(cutter)

# Optional side vents
if S["side_vents"] and iw > 20.0:
    vz0 = S["pcb_top_z"] + 2.0
    if vz0 + 2.5 < tray_h - 2.0:
        for side in ("front", "back"):
            if any(c["side"] == side for c in S["side_cutouts"]):
                continue
            y0 = -oh / 2.0 - 1.0 if side == "front" else ih / 2.0 - 1.0
            for cx in (-iw * 0.25, 0.0, iw * 0.25):
                tray = tray.cut(
                    Part.makeBox(8.0, wall + 2.0, 2.5, App.Vector(cx - 4.0, y0, vz0))
                )

# Snap-fit internal catch grooves + front thumb pry-notch
if S["lid_style"] == "snap_fit":
    lip_h = S["snap_lip_h"]
    bead = S["snap_bead_d"]
    gz = tray_h - lip_h * 0.55 - 0.45
    tab_x = max(5.0, min(14.0, iw * 0.28))
    tab_y = max(5.0, min(14.0, ih * 0.28))
    if gz > fl + 1.0:
        # Recessed grooves on inner walls so lid beads snap in
        for y0 in (-ih / 2.0 - bead, ih / 2.0 - 0.05):
            tray = tray.cut(
                Part.makeBox(tab_x, bead + 0.1, 0.9, App.Vector(-tab_x / 2.0, y0, gz))
            )
        for x0 in (-iw / 2.0 - bead, iw / 2.0 - 0.05):
            tray = tray.cut(
                Part.makeBox(bead + 0.1, tab_y, 0.9, App.Vector(x0, -tab_y / 2.0, gz))
            )
    # Subtle front pry-notch at rim
    tray = tray.cut(
        Part.makeBox(10.0, wall * 0.6, 1.2, App.Vector(-5.0, -oh / 2.0 - 0.1, tray_h - 1.2))
    )

def cut_internal_thread(shape, cx, cy, z0, length, pilot_d, major_d, pitch):
    """Carve a real helical ISO metric internal thread; fall back safely to pilot bore."""
    if length <= pitch * 1.5 or major_d <= pilot_d:
        return shape
    try:
        r_min = pilot_d / 2.0
        r_max = major_d / 2.0
        h = pitch * 0.85
        helix = Part.makeHelix(pitch, length, r_min, App.Vector(cx, cy, z0))
        p1 = App.Vector(cx + r_min - 0.08, cy, z0)
        p2 = App.Vector(cx + r_max, cy, z0 + h * 0.5)
        p3 = App.Vector(cx + r_min - 0.08, cy, z0 + h)
        wire = Part.makePolygon([p1, p2, p3, p1])
        pipe = Part.Wire(helix).makePipeShell([wire], True, False)
        return shape.cut(pipe)
    except Exception:
        return shape

# Base-only standoffs rising from floor to bottom of lid (threaded internal bore)
full_st_h = max(S["standoff_h"], tray_h - fl)
for st in S["standoffs"]:
    post = Part.makeCylinder(st["od"] / 2.0, full_st_h, App.Vector(st["x"], st["y"], fl))
    bore = Part.makeCylinder(
        st["pilot"] / 2.0, full_st_h + 1.0, App.Vector(st["x"], st["y"], fl - 0.5)
    )
    boss = post.cut(bore)
    boss = cut_internal_thread(
        boss, st["x"], st["y"], fl + 0.2, full_st_h - 0.4,
        st["pilot"], st["major"], st["pitch"],
    )
    tray = tray.fuse(boss)

# --- Top lid (clean underside, resting flat on Z=0 for printing) ---
lid = rounded_box(ow, oh, 0.0, lid_t, r_out)
lid = chamfer_bottom_or_top(lid, 0.0, ch)

if S["lid_style"] == "snap_fit":
    lip_h = S["snap_lip_h"]
    clr = S["snap_lip_clr"]
    bead = S["snap_bead_d"]
    lip_t = 1.2
    lw, lh = iw - 2.0 * clr, ih - 2.0 * clr
    if lw > 6.0 and lh > 6.0:
        skirt = rounded_box(lw, lh, lid_t, lid_t + lip_h, max(0.3, r_in - clr))
        skirt_in = rounded_box(
            lw - 2.0 * lip_t,
            lh - 2.0 * lip_t,
            lid_t - 0.1,
            lid_t + lip_h + 0.5,
            max(0.2, r_in - clr - lip_t),
        )
        lid = lid.fuse(skirt.cut(skirt_in))
        # Raised snap-fit beads on 4 inner skirt sides
        bz = lid_t + lip_h * 0.45 - 0.35
        tab_x = max(5.0, min(14.0, iw * 0.28))
        tab_y = max(5.0, min(14.0, ih * 0.28))
        for y0 in (-lh / 2.0 - bead, lh / 2.0 - 0.05):
            lid = lid.fuse(Part.makeBox(tab_x, bead + 0.1, 0.7, App.Vector(-tab_x / 2.0, y0, bz)))
        for x0 in (-lw / 2.0 - bead, lw / 2.0 - 0.05):
            lid = lid.fuse(Part.makeBox(bead + 0.1, tab_y, 0.7, App.Vector(x0, -tab_y / 2.0, bz)))
want_lid_screws = S["lid_style"] == "screw_together" or S["lid_screws_on_snap"]
if want_lid_screws:
    for st in S["standoffs"]:
        uy = -st["y"]  # aligned with base standoff when lid is flipped onto tray
        hole = Part.makeCylinder(st["id"] / 2.0, lid_t + 2.0, App.Vector(st["x"], uy, -1.0))
        lid = lid.cut(hole)
        hstyle = S["screw_head"]
        hd = st["head_d"]
        hdepth = min(st["head_depth"], max(0.6, lid_t - 0.35))
        if hstyle == "countersunk":
            cone = Part.makeCone(
                hd / 2.0, st["id"] / 2.0, hdepth, App.Vector(st["x"], uy, -0.05)
            )
            lid = lid.cut(cone)
        elif hstyle == "counterbored":
            cbore = Part.makeCylinder(
                hd / 2.0, hdepth + 0.05, App.Vector(st["x"], uy, -0.05)
            )
            lid = lid.cut(cbore)

for hx0, hy0, hx1, hy1 in S["top_holes"]:
    if hx1 - hx0 > 0.2 and hy1 - hy0 > 0.2:
        lid = lid.cut(Part.makeBox(hx1 - hx0, hy1 - hy0, lid_t + 2.0, App.Vector(hx0, hy0, -1.0)))

# True-shape ventilation openings (round cylinders, regular hexagons, or slots)
vpat = S["vent_pattern"]
for hx0, hy0, hx1, hy1 in S["vent_holes"]:
    w, h = hx1 - hx0, hy1 - hy0
    cx, cy = (hx0 + hx1) / 2.0, (hy0 + hy1) / 2.0
    if w <= 0.2 or h <= 0.2:
        continue
    if vpat == "round_grid":
        r = min(w, h) / 2.0
        lid = lid.cut(Part.makeCylinder(r, lid_t + 2.0, App.Vector(cx, cy, -1.0)))
    elif vpat == "hex_grid":
        import math
        r = min(w, h) / 2.0
        pts = [
            App.Vector(
                cx + r * math.cos(math.radians(60 * k)),
                cy + r * math.sin(math.radians(60 * k)),
                -1.0,
            )
            for k in range(6)
        ]
        pts.append(pts[0])
        face = Part.Face(Part.makePolygon(pts))
        lid = lid.cut(face.extrude(App.Vector(0, 0, lid_t + 2.0)))
    else:
        lid = lid.cut(Part.makeBox(w, h, lid_t + 2.0, App.Vector(hx0, hy0, -1.0)))

out_dir = S["out_dir"]
os.makedirs(out_dir, exist_ok=True)
if S["export_step"]:
    tray.exportStep(os.path.join(out_dir, "pcb_case_bottom.step"))
    lid.exportStep(os.path.join(out_dir, "pcb_case_lid.step"))
    lid_placed = lid.copy()
    lid_placed.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 180)
    lid_placed.translate(App.Vector(0, 0, tray_h + lid_t + 0.2))
    Part.makeCompound([tray, lid_placed]).exportStep(
        os.path.join(out_dir, "pcb_case_assembly.step")
    )
if S["export_stl"] or S["export_mesh_json"]:
    import MeshPart
    m_tray = MeshPart.meshFromShape(Shape=tray, LinearDeflection=0.05, AngularDeflection=0.25)
    m_lid = MeshPart.meshFromShape(Shape=lid, LinearDeflection=0.05, AngularDeflection=0.25)
    if S["export_stl"]:
        m_tray.write(os.path.join(out_dir, "pcb_case_bottom.stl"))
        m_lid.write(os.path.join(out_dir, "pcb_case_lid.stl"))
    if S["export_mesh_json"]:
        def _dump_mesh(m):
            pts, facets = m.Topology
            return {{
                "verts": [[round(p.x, 4), round(p.y, 4), round(p.z, 4)] for p in pts],
                "tris": [list(f) for f in facets],
            }}
        with open(os.path.join(out_dir, "_fc_meshes.json"), "w", encoding="utf-8") as fh:
            json.dump({{"bottom": _dump_mesh(m_tray), "lid": _dump_mesh(m_lid)}}, fh)
print("FREECAD_CASE_OK")
'''


def export_case_via_freecad(
    params: CaseParams,
    standoffs: Sequence[Standoff],
    cutouts: Sequence[CaseCutout],
    out_dir: Path,
    *,
    export_step: bool = True,
    export_stl: bool = True,
    export_3mf_file: bool = False,
    export_obj_file: bool = False,
    timeout: float = 90.0,
) -> list[str]:
    """Run headless FreeCAD to export filleted B-Rep `.step`, `.stl`, `.3mf`, and `.obj` files."""
    fc_cmd = find_freecad_cmd()
    if fc_cmd is None:
        raise RuntimeError("FreeCAD (freecadcmd) not found on this machine.")

    want_mesh_json = export_3mf_file or export_obj_file
    out_dir.mkdir(parents=True, exist_ok=True)
    script = build_freecad_script(
        params,
        standoffs,
        cutouts,
        out_dir,
        export_step=export_step,
        export_stl=export_stl,
        export_mesh_json=want_mesh_json,
    )
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(script)
        script_path = Path(tmp.name)

    try:
        proc = subprocess.run(
            [str(fc_cmd), str(script_path)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0 or "FREECAD_CASE_OK" not in proc.stdout:
            raise RuntimeError(
                f"FreeCAD export failed (code {proc.returncode}): "
                f"{(proc.stderr or proc.stdout).strip()[-400:]}"
            )
    finally:
        script_path.unlink(missing_ok=True)

    written: list[str] = []
    if export_step:
        for name in ("pcb_case_bottom.step", "pcb_case_lid.step", "pcb_case_assembly.step"):
            if (out_dir / name).exists():
                written.append(name)
    if export_stl:
        for name in ("pcb_case_bottom.stl", "pcb_case_lid.stl"):
            if (out_dir / name).exists():
                written.append(name)

    mesh_json = out_dir / "_fc_meshes.json"
    if want_mesh_json and mesh_json.exists():
        try:
            data = json.loads(mesh_json.read_text(encoding="utf-8"))
            b_verts = [tuple(v) for v in data["bottom"]["verts"]]
            b_tris = [tuple(t) for t in data["bottom"]["tris"]]
            l_verts = [tuple(v) for v in data["lid"]["verts"]]
            l_tris = [tuple(t) for t in data["lid"]["tris"]]
            parts: list[MeshPart] = [
                ("case_bottom", b_verts, b_tris, (52, 73, 94)),
                ("case_lid", l_verts, l_tris, (148, 163, 184)),
            ]
            if export_3mf_file:
                p = export_3mf(out_dir / "pcb_case_assembly.3mf", parts)
                written.append(p.name)
            if export_obj_file:
                p = export_obj(out_dir / "pcb_case_assembly.obj", parts)
                written.append(p.name)
        finally:
            mesh_json.unlink(missing_ok=True)
    return written
