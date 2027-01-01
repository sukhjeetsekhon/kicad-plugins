"""Tool 1: Align & Distribute selected footprints/symbols.

Supports:
- Horizontal alignment (align Y coordinates so items share a row)
- Vertical alignment (align X coordinates so items share a column)
- Even distribution/spacing along X or Y with a specified gap or pitch
- Anchor selection: START (left/top), CENTER (group center), END (right/bottom)
- Reference mode: BBOX (bounding-box edge-to-edge) or ORIGIN (center/origin-to-origin)
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from enum import Enum

from ..core.models import Anchor, ItemSnapshot, ItemTransform, Vec2


def _snap_nearest(value: int, grid_nm: int) -> int:
    return round(value / grid_nm) * grid_nm


def _ceil_grid(value: int, grid_nm: int) -> int:
    return math.ceil(value / grid_nm) * grid_nm


def _floor_grid(value: int, grid_nm: int) -> int:
    return math.floor(value / grid_nm) * grid_nm


class PairMode(str, Enum):
    """How items from Group A and Group B are paired together."""

    SPATIAL = "spatial"  # By position along the row/column
    REFERENCE_NUMBER = "reference_number"  # By trailing reference number (e.g. D1 <-> R1)


class PairAnchor(str, Enum):
    """Which group remains fixed during Pair Align."""

    GROUP_A = "group_a"  # Group A stays fixed, Group B moves
    GROUP_B = "group_b"  # Group B stays fixed, Group A moves
    MIDPOINT = "midpoint"  # Both groups move symmetrically to meet


class PairSide(str, Enum):
    """Where Group B is placed relative to Group A when applying a gap."""

    AUTO = "auto"  # Keep each pair's current relative side
    BEFORE = "before"  # Left of A (horizontal) / Above A (vertical)
    AFTER = "after"  # Right of A (horizontal) / Below A (vertical)


_REF_NUM_RE = re.compile(r"(\d+)$")


def _ref_sort_key(item: ItemSnapshot, fallback_coord: int) -> tuple[int, int, int, str]:
    match = _REF_NUM_RE.search(item.reference.strip())
    if match:
        return (0, int(match.group(1)), fallback_coord, item.item_id)
    return (1, 0, fallback_coord, item.item_id)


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
    grid_nm: int | None = None,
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
    if grid_nm and grid_nm > 0:
        target = _snap_nearest(target, grid_nm)

    transforms: list[ItemTransform] = []
    for item in items:
        start, end = _item_span(item, move_axis, ref_mode)
        if anchor is Anchor.START:
            delta = target - start
        elif anchor is Anchor.END:
            delta = target - end
        else:
            delta = target - round((start + end) / 2)

        if move_axis is Axis.HORIZONTAL:
            nx = _snap_nearest(item.position.x + delta, grid_nm) if (grid_nm and grid_nm > 0) else (
                item.position.x + delta
            )
            new_pos = Vec2(nx, item.position.y)
        else:
            ny = _snap_nearest(item.position.y + delta, grid_nm) if (grid_nm and grid_nm > 0) else (
                item.position.y + delta
            )
            new_pos = Vec2(item.position.x, ny)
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
    grid_nm: int | None = None,
) -> list[ItemTransform]:
    """Evenly space items along `axis`, preserving their current order.

    - In `ReferenceMode.BBOX`, `spacing_nm` is the **edge-to-edge gap** between
      consecutive bounding boxes.
    - In `ReferenceMode.ORIGIN`, `spacing_nm` is the **origin-to-origin pitch**
      between consecutive footprint origins.
    - When `grid_nm` is provided (> 0), every origin lands exact-on-grid and
      each step rounds **up** so every gap stays `>= spacing_nm` (no overlaps).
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
    if grid_nm and grid_nm > 0:
        prev_end: int | None = None
        for idx, (item, (orig_start, orig_end)) in enumerate(zip(ordered, spans, strict=True)):
            orig_coord = item.position.x if axis is Axis.HORIZONTAL else item.position.y
            offset_to_start = orig_start - orig_coord
            offset_to_end = orig_end - orig_coord
            if idx == 0:
                target_start = base + rel_starts[0]
                new_coord = _snap_nearest(target_start - offset_to_start, grid_nm)
            else:
                assert prev_end is not None
                min_start = prev_end + spacing_nm
                new_coord = _ceil_grid(min_start - offset_to_start, grid_nm)
            prev_end = new_coord + offset_to_end
            new_pos = (
                Vec2(new_coord, item.position.y)
                if axis is Axis.HORIZONTAL
                else Vec2(item.position.x, new_coord)
            )
            by_id[item.item_id] = ItemTransform(
                item_id=item.item_id,
                new_position=new_pos,
                new_orientation_deg=item.orientation_deg,
            )
    else:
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
    grid_nm: int | None = None,
) -> list[ItemTransform]:
    """Align items on the perpendicular axis AND evenly space them along `axis`."""
    aligned = compute_align(items, axis=axis, anchor=anchor, ref_mode=ref_mode, grid_nm=grid_nm)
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
        grid_nm=grid_nm,
    )


