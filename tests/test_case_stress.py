"""Stress tests for Parametric PCB Case Generation (pure-Python + real FreeCAD B-Rep)."""

from __future__ import annotations

import math
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pytest

from kicad_toolkit.core.freecad_case_export import export_case_via_freecad
from kicad_toolkit.core.mesh_export import (
    export_3mf,
    export_binary_stl,
    export_obj,
    find_freecad_cmd,
)
from kicad_toolkit.tools.case_generator import (
    CaseCutout,
    CaseParams,
    CutoutKind,
    LidStyle,
    ScrewHeadStyle,
    Standoff,
    VentPattern,
    build_case_meshes,
    generate_vent_holes,
    screw_head_dims,
)


def _triangle_area(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    c: tuple[float, float, float],
) -> float:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    return 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz)


@pytest.mark.parametrize(
    "board_w,board_h",
    [(20.0, 15.0), (50.0, 40.0), (120.0, 90.0), (150.0, 25.0)],
)
@pytest.mark.parametrize("lid_style", [LidStyle.SNAP_FIT, LidStyle.SCREW_TOGETHER])
@pytest.mark.parametrize("vent_pattern", list(VentPattern))
def test_mesh_matrix_valid_dimensions_and_non_degenerate(
    board_w: float,
    board_h: float,
    lid_style: LidStyle,
    vent_pattern: VentPattern,
) -> None:
    st_x = board_w / 2.0 - 3.5
    st_y = board_h / 2.0 - 3.5
    standoffs = [
        Standoff(-st_x, -st_y, 6.4, 3.1, "MH1"),
        Standoff(st_x, -st_y, 6.4, 3.1, "MH2"),
        Standoff(-st_x, st_y, 6.4, 3.1, "MH3"),
        Standoff(st_x, st_y, 6.4, 3.1, "MH4"),
    ]
    cutouts = [
        CaseCutout(CutoutKind.LED, "top", 0.0, 0.0, 3.0, 3.0, 0.0, "D1"),
        CaseCutout(CutoutKind.PORT, "left", 0.0, 0.0, 9.0, 4.5, 0.0, "USB"),
    ]
    params = CaseParams(
        board_w_mm=board_w,
        board_h_mm=board_h,
        lid_style=lid_style,
        vent_pattern=vent_pattern,
        side_vents=True,
    )
    bottom, lid = build_case_meshes(params, standoffs, cutouts)

    outer_w = board_w + 2 * params.clearance_mm + 2 * params.wall_mm
    outer_h = board_h + 2 * params.clearance_mm + 2 * params.wall_mm
    tray_top_z = params.floor_mm + params.standoff_height_mm + params.inner_height_mm

    b_verts, b_tris = bottom[1], bottom[2]
    l_verts, l_tris = lid[1], lid[2]
    assert len(b_tris) > 12 and len(l_tris) > 12

    # Base bounding box matches outer dimensions and base standoffs reach tray_top_z
    span_x = max(v[0] for v in b_verts) - min(v[0] for v in b_verts)
    span_y = max(v[1] for v in b_verts) - min(v[1] for v in b_verts)
    assert span_x == pytest.approx(outer_w, abs=0.1)
    assert span_y == pytest.approx(outer_h, abs=0.1)
    assert max(v[2] for v in b_verts) == pytest.approx(tray_top_z, abs=0.05)

    # Zero degenerate triangles
    for i0, i1, i2 in b_tris:
        assert _triangle_area(b_verts[i0], b_verts[i1], b_verts[i2]) > 1e-7
    for i0, i1, i2 in l_tris:
        assert _triangle_area(l_verts[i0], l_verts[i1], l_verts[i2]) > 1e-7

    # Screw-together lid must be completely flat (no standoffs hanging off underside)
    if lid_style is LidStyle.SCREW_TOGETHER:
        assert max(v[2] for v in l_verts) == pytest.approx(params.lid_thickness_mm, abs=0.05)


