"""Unit tests for Tool 11: Place By Schematic."""

from __future__ import annotations

import pytest

from conftest import make_item
from kicad_toolkit.core.units import Unit, from_nm
from kicad_toolkit.tools.place_by_sch import (
    compute_place_by_schematic,
    parse_schematic_symbols,
)

_ROOT_SCH = """(kicad_sch (version 20231120)
  (symbol (lib_id "Device:R") (at 100 50 0)
    (property "Reference" "R1" (at 100 48 0))
  )
  (symbol (lib_id "Device:R") (at 120 50 90)
    (property "Reference" "R2" (at 120 48 0))
  )
  (symbol (lib_id "power:GND") (at 100 70 0)
    (property "Reference" "#PWR01" (at 100 72 0))
  )
  (sheet (at 150 50) (size 20 20)
    (property "Sheetfile" "sub.kicad_sch" (at 150 72 0))
  )
)
"""

_SUB_SCH = """(kicad_sch (version 20231120)
  (symbol (lib_id "Device:C") (at 10 20 180)
    (property "Reference" "C1" (at 10 18 0))
  )
)
"""


def test_parse_schematic_and_subsheets(tmp_path) -> None:
    root = tmp_path / "root.kicad_sch"
    sub = tmp_path / "sub.kicad_sch"
    root.write_text(_ROOT_SCH, encoding="utf-8")
    sub.write_text(_SUB_SCH, encoding="utf-8")

    # Root only skips #PWR01 and does not pull C1.
    root_syms = parse_schematic_symbols(root, include_subsheets=False)
    assert [s.reference for s in root_syms] == ["R1", "R2"]

    # With sub-sheets, C1 is included and shifted right of root's span (20 + 20 = 40mm).
    all_syms = parse_schematic_symbols(root, include_subsheets=True, sheet_gap_mm=20.0)
    by_ref = {s.reference: s for s in all_syms}
    assert set(by_ref) == {"R1", "R2", "C1"}
    assert by_ref["R1"].x_mm == pytest.approx(0.0)
    assert by_ref["R2"].x_mm == pytest.approx(20.0)
    assert by_ref["C1"].x_mm == pytest.approx(40.0)


def test_compute_place_by_schematic_scale_and_rotation(tmp_path) -> None:
    root = tmp_path / "root.kicad_sch"
    root.write_text(_ROOT_SCH, encoding="utf-8")
    syms = parse_schematic_symbols(root, include_subsheets=False)

    items = [
        make_item("1", "R1", x_mm=50.0, y_mm=50.0, angle_deg=0.0),
        make_item("2", "R2", x_mm=50.0, y_mm=50.0, angle_deg=0.0),
    ]
    res = compute_place_by_schematic(items, syms, scale=0.5, sync_rotation=True)
    by_id = {t.item_id: t for t in res}
    # Root dx between R1 and R2 is 20mm; at 0.5x scale -> 10mm centered around 50mm => [45, 55]
    assert from_nm(by_id["1"].new_position.x, Unit.MM) == pytest.approx(45.0)
    assert from_nm(by_id["2"].new_position.x, Unit.MM) == pytest.approx(55.0)
    assert by_id["1"].new_orientation_deg == pytest.approx(0.0)
    assert by_id["2"].new_orientation_deg == pytest.approx(90.0)