def compute_pair_align(
    group_a: Sequence[ItemSnapshot],
    group_b: Sequence[ItemSnapshot],
    axis: Axis,
    *,
    pair_mode: PairMode = PairMode.SPATIAL,
    pair_anchor: PairAnchor = PairAnchor.GROUP_A,
    pair_side: PairSide = PairSide.AUTO,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
    gap_nm: int | None = None,
    grid_nm: int | None = None,
) -> list[ItemTransform]:
    """Align pairs of components from `group_a` and `group_b`.

    - `Axis.HORIZONTAL`: aligns each pair on the same horizontal row (Y) and,
      when `gap_nm` is provided, spaces B from A along X.
    - `Axis.VERTICAL`: aligns each pair in the same vertical column (X) and,
      when `gap_nm` is provided, spaces B from A along Y.
    """
    if not group_a or not group_b:
        return []

    # When aligning pairs horizontally (same Y), pairs are stacked vertically -> sort by Y.
    # When aligning pairs vertically (same X), pairs sit side-by-side -> sort by X.
    align_axis = Axis.VERTICAL if axis is Axis.HORIZONTAL else Axis.HORIZONTAL
    gap_axis = axis

    def sort_group(items: Sequence[ItemSnapshot]) -> list[ItemSnapshot]:
        if pair_mode is PairMode.REFERENCE_NUMBER:
            return sorted(
                items,
                key=lambda i: _ref_sort_key(i, _item_center(i, align_axis, ref_mode)),
            )
        return sorted(
            items,
            key=lambda i: (_item_center(i, align_axis, ref_mode), i.reference, i.item_id),
        )

    ordered_a = sort_group(group_a)
    ordered_b = sort_group(group_b)
    pair_count = min(len(ordered_a), len(ordered_b))

    transforms: list[ItemTransform] = []
    for a, b in zip(ordered_a[:pair_count], ordered_b[:pair_count], strict=True):
        # 1. Alignment delta along `align_axis` (align centers).
        a_center = _item_center(a, align_axis, ref_mode)
        b_center = _item_center(b, align_axis, ref_mode)
        align_diff = a_center - b_center  # shift B by this to match A

        if pair_anchor is PairAnchor.GROUP_A:
            d_align_a, d_align_b = 0, align_diff
        elif pair_anchor is PairAnchor.GROUP_B:
            d_align_a, d_align_b = -align_diff, 0
        else:
            d_align_b = round(align_diff / 2)
            d_align_a = d_align_b - align_diff

        # 2. Optional gap delta along `gap_axis`.
        d_gap_a = 0
        d_gap_b = 0
        if gap_nm is not None:
            a_start, a_end = _item_span(a, gap_axis, ref_mode)
            b_start, b_end = _item_span(b, gap_axis, ref_mode)
            a_gap_center = round((a_start + a_end) / 2)
            b_gap_center = round((b_start + b_end) / 2)

            if pair_side is PairSide.BEFORE:
                b_after = False
            elif pair_side is PairSide.AFTER:
                b_after = True
            else:
                b_after = b_gap_center >= a_gap_center

            if ref_mode is ReferenceMode.ORIGIN:
                target_b_start = a_start + gap_nm if b_after else a_start - gap_nm
            else:
                b_size = b_end - b_start
                target_b_start = (a_end + gap_nm) if b_after else (a_start - gap_nm - b_size)

            gap_diff = target_b_start - b_start  # shift B by this to satisfy gap from A
            if pair_anchor is PairAnchor.GROUP_A:
                d_gap_a = 0
                if grid_nm and grid_nm > 0:
                    b_orig = b.position.x if gap_axis is Axis.HORIZONTAL else b.position.y
                    target_b_orig = b_orig + gap_diff
                    snapped_b = (
                        _ceil_grid(target_b_orig, grid_nm)
                        if b_after
                        else _floor_grid(target_b_orig, grid_nm)
                    )
                    d_gap_b = snapped_b - b_orig
                else:
                    d_gap_b = gap_diff
            elif pair_anchor is PairAnchor.GROUP_B:
                d_gap_b = 0
                if grid_nm and grid_nm > 0:
                    a_orig = a.position.x if gap_axis is Axis.HORIZONTAL else a.position.y
                    target_a_orig = a_orig - gap_diff
                    snapped_a = (
                        _floor_grid(target_a_orig, grid_nm)
                        if b_after
                        else _ceil_grid(target_a_orig, grid_nm)
                    )
                    d_gap_a = snapped_a - a_orig
                else:
                    d_gap_a = -gap_diff
            else:
                d_gap_b = round(gap_diff / 2)
                d_gap_a = d_gap_b - gap_diff
                if grid_nm and grid_nm > 0:
                    d_gap_b = _ceil_grid(d_gap_b, grid_nm) if b_after else _floor_grid(
                        d_gap_b, grid_nm
                    )
                    d_gap_a = _floor_grid(d_gap_a, grid_nm) if b_after else _ceil_grid(
                        d_gap_a, grid_nm
                    )

        if axis is Axis.HORIZONTAL:
            da = Vec2(d_gap_a, d_align_a)
            db = Vec2(d_gap_b, d_align_b)
        else:
            da = Vec2(d_align_a, d_gap_a)
            db = Vec2(d_align_b, d_gap_b)

        if pair_anchor is not PairAnchor.GROUP_A:
            transforms.append(ItemTransform(a.item_id, a.position + da, a.orientation_deg))
        if pair_anchor is not PairAnchor.GROUP_B:
            transforms.append(ItemTransform(b.item_id, b.position + db, b.orientation_deg))

    return transforms


