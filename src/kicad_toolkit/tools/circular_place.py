"""Tool 6: Circular / Radial Placement for footprints."""

from __future__ import annotations

import math
from collections.abc import Sequence
from enum import Enum

from ..core.models import ItemSnapshot, ItemTransform, Vec2
from .rotate_in_place import normalize_angle_deg


class RadialRotateMode(str, Enum):
    """How each footprint is oriented around the circle/arc."""

    KEEP = "keep"
    OUTWARD = "outward"  # Top faces away from center
    INWARD = "inward"  # Top faces toward center
    TANGENT = "tangent"  # Tangent along arc direction


def compute_circular_placement(
    items: Sequence[ItemSnapshot],
    radius_nm: int,
    *,
    start_angle_deg: float = 0.0,
    sweep_angle_deg: float = 360.0,
    rotate_mode: RadialRotateMode = RadialRotateMode.OUTWARD,
    center_override: Vec2 | None = None,
    sort_by_ref: bool = True,
) -> list[ItemTransform]:
    """Arrange `items` evenly around a circle or arc in KiCad Y-down space."""
    if not items:
        return []

    ordered = (
        sorted(items, key=lambda i: (i.reference, i.item_id))
        if sort_by_ref
        else list(items)
    )
    if center_override is not None:
        center = center_override
    else:
        cx = round(sum(i.position.x for i in ordered) / len(ordered))
        cy = round(sum(i.position.y for i in ordered) / len(ordered))
        center = Vec2(cx, cy)

    count = len(ordered)
    is_full_circle = math.isclose(abs(sweep_angle_deg), 360.0, abs_tol=1e-6)
    step = (
        sweep_angle_deg / count
        if (is_full_circle or count == 1)
        else sweep_angle_deg / (count - 1)
    )

    transforms: list[ItemTransform] = []
    for idx, item in enumerate(ordered):
        theta_deg = start_angle_deg + idx * step
        theta_rad = math.radians(theta_deg)
        # KiCad Y-down: +90 deg points upward (-Y).
        nx = center.x + round(radius_nm * math.cos(theta_rad))
        ny = center.y - round(radius_nm * math.sin(theta_rad))

        if rotate_mode is RadialRotateMode.OUTWARD:
            new_angle = normalize_angle_deg(theta_deg)
        elif rotate_mode is RadialRotateMode.INWARD:
            new_angle = normalize_angle_deg(theta_deg + 180.0)
        elif rotate_mode is RadialRotateMode.TANGENT:
            new_angle = normalize_angle_deg(theta_deg + 90.0)
        else:
            new_angle = item.orientation_deg

        transforms.append(
            ItemTransform(
                item_id=item.item_id,
                new_position=Vec2(nx, ny),
                new_orientation_deg=new_angle,
            )
        )
    return transforms
