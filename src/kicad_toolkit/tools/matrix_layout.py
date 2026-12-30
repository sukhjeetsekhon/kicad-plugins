"""Tool 7: Matrix / Array Layout Visualizer & Generator."""

from __future__ import annotations

import math
from collections.abc import Sequence
from enum import Enum

from ..core.models import ItemSnapshot, ItemTransform, Vec2
from .rotate_in_place import normalize_angle_deg


class MatrixOrder(str, Enum):
    """Ordering pattern for placing components across the matrix."""

    ROW_MAJOR = "row_major"
    COL_MAJOR = "col_major"
    SERPENTINE_ROWS = "serpentine_rows"  # Zig-zag by row (LED strips/matrices)
    SERPENTINE_COLS = "serpentine_cols"  # Zig-zag by column


class StartCorner(str, Enum):
    """Starting corner of index 0 in the matrix."""

    TOP_LEFT = "tl"
    TOP_RIGHT = "tr"
    BOTTOM_LEFT = "bl"
    BOTTOM_RIGHT = "br"


class MatrixAnchor(str, Enum):
    """Which point of the original selection stays fixed."""

    CENTER = "center"
    TOP_LEFT = "top_left"


def auto_grid_dims(count: int) -> tuple[int, int]:
    """Choose a balanced near-square `(rows, cols)` for `count` items."""
    if count <= 0:
        return (1, 1)
    cols = math.ceil(math.sqrt(count))
    rows = math.ceil(count / cols)
    return (rows, cols)


def generate_slot_order(
    rows: int,
    cols: int,
    order: MatrixOrder = MatrixOrder.ROW_MAJOR,
    start_corner: StartCorner = StartCorner.TOP_LEFT,
) -> list[tuple[int, int]]:
    """Return ordered `(row, col)` coordinates in standard top-left visual indices."""
    if rows <= 0 or cols <= 0:
        return []

    raw: list[tuple[int, int]] = []
    if order in (MatrixOrder.ROW_MAJOR, MatrixOrder.SERPENTINE_ROWS):
        for r in range(rows):
            col_iter = (
                reversed(range(cols))
                if (order is MatrixOrder.SERPENTINE_ROWS and r % 2 == 1)
                else range(cols)
            )
            for c in col_iter:
                raw.append((r, c))
    else:
        for c in range(cols):
            row_iter = (
                reversed(range(rows))
                if (order is MatrixOrder.SERPENTINE_COLS and c % 2 == 1)
                else range(rows)
            )
            for r in row_iter:
                raw.append((r, c))

    flip_x = start_corner in (StartCorner.TOP_RIGHT, StartCorner.BOTTOM_RIGHT)
    flip_y = start_corner in (StartCorner.BOTTOM_LEFT, StartCorner.BOTTOM_RIGHT)
    return [
        (rows - 1 - r if flip_y else r, cols - 1 - c if flip_x else c)
        for r, c in raw
    ]


def compute_matrix_layout(
    items: Sequence[ItemSnapshot],
    rows: int,
    cols: int,
    pitch_x_nm: int,
    pitch_y_nm: int,
    *,
    order: MatrixOrder = MatrixOrder.ROW_MAJOR,
    start_corner: StartCorner = StartCorner.TOP_LEFT,
    anchor: MatrixAnchor = MatrixAnchor.CENTER,
    rotation_deg: float | None = None,
    sort_by_ref: bool = True,
) -> list[ItemTransform]:
    """Arrange `items` into a `rows x cols` matrix with exact pitch and ordering."""
    if not items:
        return []

    ordered = (
        sorted(items, key=lambda i: (i.reference, i.item_id))
        if sort_by_ref
        else list(items)
    )
    eff_rows = max(1, int(rows))
    eff_cols = max(1, int(cols))
    slots = generate_slot_order(eff_rows, eff_cols, order=order, start_corner=start_corner)
    while len(slots) < len(ordered):
        eff_rows += 1
        slots = generate_slot_order(eff_rows, eff_cols, order=order, start_corner=start_corner)

    total_w = (eff_cols - 1) * pitch_x_nm
    total_h = (eff_rows - 1) * pitch_y_nm

    if anchor is MatrixAnchor.TOP_LEFT:
        origin_x = min(i.position.x for i in ordered)
        origin_y = min(i.position.y for i in ordered)
    else:
        cx = round(sum(i.position.x for i in ordered) / len(ordered))
        cy = round(sum(i.position.y for i in ordered) / len(ordered))
        origin_x = round(cx - total_w / 2.0)
        origin_y = round(cy - total_h / 2.0)

    transforms: list[ItemTransform] = []
    for item, (r, c) in zip(ordered, slots, strict=False):
        nx = origin_x + c * pitch_x_nm
        ny = origin_y + r * pitch_y_nm
        angle = (
            normalize_angle_deg(rotation_deg)
            if rotation_deg is not None
            else item.orientation_deg
        )
        transforms.append(
            ItemTransform(
                item_id=item.item_id,
                new_position=Vec2(nx, ny),
                new_orientation_deg=angle,
            )
        )
    return transforms