def _pair_span(
    a: ItemSnapshot,
    b: ItemSnapshot,
    axis: Axis,
    ref_mode: ReferenceMode,
    pair_anchor: PairAnchor,
) -> tuple[int, int]:
    """Return (start, end) for a rigid (a, b) pair along `axis`."""
    if ref_mode is ReferenceMode.ORIGIN:
        a_coord = a.position.x if axis is Axis.HORIZONTAL else a.position.y
        b_coord = b.position.x if axis is Axis.HORIZONTAL else b.position.y
        if pair_anchor is PairAnchor.MIDPOINT:
            mid = round((a_coord + b_coord) / 2)
            return mid, mid
        if pair_anchor is PairAnchor.GROUP_B:
            return b_coord, b_coord
        return a_coord, a_coord
    # BBOX mode: union bounding box of both items prevents overlaps.
    sa, ea = _item_span(a, axis, ReferenceMode.BBOX)
    sb, eb = _item_span(b, axis, ReferenceMode.BBOX)
    return min(sa, sb), max(ea, eb)


def compute_pair_distribute(
    group_a: Sequence[ItemSnapshot],
    group_b: Sequence[ItemSnapshot],
    axis: Axis,
    spacing_nm: int,
    *,
    pair_mode: PairMode = PairMode.SPATIAL,
    pair_anchor: PairAnchor = PairAnchor.GROUP_A,
    anchor: Anchor = Anchor.CENTER,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
    grid_nm: int | None = None,
) -> list[ItemTransform]:
    """Space `(A_i, B_i)` pairs as rigid units along `axis`.

    Both members of each pair move by the exact same delta along `axis`, keeping
    columns (when spacing vertically) or rows (when spacing horizontally) cleanly
    separated and preserving each pair's alignment.
    """
    if len(group_a) < 2 or len(group_b) < 2:
        return []

    def sort_group(items: Sequence[ItemSnapshot]) -> list[ItemSnapshot]:
        if pair_mode is PairMode.REFERENCE_NUMBER:
            return sorted(
                items,
                key=lambda i: _ref_sort_key(i, _item_center(i, axis, ref_mode)),
            )
        return sorted(
            items,
            key=lambda i: (_item_center(i, axis, ref_mode), i.reference, i.item_id),
        )

    ordered_a = sort_group(group_a)
    ordered_b = sort_group(group_b)
    pair_count = min(len(ordered_a), len(ordered_b))
    if pair_count < 2:
        return []

    pairs = list(zip(ordered_a[:pair_count], ordered_b[:pair_count], strict=True))
    spans = [_pair_span(a, b, axis, ref_mode, pair_anchor) for a, b in pairs]
    sizes = [e - s for s, e in spans]

    orig_env_min = min(s for s, _ in spans)
    orig_env_max = max(e for _, e in spans)
    orig_env_center = (orig_env_min + orig_env_max) / 2.0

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

    transforms: list[ItemTransform] = []
    if grid_nm and grid_nm > 0:
        prev_pair_end: int | None = None
        for idx, ((a, b), (orig_start, orig_end)) in enumerate(zip(pairs, spans, strict=True)):
            anchor_item = b if pair_anchor is PairAnchor.GROUP_B else a
            anchor_orig = (
                anchor_item.position.x if axis is Axis.HORIZONTAL else anchor_item.position.y
            )
            if idx == 0:
                raw_delta = (base + rel_starts[0]) - orig_start
                delta = _snap_nearest(anchor_orig + raw_delta, grid_nm) - anchor_orig
            else:
                assert prev_pair_end is not None
                min_delta = (prev_pair_end + spacing_nm) - orig_start
                delta = _ceil_grid(anchor_orig + min_delta, grid_nm) - anchor_orig
            prev_pair_end = orig_end + delta
            shift = Vec2(delta, 0) if axis is Axis.HORIZONTAL else Vec2(0, delta)
            transforms.append(ItemTransform(a.item_id, a.position + shift, a.orientation_deg))
            transforms.append(ItemTransform(b.item_id, b.position + shift, b.orientation_deg))
    else:
        for (a, b), (orig_start, _), rel_start in zip(pairs, spans, rel_starts, strict=True):
            delta = (base + rel_start) - orig_start
            shift = Vec2(delta, 0) if axis is Axis.HORIZONTAL else Vec2(0, delta)
            transforms.append(ItemTransform(a.item_id, a.position + shift, a.orientation_deg))
            transforms.append(ItemTransform(b.item_id, b.position + shift, b.orientation_deg))

    return transforms


