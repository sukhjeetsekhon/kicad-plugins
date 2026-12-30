"""Unit tests for Tool 6: Circular / Radial Placement."""

from __future__ import annotations

import pytest

from conftest import make_item
from kicad_toolkit.core.models import Vec2
from kicad_toolkit.core.units import Unit, from_nm, to_nm
from kicad_toolkit.tools.circular_place import RadialRotateMode, compute_circular_placement


def test_full_circle_four_items_outward() -> None:
    items = [make_item(str(i), f"D{i}", x_mm=0.0, y_mm=0.0) for i in range(1, 5)]
    res = compute_circular_placement(
        items,
        radius_nm=to_nm(10.0, Unit.MM),
        start_angle_deg=0.0,
        sweep_angle_deg=360.0,
        rotate_mode=RadialRotateMode.OUTWARD,
        center_override=Vec2(0, 0),
    )
    coords = [
        (from_nm(t.new_position.x, Unit.MM), from_nm(t.new_position.y, Unit.MM))
        for t in res
    ]
    assert coords[0] == pytest.approx((10.0, 0.0))
    assert coords[1] == pytest.approx((0.0, -10.0))  # 90 deg = up in KiCad Y-down
    assert coords[2] == pytest.approx((-10.0, 0.0))
    assert coords[3] == pytest.approx((0.0, 10.0))
    assert [t.new_orientation_deg for t in res] == pytest.approx([0.0, 90.0, 180.0, 270.0])


def test_partial_arc_three_items_inward() -> None:
    items = [make_item(str(i), f"LED{i}", x_mm=0.0, y_mm=0.0) for i in range(1, 4)]
    res = compute_circular_placement(
        items,
        radius_nm=to_nm(5.0, Unit.MM),
        start_angle_deg=0.0,
        sweep_angle_deg=180.0,
        rotate_mode=RadialRotateMode.INWARD,
        center_override=Vec2(0, 0),
    )
    assert [t.new_orientation_deg for t in res] == pytest.approx([180.0, 270.0, 0.0])
    assert from_nm(res[0].new_position.x, Unit.MM) == pytest.approx(5.0)
    assert from_nm(res[2].new_position.x, Unit.MM) == pytest.approx(-5.0)
