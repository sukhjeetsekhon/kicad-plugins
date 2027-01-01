"""Unit tests for Tool 14: Parametric PCB Case Generator & Mesh Exporters."""

from __future__ import annotations

import struct
import zipfile
from pathlib import Path

from kicad_toolkit.core.mesh_export import export_3mf, export_binary_stl, export_obj
from kicad_toolkit.core.models import BoundingBox, Footprint3DInfo
from kicad_toolkit.tools.case_generator import (
    CaseParams,
    CutoutKind,
    LidStyle,
    VentPattern,
    auto_detect_case_features,
    build_case_meshes,
    generate_openscad_script,
    generate_vent_holes,
)


def _fp(
    item_id: str,
    ref: str,
    fp_name: str,
    cx_mm: float,
    cy_mm: float,
    w_mm: float,
    h_mm: float,
    *,
    value: str = "",
) -> Footprint3DInfo:
    cx = int(cx_mm * 1_000_000)
    cy = int(cy_mm * 1_000_000)
    hw = int((w_mm / 2.0) * 1_000_000)
    hh = int((h_mm / 2.0) * 1_000_000)
    return Footprint3DInfo(
        item_id=item_id,
        reference=ref,
        value=value,
        lcsc="",
        footprint_name=fp_name,
        description="",
        bbox=BoundingBox(cx - hw, cy - hh, cx + hw, cy + hh),
    )


def test_auto_detect_case_features() -> None:
    edge = BoundingBox(0, 0, 50_000_000, 40_000_000)
    fps = [
        _fp("1", "MH1", "MountingHole:MountingHole_3.2mm_M3", 3.5, 3.5, 6.0, 6.0),
        _fp("2", "J1", "Connector_PinHeader_2.54mm:PinHeader_1x06", 25.0, 10.0, 15.0, 2.5),
        _fp("3", "U2", "Connector_USB:USB_C_Receptacle", 2.0, 20.0, 8.0, 9.0),
        _fp("4", "J2", "TerminalBlock_Phoenix:MKDS_1.5-2", 47.0, 20.0, 10.0, 8.0),
    ]
    silk = [("PWR 5V", BoundingBox(20_000_000, 30_000_000, 30_000_000, 33_000_000))]
    bw, bh, standoffs, cutouts = auto_detect_case_features(fps, edge, silk)
    assert bw == 50.0
    assert bh == 40.0
    assert len(standoffs) == 1
    assert standoffs[0].hole_dia_mm == 3.1

    kinds = {c.kind for c in cutouts}
    assert CutoutKind.HEADER in kinds
    assert CutoutKind.PORT in kinds
    assert CutoutKind.TERMINAL in kinds
    assert CutoutKind.SILKSCREEN in kinds
    # Silkscreen windows are opt-in (disabled by default)
    silk_cutout = next(c for c in cutouts if c.kind is CutoutKind.SILKSCREEN)
    assert silk_cutout.enabled is False


def test_vent_patterns_respect_blocked_regions() -> None:
    blocked = [(-10.0, -5.0, 10.0, 5.0)]
    for pat in (VentPattern.SLOTS, VentPattern.ROUND_GRID, VentPattern.HEX_GRID):
        holes = generate_vent_holes(pat, 50.0, 40.0, blocked)
        assert len(holes) > 0
        for hx0, hy0, hx1, hy1 in holes:
            overlaps = hx0 < 10.0 and hx1 > -10.0 and hy0 < 5.0 and hy1 > -5.0
            assert not overlaps
    assert generate_vent_holes(VentPattern.NONE, 50.0, 40.0, blocked) == []


