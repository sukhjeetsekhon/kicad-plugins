"""Unit tests for Tool 2: Rotate In-Place."""

from __future__ import annotations

import pytest

from kicad_toolkit.core.units import Unit, from_nm
from kicad_toolkit.tools.rotate_in_place import (
    AngleMode,
    PivotMode,
    compute_rotate_in_place,
    normalize_angle_deg,
)

from conftest import make_item


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0.0, 0.0),
        (360.0, 0.0),
        (-90.0, 270.0),
        (450.0, 90.0),
        (180.0, 180.0),
    ],
)
def test_normalize_angle(raw: float, expected: float) -> None:
    assert normalize_angle_deg(raw) == pytest.approx(expected)


def test_rotate_multiple_leds_relative_origin(three_leds) -> None:
    res = compute_rotate_in_place(
        three_leds, angle_deg=180.0, pivot_mode=PivotMode.ORIGIN, angle_mode=AngleMode.RELATIVE
    )
    for orig, tr in zip(three_leds, res, strict=True):
        assert tr.new_position == orig.position
        assert tr.new_orientation_deg == pytest.approx(180.0)


def test_rotate_asymmetric_footprint_bbox_center_ccw_90() -> None:
    # Bbox center is at (10, 20), origin (Pin 1) is offset by (+2, 0) -> (12, 20)
    # Rotating +90 deg CCW in KiCad Y-down space moves (+2, 0) to (0, -2) -> (10, 18)
    item = make_item(
        "1",
        "J1",
        x_mm=10.0,
        y_mm=20.0,
        w_mm=6.0,
        h_mm=2.0,
        angle_deg=0.0,
        origin_offset_x_mm=2.0,
        origin_offset_y_mm=0.0,
    )
    res = compute_rotate_in_place(
        [item], angle_deg=90.0, pivot_mode=PivotMode.BBOX_CENTER, angle_mode=AngleMode.RELATIVE
    )
    tr = res[0]
    assert tr.new_orientation_deg == pytest.approx(90.0)
    assert from_nm(tr.new_position.x, Unit.MM) == pytest.approx(10.0)
    assert from_nm(tr.new_position.y, Unit.MM) == pytest.approx(18.0)


def test_rotate_absolute_mode() -> None:
    items = [
        make_item("1", "D1", x_mm=0.0, y_mm=0.0, angle_deg=45.0),
        make_item("2", "D2", x_mm=10.0, y_mm=0.0, angle_deg=180.0),
    ]
    res = compute_rotate_in_place(
        items, angle_deg=90.0, pivot_mode=PivotMode.ORIGIN, angle_mode=AngleMode.ABSOLUTE
    )
    assert [t.new_orientation_deg for t in res] == [90.0, 90.0]