def test_vents_never_overlap_any_standoff_or_cutout_across_zones() -> None:
    standoffs = [
        Standoff(-20.0, -15.0, 6.4, 3.1, "MH1"),
        Standoff(20.0, -15.0, 6.4, 3.1, "MH2"),
        Standoff(-20.0, 15.0, 6.4, 3.1, "MH3"),
        Standoff(20.0, 15.0, 6.4, 3.1, "MH4"),
    ]
    blocked = [(-8.0, -4.0, 8.0, 4.0), (10.0, 5.0, 14.0, 9.0)]
    zones = [(0.0, 0.0, 0.0, 0.0), (-12.0, 6.0, 18.0, 14.0), (10.0, -8.0, 20.0, 14.0)]
    for pattern in (VentPattern.SLOTS, VentPattern.ROUND_GRID, VentPattern.HEX_GRID):
        for zx, zy, zw, zh in zones:
            holes = generate_vent_holes(
                pattern, 50.0, 40.0, blocked, standoffs=standoffs,
                zone_x=zx, zone_y=zy, zone_w=zw, zone_h=zh,
            )
            for hx0, hy0, hx1, hy1 in holes:
                for bx0, by0, bx1, by1 in blocked:
                    assert not (hx0 < bx1 and hx1 > bx0 and hy0 < by1 and hy1 > by0)
                for st in standoffs:
                    r = st.outer_dia_mm / 2.0
                    assert not (
                        hx0 < st.x_mm + r
                        and hx1 > st.x_mm - r
                        and hy0 < st.y_mm + r
                        and hy1 > st.y_mm - r
                    )


def test_exporters_handle_all_formats(tmp_path: Path) -> None:
    params = CaseParams(board_w_mm=50.0, board_h_mm=40.0, lid_style=LidStyle.SCREW_TOGETHER)
    standoffs = [Standoff(-20.0, -15.0, 6.4, 3.1, "MH1")]
    bottom, lid = build_case_meshes(params, standoffs, [])
    assert export_binary_stl(tmp_path / "b.stl", bottom[1], bottom[2]).stat().st_size > 84
    assert export_obj(tmp_path / "a.obj", [bottom, lid]).stat().st_size > 50
    mf = export_3mf(tmp_path / "a.3mf", [bottom, lid])
    with zipfile.ZipFile(mf, "r") as zf:
        assert "3D/3dmodel.model" in zf.namelist()


