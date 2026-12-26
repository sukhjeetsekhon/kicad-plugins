"""Shared pytest fixtures for KiCad Toolkit tests."""

from __future__ import annotations

import pytest

from kicad_toolkit.core.models import BoundingBox, ItemSnapshot, Vec2
from kicad_toolkit.core.units import Unit, to_nm


def make_item(
    item_id: str,
    ref: str,
    x_mm: float,
    y_mm: float,
    w_mm: float = 2.0,
    h_mm: float = 1.0,
    angle_deg: float = 0.0,
    origin_offset_x_mm: float = 0.0,
    origin_offset_y_mm: float = 0.0,
) -> ItemSnapshot:
    """Create a footprint snapshot using mm inputs for readability."""
    cx = to_nm(x_mm, Unit.MM)
    cy = to_nm(y_mm, Unit.MM)
    hw = round(to_nm(w_mm, Unit.MM) / 2)
    hh = round(to_nm(h_mm, Unit.MM) / 2)
    pos = Vec2(
        cx + to_nm(origin_offset_x_mm, Unit.MM),
        cy + to_nm(origin_offset_y_mm, Unit.MM),
    )
    bbox = BoundingBox(min_x=cx - hw, min_y=cy - hh, max_x=cx + hw, max_y=cy + hh)
    return ItemSnapshot(
        item_id=item_id,
        reference=ref,
        position=pos,
        orientation_deg=angle_deg,
        bbox=bbox,
    )


@pytest.fixture
def three_leds() -> list[ItemSnapshot]:
    """Three identical LEDs placed loosely in a row with different Y offsets."""
    return [
        make_item("1", "D1", x_mm=10.0, y_mm=20.0, w_mm=2.0, h_mm=1.0, angle_deg=0.0),
        make_item("2", "D2", x_mm=16.0, y_mm=24.0, w_mm=2.0, h_mm=1.0, angle_deg=0.0),
        make_item("3", "D3", x_mm=25.0, y_mm=18.0, w_mm=2.0, h_mm=1.0, angle_deg=0.0),
    ]