def _apply_transforms_to_snapshots(
    items: Sequence[ItemSnapshot],
    transforms: Sequence[ItemTransform],
) -> list[ItemSnapshot]:
    """Return new snapshots with the given transforms applied to position and bbox."""
    from ..core.models import BoundingBox

    by_id = {t.item_id: t for t in transforms}
    updated: list[ItemSnapshot] = []
    for item in items:
        tr = by_id.get(item.item_id)
        if tr is None:
            updated.append(item)
            continue
        dx = tr.new_position.x - item.position.x
        dy = tr.new_position.y - item.position.y
        updated.append(
            ItemSnapshot(
                item_id=item.item_id,
                reference=item.reference,
                position=tr.new_position,
                orientation_deg=tr.new_orientation_deg,
                bbox=BoundingBox(
                    min_x=item.bbox.min_x + dx,
                    min_y=item.bbox.min_y + dy,
                    max_x=item.bbox.max_x + dx,
                    max_y=item.bbox.max_y + dy,
                ),
            )
        )
    return updated


def compute_pair_auto_layout(
    group_a: Sequence[ItemSnapshot],
    group_b: Sequence[ItemSnapshot],
    axis: Axis,
    *,
    pair_mode: PairMode = PairMode.SPATIAL,
    pair_anchor: PairAnchor = PairAnchor.GROUP_A,
    pair_side: PairSide = PairSide.AUTO,
    anchor: Anchor = Anchor.CENTER,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
    pair_gap_nm: int | None = None,
    row_col_gap_nm: int = 0,
    grid_nm: int | None = None,
) -> list[ItemTransform]:
    """One-click full layout for Group A and Group B:

    - `axis=Axis.VERTICAL` (**Auto Columns**):
      1. Align Group A into a column (same X) and Group B into a column (same X).
      2. Pair-align A <-> B horizontally (same Y, optional `pair_gap_nm` along X).
      3. Space the `(A_i, B_i)` pairs vertically as rigid units (`row_col_gap_nm`).
    - `axis=Axis.HORIZONTAL` (**Auto Rows**):
      1. Align Group A into a row (same Y) and Group B into a row (same Y).
      2. Pair-align A <-> B vertically (same X, optional `pair_gap_nm` along Y).
      3. Space the `(A_i, B_i)` pairs horizontally as rigid units (`row_col_gap_nm`).
    """
    if not group_a or not group_b:
        return []

    pair_axis = Axis.HORIZONTAL if axis is Axis.VERTICAL else Axis.VERTICAL

    # Stage 1: Align each group individually into a clean column/row.
    tr_a = compute_align(group_a, axis=axis, anchor=anchor, ref_mode=ref_mode, grid_nm=grid_nm)
    tr_b = compute_align(group_b, axis=axis, anchor=anchor, ref_mode=ref_mode, grid_nm=grid_nm)
    cur_a = _apply_transforms_to_snapshots(group_a, tr_a)
    cur_b = _apply_transforms_to_snapshots(group_b, tr_b)

    # Stage 2: Pair-align A <-> B on the perpendicular axis (with optional gap).
    tr_pair = compute_pair_align(
        cur_a,
        cur_b,
        axis=pair_axis,
        pair_mode=pair_mode,
        pair_anchor=pair_anchor,
        pair_side=pair_side,
        ref_mode=ref_mode,
        gap_nm=pair_gap_nm,
        grid_nm=grid_nm,
    )
    cur_a = _apply_transforms_to_snapshots(cur_a, tr_pair)
    cur_b = _apply_transforms_to_snapshots(cur_b, tr_pair)

    # Stage 3: Space the pairs rigidly along `axis`.
    tr_space = compute_pair_distribute(
        cur_a,
        cur_b,
        axis=axis,
        spacing_nm=row_col_gap_nm,
        pair_mode=pair_mode,
        pair_anchor=pair_anchor,
        anchor=anchor,
        ref_mode=ref_mode,
        grid_nm=grid_nm,
    )
    cur_a = _apply_transforms_to_snapshots(cur_a, tr_space)
    cur_b = _apply_transforms_to_snapshots(cur_b, tr_space)

    return [
        ItemTransform(item.item_id, item.position, item.orientation_deg)
        for item in (*cur_a, *cur_b)
    ]


