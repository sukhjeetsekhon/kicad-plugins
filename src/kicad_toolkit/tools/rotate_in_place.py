"""Tool 2: Rotate In-Place for multiple selected footprints/symbols.

Rotates each selected item around its **own** pivot (either its bounding-box
center or its origin/anchor) without changing the group's order or positions.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from enum import Enum

from ..core.models import ItemSnapshot, ItemTransform, Vec2


class PivotMode(str, Enum):
    """Point around which each individual item rotates."""

    BBOX_CENTER = "bbox_center"  # Visual center of the footprint
    ORIGIN = "origin"  # Footprint origin (anchor / Pin 1)


class AngleMode(str, Enum):
    """Whether the input angle is relative to current orientation or absolute."""

    RELATIVE = "relative"
    ABSOLUTE = "absolute"


def normalize_angle_deg(angle: float) -> float:
    """Normalize an angle in degrees into [0.0, 360.0)."""
    norm = angle % 360.0
    if math.isclose(norm, 360.0, abs_tol=1e-9) or math.isclose(norm, 0.0, abs_tol=1e-9):
        return 0.0
    return norm


def _rotate_vector_kicad_ccw(dx: int, dy: int, delta_deg: float) -> tuple[int, int]:
    """Rotate a 2D vector by `delta_deg` CCW in KiCad's Y-down coordinate system.

    In KiCad PCB space (+X right, +Y down), CCW rotation is:
        x' =  x * cos(theta) + y * sin(theta)
        y' = -x * sin(theta) + y * cos(theta)
    """
    rad = math.radians(delta_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    new_dx = dx * cos_a + dy * sin_a
    new_dy = -dx * sin_a + dy * cos_a
    return round(new_dx), round(new_dy)


def compute_rotate_in_place(
    items: Sequence[ItemSnapshot],
    angle_deg: float,
    pivot_mode: PivotMode = PivotMode.BBOX_CENTER,
    angle_mode: AngleMode = AngleMode.RELATIVE,
) -> list[ItemTransform]:
    """Compute in-place rotation transforms for every item in `items`."""
    transforms: list[ItemTransform] = []
    for item in items:
        if angle_mode is AngleMode.RELATIVE:
            delta_deg = angle_deg
            new_angle = normalize_angle_deg(item.orientation_deg + angle_deg)
        else:
            new_angle = normalize_angle_deg(angle_deg)
            delta_deg = new_angle - normalize_angle_deg(item.orientation_deg)

        if pivot_mode is PivotMode.ORIGIN:
            new_pos = item.position
        else:
            pivot = item.bbox.center
            offset = item.position - pivot
            rot_x, rot_y = _rotate_vector_kicad_ccw(offset.x, offset.y, delta_deg)
            new_pos = Vec2(pivot.x + rot_x, pivot.y + rot_y)

        transforms.append(
            ItemTransform(
                item_id=item.item_id,
                new_position=new_pos,
                new_orientation_deg=new_angle,
            )
        )
    return transforms