def test_build_case_meshes_and_exporters(tmp_path: Path) -> None:
    edge = BoundingBox(0, 0, 50_000_000, 40_000_000)
    fps = [
        _fp("1", "MH1", "MountingHole:MountingHole_3.2mm_M3", 4.0, 4.0, 6.0, 6.0),
        _fp("2", "J1", "Connector_PinHeader:PinHeader_1x04", 25.0, 12.0, 10.0, 2.5),
        _fp("3", "U1", "Connector_USB:USB_C", 2.0, 20.0, 8.0, 9.0),
    ]
    bw, bh, standoffs, cutouts = auto_detect_case_features(fps, edge)
    params = CaseParams(
        board_w_mm=bw,
        board_h_mm=bh,
        lid_style=LidStyle.SNAP_FIT,
        vent_pattern=VentPattern.SLOTS,
        side_vents=True,
    )
    bottom, lid = build_case_meshes(params, standoffs, cutouts)
    assert len(bottom[1]) > 0 and len(bottom[2]) > 0
    assert len(lid[1]) > 0 and len(lid[2]) > 0

    stl_path = export_binary_stl(tmp_path / "bottom.stl", bottom[1], bottom[2])
    raw = stl_path.read_bytes()
    tri_count = struct.unpack("<I", raw[80:84])[0]
    assert tri_count == len(bottom[2])
    assert len(raw) == 84 + 50 * tri_count

    obj_path = export_obj(tmp_path / "case.obj", [bottom, lid])
    obj_text = obj_path.read_text(encoding="utf-8")
    assert "o case_bottom" in obj_text and "o case_lid" in obj_text

    mf_path = export_3mf(tmp_path / "case.3mf", [bottom, lid])
    with zipfile.ZipFile(mf_path, "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "_rels/.rels" in names
        assert "3D/3dmodel.model" in names
        model_xml = zf.read("3D/3dmodel.model").decode("utf-8")
        assert 'unit="millimeter"' in model_xml
        assert 'name="case_bottom"' in model_xml

    scad = generate_openscad_script(params, standoffs, cutouts)
    assert "module bottom_tray()" in scad
    assert "module top_lid()" in scad


def test_freecad_script_includes_fillets_chamfers_and_snap_fit(tmp_path: Path) -> None:
    from kicad_toolkit.core.freecad_case_export import build_freecad_script

    edge = BoundingBox(0, 0, 50_000_000, 40_000_000)
    fps = [_fp("1", "MH1", "MountingHole:MountingHole_3.2mm_M3", 4.0, 4.0, 6.0, 6.0)]
    bw, bh, standoffs, cutouts = auto_detect_case_features(fps, edge)
    params = CaseParams(board_w_mm=bw, board_h_mm=bh, lid_style=LidStyle.SNAP_FIT)
    script = build_freecad_script(params, standoffs, cutouts, tmp_path)
    assert "makeFillet" in script
    assert "makeChamfer" in script
    assert "snap_fit" in script
    assert "cut_internal_thread" in script
    assert "makeHelix" in script
    assert "makeCone" in script
    assert "pcb_case_assembly.step" in script


def test_led_detection_standoff_vent_avoidance_and_zone() -> None:
    from kicad_toolkit.tools.case_generator import (
        extract_footprint_outlines,
        thread_spec_for_hole,
    )

    edge = BoundingBox(0, 0, 50_000_000, 40_000_000)
    fps = [
        _fp("1", "MH1", "MountingHole:MountingHole_3.2mm_M3", 5.0, 5.0, 6.0, 6.0),
        _fp("2", "D1", "LED_SMD:LED_0603_1608Metric", 25.0, 20.0, 1.6, 0.8, value="LED"),
        _fp("3", "U1", "Package_SO:SOIC-8", 35.0, 20.0, 5.0, 5.0),
    ]
    bw, bh, standoffs, cutouts = auto_detect_case_features(fps, edge)
    assert any(c.kind is CutoutKind.LED and c.enabled for c in cutouts)
    assert len(extract_footprint_outlines(fps, edge)) == 3

    label, major, pitch, pilot = thread_spec_for_hole(standoffs[0].hole_dia_mm)
    assert label == "M3" and major > pilot and pitch > 0

    # Vents must avoid BOTH standoffs AND custom zone limits
    holes = generate_vent_holes(
        VentPattern.ROUND_GRID,
        bw,
        bh,
        [],
        standoffs=standoffs,
        zone_x=-10.0,
        zone_y=0.0,
        zone_w=18.0,
        zone_h=20.0,
    )
    assert len(holes) > 0
    for hx0, hy0, hx1, hy1 in holes:
        assert hx0 >= -19.1 and hx1 <= -0.9
        # Must not intersect MH1 at (-20, +15)
        st = standoffs[0]
        r = st.outer_dia_mm / 2.0
        hit_x = hx0 < st.x_mm + r and hx1 > st.x_mm - r
        hit_y = hy0 < st.y_mm + r and hy1 > st.y_mm - r
        assert not (hit_x and hit_y)
