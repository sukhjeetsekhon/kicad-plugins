"""Unit tests for Tool 13: 3D Model Auto-Importer & Placeholder Generator."""

from __future__ import annotations

from pathlib import Path

from kicad_toolkit.core.easyeda_3d_client import (
    convert_easyeda_obj_to_vrml,
    extract_easyeda_3d_uuid,
)
from kicad_toolkit.core.models import BoundingBox, Footprint3DInfo
from kicad_toolkit.tools.models_3d import (
    ModelStatus,
    build_kicad_3dmodel_index,
    find_kicad_3dmodel_match,
    generate_vrml_box,
    group_footprints_for_3d,
    guess_package_profile,
    inspect_model_status,
    is_non_component_footprint,
)


def _fp(
    item_id: str,
    ref: str,
    *,
    lcsc: str = "",
    fp_name: str = "Resistor_SMD:R_0603_1608Metric",
    models: tuple[str, ...] = (),
    w_mm: float = 1.6,
    h_mm: float = 0.8,
) -> Footprint3DInfo:
    w_nm = int(w_mm * 1_000_000)
    h_nm = int(h_mm * 1_000_000)
    return Footprint3DInfo(
        item_id=item_id,
        reference=ref,
        value="10k",
        lcsc=lcsc,
        footprint_name=fp_name,
        description="",
        bbox=BoundingBox(0, 0, w_nm, h_nm),
        existing_models=models,
    )


def test_inspect_model_status_handles_missing_broken_and_present(tmp_path: Path) -> None:
    real = tmp_path / "part.step"
    real.write_text("ISO-10303-21;", encoding="utf-8")

    assert inspect_model_status(()) is ModelStatus.MISSING
    assert inspect_model_status((str(tmp_path / "nope.step"),)) is ModelStatus.BROKEN
    assert (
        inspect_model_status((str(tmp_path / "nope.step"),), treat_broken_as_missing=False)
        is ModelStatus.PRESENT
    )
    assert inspect_model_status((str(real),)) is ModelStatus.PRESENT


def test_group_footprints_deduplicates_by_lcsc(tmp_path: Path) -> None:
    real = tmp_path / "ok.wrl"
    real.write_text("#VRML V2.0 utf8\n", encoding="utf-8")

    fps = [
        _fp("1", "R1", lcsc="C25804"),
        _fp("2", "R2", lcsc="C25804"),
        _fp("3", "U1", lcsc="C12345", models=(str(real),)),
        _fp("4", "J1", lcsc="", fp_name="Connector_PinHeader:PinHeader_1x04"),
    ]
    groups = group_footprints_for_3d(fps)
    assert len(groups) == 3
    by_label = {g.label: g for g in groups}
    assert by_label["C25804"].references == ("R1", "R2")
    assert by_label["C25804"].status is ModelStatus.MISSING
    assert by_label["C12345"].status is ModelStatus.PRESENT
    assert groups[0].needs_fix is True


def test_guess_package_profile_and_vrml_box() -> None:
    h_res, _, _ = guess_package_profile("Resistor_SMD:R_0603_1608Metric")
    h_hdr, _, _ = guess_package_profile("Connector_PinHeader:PinHeader_1x04")
    h_ic, _, _ = guess_package_profile("Package_SO:SOIC-8")
    assert h_res < h_ic < h_hdr

    vrml = generate_vrml_box(2.54, 5.08, 2.54, rgb=(0.1, 0.2, 0.3))
    assert vrml.startswith("#VRML V2.0 utf8")
    assert "size 1.00000 2.00000 1.00000" in vrml
    assert "diffuseColor 0.100 0.200 0.300" in vrml


def test_kicad_library_index_prefers_step_over_wrl(tmp_path: Path) -> None:
    sub = tmp_path / "Resistor_SMD.3dshapes"
    sub.mkdir()
    wrl = sub / "R_0603_1608Metric.wrl"
    step = sub / "R_0603_1608Metric.step"
    wrl.write_text("#VRML", encoding="utf-8")
    step.write_text("ISO-10303-21;", encoding="utf-8")

    idx = build_kicad_3dmodel_index([tmp_path])
    match = find_kicad_3dmodel_match("Resistor_SMD:R_0603_1608Metric_HandSolder", idx)
    assert match == step


def test_easyeda_uuid_and_obj_to_vrml() -> None:
    payload = {
        "result": {
            "packageDetail": {
                "dataStr": {
                    "shape": [
                        'SVGNODE~{"attrs":{"uuid":"0123456789abcdef0123456789abcdef"}}',
                    ]
                }
            }
        }
    }
    assert extract_easyeda_3d_uuid(payload) == "0123456789abcdef0123456789abcdef"

    obj = "\n".join(
        [
            "newmtl body",
            "Kd 0.2 0.2 0.2",
            "endmtl",
            "v 0 0 0",
            "v 1 0 0",
            "v 0 1 0",
            "usemtl body",
            "f 1 2 3",
        ]
    )
    vrml = convert_easyeda_obj_to_vrml(obj)
    assert vrml is not None
    assert "IndexedFaceSet" in vrml
    assert "diffuseColor 0.200 0.200 0.200" in vrml


def test_non_component_footprints_are_skipped_by_default() -> None:
    assert is_non_component_footprint("MountingHole:MountingHole_3.2mm_M3", "MH1") is not None
    assert is_non_component_footprint("Fiducial:Fiducial_1mm", "FID1") is not None
    assert is_non_component_footprint("TestPoint:TestPoint_Pad", "TP1") is not None
    assert is_non_component_footprint("NetTie:NetTie-2", "NT1") is not None
    assert is_non_component_footprint("Resistor_SMD:R_0603_1608Metric", "R1") is None

    fps = [
        _fp("1", "MH1", fp_name="MountingHole:MountingHole_3.2mm_M3"),
        _fp("2", "TP1", fp_name="TestPoint:TestPoint_Pad"),
        _fp("3", "R1", lcsc="C25804"),
    ]
    groups = group_footprints_for_3d(fps)
    by_label = {g.label: g for g in groups}
    assert by_label["MountingHole:MountingHole_3.2mm_M3"].status is ModelStatus.SKIPPED
    assert by_label["MountingHole:MountingHole_3.2mm_M3"].needs_fix is False
    assert by_label["TestPoint:TestPoint_Pad"].status is ModelStatus.SKIPPED
    assert by_label["C25804"].status is ModelStatus.MISSING
