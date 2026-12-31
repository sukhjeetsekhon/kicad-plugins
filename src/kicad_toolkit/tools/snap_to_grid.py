"""Tool 10: Snap to Grid for PCB footprints."""

from __future__ import annotations

from collections.abc import Sequence

from ..core.models import ItemSnapshot, ItemTransform, Vec2
from .align_distribute import ReferenceMode


def _snap_value(value_nm: int, grid_nm: int, offset_nm: int = 0) -> int:
    return round((value_nm - offset_nm) / grid_nm) * grid_nm + offset_nm


def compute_snap_to_grid(
    items: Sequence[ItemSnapshot],
    grid_nm: int,
    *,
    ref_mode: ReferenceMode = ReferenceMode.ORIGIN,
    offset_x_nm: int = 0,
    offset_y_nm: int = 0,
) -> list[ItemTransform]:
    """Snap each item's origin (or bbox center) to the nearest `grid_nm` multiple."""
    if not items or grid_nm <= 0:
        return []

    transforms: list[ItemTransform] = []
    for item in items:
        ref_pt = item.position if ref_mode is ReferenceMode.ORIGIN else item.bbox.center
        snapped_x = _snap_value(ref_pt.x, grid_nm, offset_x_nm)
        snapped_y = _snap_value(ref_pt.y, grid_nm, offset_y_nm)
        dx = snapped_x - ref_pt.x
        dy = snapped_y - ref_pt.y
        transforms.append(
            ItemTransform(
                item_id=item.item_id,
                new_position=Vec2(item.position.x + dx, item.position.y + dy),
                new_orientation_deg=item.orientation_deg,
            )
        )
    return transforms
