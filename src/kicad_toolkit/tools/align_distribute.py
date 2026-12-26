"""Tool 1: Align & Distribute selected footprints/symbols.

Supports:
- Horizontal alignment (align Y coordinates so items share a row)
- Vertical alignment (align X coordinates so items share a column)
- Even distribution/spacing along X or Y with a specified gap or pitch
- Anchor selection: START (left/top), CENTER (group center), END (right/bottom)
- Reference mode: BBOX (bounding-box edge-to-edge) or ORIGIN (center/origin-to-origin)
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import Enum

from ..core.models import Anchor, ItemSnapshot, ItemTransform, Vec2


class Axis(str, Enum):
    """Primary axis for an alignment or distribution operation."""

    HORIZONTAL = "horizontal"  # Left <-> Right (X axis)
    VERTICAL = "vertical"  # Top <-> Bottom (Y axis)


class ReferenceMode(str, Enum):
    """How item bounds and positions are measured."""

    BBOX = "bbox"  # Bounding box center for align, edge-to-edge gap for distribute
    ORIGIN = "origin"  # Footprint origin for align, origin-to-origin pitch for distribute


def _item_span(item: ItemSnapshot, axis: Axis, ref_mode: ReferenceMode) -> tuple[int, int]:
    """Return (start, end) along `axis` in nanometers."""
    if ref_mode is ReferenceMode.ORIGIN:
        coord = item.position.x if axis is Axis.HORIZONTAL else item.position.y
        return coord, coord
    if axis is Axis.HORIZONTAL:
        return item.bbox.min_x, item.bbox.max_x
    return item.bbox.min_y, item.bbox.max_y


def _item_center(item: ItemSnapshot, axis: Axis, ref_mode: ReferenceMode) -> int:
    start, end = _item_span(item, axis, ref_mode)
    return round((start + end) / 2)


def _align_target(
    items: Sequence[ItemSnapshot],
    axis: Axis,
    anchor: Anchor,
    ref_mode: ReferenceMode,
) -> int:
    """Compute the fixed coordinate on the perpendicular axis for alignment."""
    spans = [_item_span(item, axis, ref_mode) for item in items]
    if anchor is Anchor.START:
        return min(s for s, _ in spans)
    if anchor is Anchor.END:
        return max(e for _, e in spans)
    # Anchor.CENTER: midpoint of the entire selection envelope
    env_min = min(s for s, _ in spans)
    env_max = max(e for _, e in spans)
    return round((env_min + env_max) / 2)


def compute_align(
    items: Sequence[ItemSnapshot],
    axis: Axis,
    anchor: Anchor = Anchor.CENTER,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
) -> list[ItemTransform]:
    """Align items along `axis`.

    - `Axis.HORIZONTAL` puts all items on the same horizontal row (modifies Y).
    - `Axis.VERTICAL` puts all items in the same vertical column (modifies X).
    """
    if len(items) < 2:
        return [
            ItemTransform(i.item_id, i.position, i.orientation_deg)
            for i in items
        ]

    # Horizontal alignment modifies Y; vertical alignment modifies X.
    move_axis = Axis.VERTICAL if axis is Axis.HORIZONTAL else Axis.HORIZONTAL
    target = _align_target(items, move_axis, anchor, ref_mode)

    transforms: list[ItemTransform] = []
    for item in items:
        start, end = _item_span(item, move_axis, ref_mode)
        if anchor is Anchor.START:
            delta = target - start
        elif anchor is Anchor.END:
            delta = target - end
        else:
            delta = target - round((start + end) / 2)

        new_pos = (
            Vec2(item.position.x + delta, item.position.y)
            if move_axis is Axis.HORIZONTAL
            else Vec2(item.position.x, item.position.y + delta)
        )
        transforms.append(
            ItemTransform(
                item_id=item.item_id,
                new_position=new_pos,
                new_orientation_deg=item.orientation_deg,
            )
        )
    return transforms


def compute_distribute(
    items: Sequence[ItemSnapshot],
    axis: Axis,
    spacing_nm: int,
    anchor: Anchor = Anchor.CENTER,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
) -> list[ItemTransform]:
    """Evenly space items along `axis`, preserving their current order.

    - In `ReferenceMode.BBOX`, `spacing_nm` is the **edge-to-edge gap** between
      consecutive bounding boxes.
    - In `ReferenceMode.ORIGIN`, `spacing_nm` is the **origin-to-origin pitch**
      between consecutive footprint origins.
    """
    if len(items) < 2:
        return [
            ItemTransform(i.item_id, i.position, i.orientation_deg)
            for i in items
        ]

    # Sort deterministically by current center along the axis, breaking ties by reference.
    ordered = sorted(
        items,
        key=lambda i: (_item_center(i, axis, ref_mode), i.reference, i.item_id),
    )

    spans = [_item_span(item, axis, ref_mode) for item in ordered]
    orig_env_min = min(s for s, _ in spans)
    orig_env_max = max(e for _, e in spans)
    orig_env_center = (orig_env_min + orig_env_max) / 2.0

    # Place items relative to cursor = 0 first.
    sizes = [e - s for s, e in spans]
    rel_starts: list[int] = []
    cursor = 0
    for idx, size in enumerate(sizes):
        rel_starts.append(cursor)
        if idx < len(sizes) - 1:
            cursor += size + spacing_nm
    total_span = (rel_starts[-1] + sizes[-1]) - rel_starts[0]

    if anchor is Anchor.START:
        base = orig_env_min
    elif anchor is Anchor.END:
        base = orig_env_max - total_span
    else:
        base = round(orig_env_center - total_span / 2.0)

    by_id: dict[str, ItemTransform] = {}
    for item, (orig_start, _), rel_start in zip(ordered, spans, rel_starts, strict=True):
        target_start = base + rel_start
        delta = target_start - orig_start
        new_pos = (
            Vec2(item.position.x + delta, item.position.y)
            if axis is Axis.HORIZONTAL
            else Vec2(item.position.x, item.position.y + delta)
        )
        by_id[item.item_id] = ItemTransform(
            item_id=item.item_id,
            new_position=new_pos,
            new_orientation_deg=item.orientation_deg,
        )

    # Return in the caller's original order.
    return [by_id[item.item_id] for item in items]


def compute_align_and_distribute(
    items: Sequence[ItemSnapshot],
    axis: Axis,
    spacing_nm: int,
    anchor: Anchor = Anchor.CENTER,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
) -> list[ItemTransform]:
    """Align items on the perpendicular axis AND evenly space them along `axis`."""
    aligned = compute_align(items, axis=axis, anchor=anchor, ref_mode=ref_mode)
    # Apply aligned deltas to temporary snapshots before distributing along `axis`.
    shifted_snapshots: list[ItemSnapshot] = []
    for item, tr in zip(items, aligned, strict=True):
        dx = tr.new_position.x - item.position.x
        dy = tr.new_position.y - item.position.y
        from ..core.models import BoundingBox

        shifted_bbox = BoundingBox(
            min_x=item.bbox.min_x + dx,
            min_y=item.bbox.min_y + dy,
            max_x=item.bbox.max_x + dx,
            max_y=item.bbox.max_y + dy,
        )
        shifted_snapshots.append(
            ItemSnapshot(
                item_id=item.item_id,
                reference=item.reference,
                position=tr.new_position,
                orientation_deg=tr.new_orientation_deg,
                bbox=shifted_bbox,
            )
        )
    return compute_distribute(
        shifted_snapshots,
        axis=axis,
        spacing_nm=spacing_nm,
        anchor=anchor,
        ref_mode=ref_mode,
    )
