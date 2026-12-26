"""Unit tests for core geometry models and unit conversions."""

from __future__ import annotations

import pytest

from kicad_toolkit.core.models import BoundingBox, Vec2
from kicad_toolkit.core.units import Unit, from_nm, to_nm


def test_vec2_arithmetic() -> None:
    a = Vec2(10, 20)
    b = Vec2(-3, 5)
    assert a + b == Vec2(7, 25)
    assert a - b == Vec2(13, 15)


def test_bounding_box_metrics() -> None:
    bb = BoundingBox(min_x=100, min_y=200, max_x=500, max_y=400)
    assert bb.width == 400
    assert bb.height == 200
    assert bb.center == Vec2(300, 300)


@pytest.mark.parametrize(
    ("value", "unit", "expected_nm"),
    [
        (1.0, Unit.MM, 1_000_000),
        (2.54, Unit.MM, 2_540_000),
        (100.0, Unit.MIL, 2_540_000),
        (1.0, Unit.IN, 25_400_000),
    ],
)
def test_unit_roundtrip(value: float, unit: Unit, expected_nm: int) -> None:
    nm = to_nm(value, unit)
    assert nm == expected_nm
    assert from_nm(nm, unit) == pytest.approx(value)