def compute_swap_positions(items: Sequence[ItemSnapshot]) -> list[ItemTransform]:
    """Swap the exact origin positions of exactly 2 items (preserving orientations)."""
    if len(items) != 2:
        return []
    a, b = items
    return [
        ItemTransform(a.item_id, b.position, a.orientation_deg),
        ItemTransform(b.item_id, a.position, b.orientation_deg),
    ]


def compute_reverse_order(
    items: Sequence[ItemSnapshot],
    axis: Axis,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
) -> list[ItemTransform]:
    """Reverse the spatial order of 2+ items along `axis`, reusing exact slot positions."""
    if len(items) < 2:
        return []
    ordered = sorted(
        items,
        key=lambda i: (_item_center(i, axis, ref_mode), i.reference, i.item_id),
    )
    reversed_positions = [i.position for i in reversed(ordered)]
    by_id = {
        item.item_id: ItemTransform(item.item_id, new_pos, item.orientation_deg)
        for item, new_pos in zip(ordered, reversed_positions, strict=True)
    }
    return [by_id[item.item_id] for item in items]


def compute_mirror_formation(
    items: Sequence[ItemSnapshot],
    axis: Axis,
    ref_mode: ReferenceMode = ReferenceMode.BBOX,
) -> list[ItemTransform]:
    """Mirror item positions across the selection's center along `axis`."""
    if len(items) < 2:
        return []
    spans = [_item_span(i, axis, ref_mode) for i in items]
    center = (min(s for s, _ in spans) + max(e for _, e in spans)) / 2.0
    transforms: list[ItemTransform] = []
    for item in items:
        c = _item_center(item, axis, ref_mode)
        delta = round(2.0 * center - 2.0 * c)
        new_pos = (
            Vec2(item.position.x + delta, item.position.y)
            if axis is Axis.HORIZONTAL
            else Vec2(item.position.x, item.position.y + delta)
        )
        transforms.append(ItemTransform(item.item_id, new_pos, item.orientation_deg))
    return transforms