@pytest.mark.skipif(find_freecad_cmd() is None, reason="FreeCAD not installed")
@pytest.mark.parametrize(
    "lid_style,screw_head,vent_pattern,on_snap",
    [
        (LidStyle.SCREW_TOGETHER, ScrewHeadStyle.COUNTERSUNK, VentPattern.ROUND_GRID, False),
        (LidStyle.SCREW_TOGETHER, ScrewHeadStyle.COUNTERBORED, VentPattern.HEX_GRID, False),
        (LidStyle.SNAP_FIT, ScrewHeadStyle.COUNTERSUNK, VentPattern.SLOTS, True),
    ],
)
def test_freecad_brep_stress_and_hole_inspection(
    tmp_path: Path,
    lid_style: LidStyle,
    screw_head: ScrewHeadStyle,
    vent_pattern: VentPattern,
    on_snap: bool,
) -> None:
    params = CaseParams(
        board_w_mm=50.0,
        board_h_mm=40.0,
        lid_style=lid_style,
        screw_head_style=screw_head,
        lid_screw_holes_on_snap=on_snap,
        vent_pattern=vent_pattern,
        side_vents=True,
    )
    standoffs = [
        Standoff(-20.0, -15.0, 6.4, 3.1, "MH1"),
        Standoff(20.0, -15.0, 6.4, 3.1, "MH2"),
        Standoff(-20.0, 15.0, 6.4, 3.1, "MH3"),
        Standoff(20.0, 15.0, 6.4, 3.1, "MH4"),
    ]
    cutouts = [
        CaseCutout(CutoutKind.LED, "top", 0.0, 0.0, 3.0, 3.0, 0.0, "D1"),
        CaseCutout(CutoutKind.PORT, "left", 0.0, 0.0, 9.0, 4.5, 0.0, "USB"),
    ]
    files = export_case_via_freecad(
        params,
        standoffs,
        cutouts,
        tmp_path,
        export_step=True,
        export_stl=True,
        export_3mf_file=True,
        export_obj_file=True,
    )
    for required in (
        "pcb_case_bottom.step",
        "pcb_case_lid.step",
        "pcb_case_assembly.step",
        "pcb_case_bottom.stl",
        "pcb_case_lid.stl",
        "pcb_case_assembly.3mf",
        "pcb_case_assembly.obj",
    ):
        assert required in files
        assert (tmp_path / required).stat().st_size > 200

    # Inspect the REAL exported .step solids inside FreeCAD to mathematically verify:
    # - solid validity & positive volume
    # - round screw holes (GeomAbs_Circle)
    # - true conical countersink (GeomAbs_Cone) OR counterbore outer circle
    # - no bosses hanging down on screw-together lid
    head_d, _ = screw_head_dims(3.1)
    fc_cmd = find_freecad_cmd()
    assert fc_cmd is not None
    tray_step = str(tmp_path / "pcb_case_bottom.step")
    lid_step = str(tmp_path / "pcb_case_lid.step")
    expected_top_z = params.floor_mm + params.standoff_height_mm + params.inner_height_mm
    check_script = f"""
import Part
tray = Part.read({tray_step!r})
lid = Part.read({lid_step!r})
assert tray.isValid() and tray.Volume > 1000
assert lid.isValid() and lid.Volume > 500
assert abs(tray.BoundBox.ZMax - {expected_top_z}) < 0.05, tray.BoundBox.ZMax
if {lid_style is LidStyle.SCREW_TOGETHER!r}:
    assert abs(lid.BoundBox.ZMax - {params.lid_thickness_mm}) < 0.05, lid.BoundBox.ZMax

circles = []
for e in lid.Edges:
    if hasattr(e.Curve, "Radius") and e.Curve.__class__.__name__ == "Circle":
        circles.append((round(e.Curve.Radius * 2, 2), round(e.Curve.Center.z, 2)))
has_inner_screw = any(abs(d - 3.1) < 0.15 for d, _ in circles)
assert has_inner_screw, f"Missing 3.1mm round screw hole circles: {{circles[:15]}}"

if {screw_head is ScrewHeadStyle.COUNTERSUNK!r}:
    cones = [f for f in lid.Faces if f.Surface.__class__.__name__ == "Cone"]
    assert len(cones) >= 4, f"Expected >=4 conical countersink faces, got {{len(cones)}}"
    has_outer_head = any(abs(d - {head_d}) < 0.25 and abs(z - 0.0) < 0.1 for d, z in circles)
    assert has_outer_head, f"Missing outer countersink circle {head_d}mm at Z=0: {{circles[:15]}}"
elif {screw_head is ScrewHeadStyle.COUNTERBORED!r}:
    has_cbore = any(abs(d - {head_d}) < 0.25 and abs(z - 0.0) < 0.1 for d, z in circles)
    assert has_cbore, f"Missing counterbore circle {head_d}mm at Z=0: {{circles[:15]}}"

if {vent_pattern is VentPattern.ROUND_GRID!r}:
    vent_circles = [d for d, _ in circles if 2.8 <= d <= 3.2]
    assert len(vent_circles) >= 4, f"Expected round vent circles, got {{vent_circles}}"

print("BREP_VERIFY_OK")
"""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(check_script)
        sp = Path(tmp.name)
    try:
        proc = subprocess.run([str(fc_cmd), str(sp)], capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0 and "BREP_VERIFY_OK" in proc.stdout, (
            proc.stdout + "\n" + proc.stderr
        )
    finally:
        sp.unlink(missing_ok=True)
