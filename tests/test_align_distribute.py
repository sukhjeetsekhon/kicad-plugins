"""Unit tests for Tool 1: Align & Distribute."""

from __future__ import annotations

from conftest import make_item
from kicad_toolkit.core.models import Anchor
from kicad_toolkit.core.units import Unit, from_nm, to_nm
from kicad_toolkit.tools.align_distribute import (
    Axis,
    PairAnchor,
    PairMode,
    PairSide,
    ReferenceMode,
    compute_align,
    compute_align_and_distribute,
    compute_distribute,
    compute_mirror_formation,
    compute_pair_align,
    compute_pair_auto_layout,
    compute_pair_distribute,
    compute_reverse_order,
    compute_swap_positions,
)


def test_align_horizontal_center_bbox(three_leds) -> None:
    # min_y = 17.5 (D3 top), max_y = 24.5 (D2 bottom) -> center = 21.0
    transforms = compute_align(
        three_leds, axis=Axis.HORIZONTAL, anchor=Anchor.CENTER, ref_mode=ReferenceMode.BBOX
    )
    assert [from_nm(t.new_position.y, Unit.MM) for t in transforms] == [21.0, 21.0, 21.0]
    # X positions untouched
    assert [t.new_position.x for t in transforms] == [i.position.x for i in three_leds]


def test_align_horizontal_start_and_end_bbox() -> None:
    items = [
        make_item("1", "R1", x_mm=0.0, y_mm=10.0, w_mm=2.0, h_mm=2.0),  # y: [9, 11]
        make_item("2", "R2", x_mm=10.0, y_mm=20.0, w_mm=2.0, h_mm=4.0),  # y: [18, 22]
    ]
    top_aligned = compute_align(
        items, axis=Axis.HORIZONTAL, anchor=Anchor.START, ref_mode=ReferenceMode.BBOX
    )
    # Both top edges at y=9 -> centers at 10.0 and 11.0
    assert [from_nm(t.new_position.y, Unit.MM) for t in top_aligned] == [10.0, 11.0]

    bot_aligned = compute_align(
        items, axis=Axis.HORIZONTAL, anchor=Anchor.END, ref_mode=ReferenceMode.BBOX
    )
    # Both bottom edges at y=22 -> centers at 21.0 and 20.0
    assert [from_nm(t.new_position.y, Unit.MM) for t in bot_aligned] == [21.0, 20.0]


def test_align_vertical_anchors_origin() -> None:
    items = [
        make_item("1", "C1", x_mm=5.0, y_mm=0.0),
        make_item("2", "C2", x_mm=15.0, y_mm=5.0),
        make_item("3", "C3", x_mm=25.0, y_mm=10.0),
    ]
    left = compute_align(
        items, axis=Axis.VERTICAL, anchor=Anchor.START, ref_mode=ReferenceMode.ORIGIN
    )
    center = compute_align(
        items, axis=Axis.VERTICAL, anchor=Anchor.CENTER, ref_mode=ReferenceMode.ORIGIN
    )
    right = compute_align(
        items, axis=Axis.VERTICAL, anchor=Anchor.END, ref_mode=ReferenceMode.ORIGIN
    )
    assert [from_nm(t.new_position.x, Unit.MM) for t in left] == [5.0, 5.0, 5.0]
    assert [from_nm(t.new_position.x, Unit.MM) for t in center] == [15.0, 15.0, 15.0]
    assert [from_nm(t.new_position.x, Unit.MM) for t in right] == [25.0, 25.0, 25.0]


def test_distribute_horizontal_bbox_gap_center_anchor() -> None:
    # Two 2mm wide parts + one 4mm wide part; orig envelope: [9, 27] -> center 18.0
    items = [
        make_item("1", "U1", x_mm=10.0, y_mm=0.0, w_mm=2.0, h_mm=2.0),  # [9, 11]
        make_item("2", "U2", x_mm=18.0, y_mm=0.0, w_mm=4.0, h_mm=2.0),  # [16, 20]
        make_item("3", "U3", x_mm=26.0, y_mm=0.0, w_mm=2.0, h_mm=2.0),  # [25, 27]
    ]
    gap = to_nm(2.0, Unit.MM)
    # Total span = 2 + 2 + 4 + 2 + 2 = 12mm -> centered around 18mm => [12, 24]
    # Item 1: [12, 14] (c=13), Item 2: [16, 20] (c=18), Item 3: [22, 24] (c=23)
    res = compute_distribute(
        items,
        axis=Axis.HORIZONTAL,
        spacing_nm=gap,
        anchor=Anchor.CENTER,
        ref_mode=ReferenceMode.BBOX,
    )
    assert [from_nm(t.new_position.x, Unit.MM) for t in res] == [13.0, 18.0, 23.0]


def test_distribute_horizontal_start_and_end_anchors() -> None:
    items = [
        make_item("1", "D1", x_mm=10.0, y_mm=0.0, w_mm=2.0, h_mm=1.0),  # [9, 11]
        make_item("2", "D2", x_mm=16.0, y_mm=0.0, w_mm=2.0, h_mm=1.0),  # [15, 17]
        make_item("3", "D3", x_mm=25.0, y_mm=0.0, w_mm=2.0, h_mm=1.0),  # [24, 26]
    ]
    gap = to_nm(1.0, Unit.MM)
    start_res = compute_distribute(
        items,
        axis=Axis.HORIZONTAL,
        spacing_nm=gap,
        anchor=Anchor.START,
        ref_mode=ReferenceMode.BBOX,
    )
    # Left edge fixed at 9 -> [9,11](10), [12,14](13), [15,17](16)
    assert [from_nm(t.new_position.x, Unit.MM) for t in start_res] == [10.0, 13.0, 16.0]

    end_res = compute_distribute(
        items, axis=Axis.HORIZONTAL, spacing_nm=gap, anchor=Anchor.END, ref_mode=ReferenceMode.BBOX
    )
    # Right edge fixed at 26 -> [18,20](19), [21,23](22), [24,26](25)
    assert [from_nm(t.new_position.x, Unit.MM) for t in end_res] == [19.0, 22.0, 25.0]


def test_distribute_preserves_caller_order_when_unsorted() -> None:
    items = [
        make_item("3", "D3", x_mm=30.0, y_mm=0.0, w_mm=2.0, h_mm=1.0),
        make_item("1", "D1", x_mm=10.0, y_mm=0.0, w_mm=2.0, h_mm=1.0),
        make_item("2", "D2", x_mm=20.0, y_mm=0.0, w_mm=2.0, h_mm=1.0),
    ]
    pitch = to_nm(5.0, Unit.MM)
    res = compute_distribute(
        items,
        axis=Axis.HORIZONTAL,
        spacing_nm=pitch,
        anchor=Anchor.START,
        ref_mode=ReferenceMode.ORIGIN,
    )
    assert [t.item_id for t in res] == ["3", "1", "2"]
    assert [from_nm(t.new_position.x, Unit.MM) for t in res] == [20.0, 10.0, 15.0]


def test_align_and_distribute_combined(three_leds) -> None:
    gap = to_nm(2.0, Unit.MM)
    res = compute_align_and_distribute(
        three_leds,
        axis=Axis.HORIZONTAL,
        spacing_nm=gap,
        anchor=Anchor.CENTER,
        ref_mode=ReferenceMode.BBOX,
    )
    assert [from_nm(t.new_position.y, Unit.MM) for t in res] == [21.0, 21.0, 21.0]
    xs = [from_nm(t.new_position.x, Unit.MM) for t in res]
    # All identical 2mm wide parts with 2mm gap -> 4mm center-to-center pitch
    assert xs[1] - xs[0] == 4.0
    assert xs[2] - xs[1] == 4.0


def test_single_item_is_noop() -> None:
    item = make_item("1", "D1", x_mm=10.0, y_mm=20.0)
    assert compute_align([item], Axis.HORIZONTAL)[0].new_position == item.position
    assert compute_distribute([item], Axis.HORIZONTAL, spacing_nm=1000)[0].new_position == (
        item.position
    )


def test_pair_align_horizontal_group_a_fixed_with_gap() -> None:
    leds = [
        make_item("d1", "D1", x_mm=10.0, y_mm=0.0, w_mm=2.0, h_mm=2.0),  # X: [9, 11]
        make_item("d2", "D2", x_mm=10.0, y_mm=5.0, w_mm=2.0, h_mm=2.0),
    ]
    resistors = [
        make_item("r2", "R2", x_mm=20.0, y_mm=6.5, w_mm=2.0, h_mm=1.0),  # X: [19, 21]
        make_item("r1", "R1", x_mm=18.0, y_mm=1.2, w_mm=2.0, h_mm=1.0),
    ]
    res = compute_pair_align(
        leds,
        resistors,
        axis=Axis.HORIZONTAL,
        pair_mode=PairMode.SPATIAL,
        pair_anchor=PairAnchor.GROUP_A,
        pair_side=PairSide.AFTER,
        ref_mode=ReferenceMode.BBOX,
        gap_nm=to_nm(2.0, Unit.MM),
    )
    by_id = {t.item_id: t for t in res}
    # Only Group B moves when GROUP_A is anchored.
    assert set(by_id) == {"r1", "r2"}
    # D1 right=11 + gap=2 -> R1 left=13 -> R1 center=14, Y matches D1 (0.0).
    assert from_nm(by_id["r1"].new_position.x, Unit.MM) == 14.0
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 0.0
    assert from_nm(by_id["r2"].new_position.x, Unit.MM) == 14.0
    assert from_nm(by_id["r2"].new_position.y, Unit.MM) == 5.0


def test_pair_align_group_b_fixed_and_before_side() -> None:
    leds = [make_item("d1", "D1", x_mm=10.0, y_mm=0.0, w_mm=2.0, h_mm=2.0)]
    resistors = [make_item("r1", "R1", x_mm=20.0, y_mm=4.0, w_mm=2.0, h_mm=2.0)]
    res = compute_pair_align(
        leds,
        resistors,
        axis=Axis.HORIZONTAL,
        pair_anchor=PairAnchor.GROUP_B,
        pair_side=PairSide.BEFORE,
        ref_mode=ReferenceMode.BBOX,
        gap_nm=to_nm(1.0, Unit.MM),
    )
    assert [t.item_id for t in res] == ["d1"]
    # B fixed at x=20 [19,21]; BEFORE means B left of A -> A left=22 -> A center=23, Y=4.0.
    assert from_nm(res[0].new_position.x, Unit.MM) == 23.0
    assert from_nm(res[0].new_position.y, Unit.MM) == 4.0


def test_pair_align_vertical_midpoint_no_gap() -> None:
    group_a = [make_item("d1", "D1", x_mm=10.0, y_mm=0.0)]
    group_b = [make_item("r1", "R1", x_mm=14.0, y_mm=6.0)]
    res = compute_pair_align(
        group_a,
        group_b,
        axis=Axis.VERTICAL,
        pair_anchor=PairAnchor.MIDPOINT,
        gap_nm=None,
    )
    by_id = {t.item_id: t for t in res}
    assert from_nm(by_id["d1"].new_position.x, Unit.MM) == 12.0
    assert from_nm(by_id["r1"].new_position.x, Unit.MM) == 12.0
    # No gap requested -> Y unchanged.
    assert from_nm(by_id["d1"].new_position.y, Unit.MM) == 0.0
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 6.0


def test_pair_align_reference_number_pairing_and_unequal_counts() -> None:
    leds = [
        make_item("d10", "D10", x_mm=0.0, y_mm=0.0),
        make_item("d2", "D2", x_mm=0.0, y_mm=10.0),
        make_item("d1", "D1", x_mm=0.0, y_mm=20.0),
    ]
    resistors = [
        make_item("r2", "R2", x_mm=10.0, y_mm=0.0),
        make_item("r1", "R1", x_mm=10.0, y_mm=50.0),
    ]
    res = compute_pair_align(
        leds,
        resistors,
        axis=Axis.HORIZONTAL,
        pair_mode=PairMode.REFERENCE_NUMBER,
        pair_anchor=PairAnchor.GROUP_A,
        gap_nm=None,
    )
    by_id = {t.item_id: t for t in res}
    assert set(by_id) == {"r1", "r2"}
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 20.0
    assert from_nm(by_id["r2"].new_position.y, Unit.MM) == 10.0
    assert compute_pair_align([], resistors, Axis.HORIZONTAL) == []


def test_pair_distribute_vertical_keeps_columns_separated_and_union_bbox() -> None:
    # Pair 1: D1 (h=2 -> [0,2]) + R1 (h=4 -> [-1,3]) => union Y: [-1, 3] (height 4mm)
    # Pair 2: D2 (h=2 -> [9,11]) + R2 (h=2 -> [9,11]) => union Y: [9, 11] (height 2mm)
    leds = [
        make_item("d1", "D1", x_mm=10.0, y_mm=1.0, w_mm=2.0, h_mm=2.0),
        make_item("d2", "D2", x_mm=10.0, y_mm=10.0, w_mm=2.0, h_mm=2.0),
    ]
    resistors = [
        make_item("r1", "R1", x_mm=18.0, y_mm=1.0, w_mm=2.0, h_mm=4.0),
        make_item("r2", "R2", x_mm=18.0, y_mm=10.0, w_mm=2.0, h_mm=2.0),
    ]
    res = compute_pair_distribute(
        leds,
        resistors,
        axis=Axis.VERTICAL,
        spacing_nm=to_nm(2.0, Unit.MM),
        anchor=Anchor.START,
        ref_mode=ReferenceMode.BBOX,
    )
    by_id = {t.item_id: t for t in res}
    # Columns stay completely separated (X untouched).
    assert from_nm(by_id["d1"].new_position.x, Unit.MM) == 10.0
    assert from_nm(by_id["d2"].new_position.x, Unit.MM) == 10.0
    assert from_nm(by_id["r1"].new_position.x, Unit.MM) == 18.0
    assert from_nm(by_id["r2"].new_position.x, Unit.MM) == 18.0
    # Pair 1 anchored at union min_y = -1 (stays at y=1.0); union max_y = 3.
    # Gap = 2.0 -> Pair 2 starts at y=5.0, height=2.0 -> center y=6.0.
    assert from_nm(by_id["d1"].new_position.y, Unit.MM) == 1.0
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 1.0
    assert from_nm(by_id["d2"].new_position.y, Unit.MM) == 6.0
    assert from_nm(by_id["r2"].new_position.y, Unit.MM) == 6.0


def test_pair_distribute_horizontal_center_anchor_origin_mode() -> None:
    leds = [
        make_item("d1", "D1", x_mm=0.0, y_mm=0.0),
        make_item("d2", "D2", x_mm=10.0, y_mm=0.0),
    ]
    resistors = [
        make_item("r1", "R1", x_mm=0.0, y_mm=5.0),
        make_item("r2", "R2", x_mm=10.0, y_mm=5.0),
    ]
    # Center of origins [0, 10] is 5.0; pitch = 6.0 -> [2.0, 8.0]
    res = compute_pair_distribute(
        leds,
        resistors,
        axis=Axis.HORIZONTAL,
        spacing_nm=to_nm(6.0, Unit.MM),
        pair_anchor=PairAnchor.GROUP_A,
        anchor=Anchor.CENTER,
        ref_mode=ReferenceMode.ORIGIN,
    )
    by_id = {t.item_id: t for t in res}
    assert from_nm(by_id["d1"].new_position.x, Unit.MM) == 2.0
    assert from_nm(by_id["r1"].new_position.x, Unit.MM) == 2.0
    assert from_nm(by_id["d2"].new_position.x, Unit.MM) == 8.0
    assert from_nm(by_id["r2"].new_position.x, Unit.MM) == 8.0
    # Rows stay completely separated (Y untouched).
    assert from_nm(by_id["d1"].new_position.y, Unit.MM) == 0.0
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 5.0


def test_pair_distribute_reference_mode_and_unequal_counts() -> None:
    leds = [
        make_item("d1", "D1", x_mm=0.0, y_mm=0.0),
        make_item("d2", "D2", x_mm=0.0, y_mm=20.0),
        make_item("d3", "D3", x_mm=0.0, y_mm=40.0),
    ]
    resistors = [
        make_item("r2", "R2", x_mm=10.0, y_mm=10.0),
        make_item("r1", "R1", x_mm=10.0, y_mm=2.0),
    ]
    res = compute_pair_distribute(
        leds,
        resistors,
        axis=Axis.VERTICAL,
        spacing_nm=to_nm(5.0, Unit.MM),
        pair_mode=PairMode.REFERENCE_NUMBER,
        anchor=Anchor.START,
        ref_mode=ReferenceMode.ORIGIN,
    )
    by_id = {t.item_id: t for t in res}
    # Only 2 complete pairs -> d3 is untouched.
    assert set(by_id) == {"d1", "r1", "d2", "r2"}
    assert from_nm(by_id["d1"].new_position.y, Unit.MM) == 0.0
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 2.0
    # Pair 2 shifts rigidly so D2 sits 5mm below D1 (y=5.0); R2 shifts by -15mm (-5.0).
    assert from_nm(by_id["d2"].new_position.y, Unit.MM) == 5.0
    assert from_nm(by_id["r2"].new_position.y, Unit.MM) == -5.0
    assert compute_pair_distribute([leds[0]], resistors, Axis.VERTICAL, spacing_nm=1000) == []


def test_pair_auto_layout_columns() -> None:
    leds = [
        make_item("d1", "D1", x_mm=9.0, y_mm=0.0, w_mm=2.0, h_mm=2.0),
        make_item("d2", "D2", x_mm=11.0, y_mm=15.0, w_mm=2.0, h_mm=2.0),
    ]
    resistors = [
        make_item("r1", "R1", x_mm=19.0, y_mm=3.0, w_mm=2.0, h_mm=2.0),
        make_item("r2", "R2", x_mm=23.0, y_mm=18.0, w_mm=2.0, h_mm=2.0),
    ]
    res = compute_pair_auto_layout(
        leds,
        resistors,
        axis=Axis.VERTICAL,
        pair_anchor=PairAnchor.GROUP_A,
        pair_side=PairSide.AFTER,
        anchor=Anchor.START,
        ref_mode=ReferenceMode.BBOX,
        pair_gap_nm=to_nm(2.0, Unit.MM),
        row_col_gap_nm=to_nm(3.0, Unit.MM),
    )
    by_id = {t.item_id: t for t in res}
    # Both LEDs aligned into a single column at min_x = 8.0 -> center x = 9.0.
    assert from_nm(by_id["d1"].new_position.x, Unit.MM) == 9.0
    assert from_nm(by_id["d2"].new_position.x, Unit.MM) == 9.0
    # Both resistors aligned into a column 2mm to the right of LEDs (9 + 1 + 2 + 1 = 13.0).
    assert from_nm(by_id["r1"].new_position.x, Unit.MM) == 13.0
    assert from_nm(by_id["r2"].new_position.x, Unit.MM) == 13.0
    # Pairs aligned horizontally with each other and spaced 3mm apart vertically (h=2 -> pitch=5).
    assert from_nm(by_id["d1"].new_position.y, Unit.MM) == 0.0
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 0.0
    assert from_nm(by_id["d2"].new_position.y, Unit.MM) == 5.0
    assert from_nm(by_id["r2"].new_position.y, Unit.MM) == 5.0


def test_pair_auto_layout_rows() -> None:
    group_a = [
        make_item("d1", "D1", x_mm=0.0, y_mm=10.0, w_mm=2.0, h_mm=2.0),
        make_item("d2", "D2", x_mm=12.0, y_mm=12.0, w_mm=2.0, h_mm=2.0),
    ]
    group_b = [
        make_item("r1", "R1", x_mm=2.0, y_mm=20.0, w_mm=2.0, h_mm=2.0),
        make_item("r2", "R2", x_mm=15.0, y_mm=22.0, w_mm=2.0, h_mm=2.0),
    ]
    res = compute_pair_auto_layout(
        group_a,
        group_b,
        axis=Axis.HORIZONTAL,
        pair_anchor=PairAnchor.GROUP_A,
        pair_side=PairSide.AFTER,
        anchor=Anchor.START,
        ref_mode=ReferenceMode.BBOX,
        pair_gap_nm=to_nm(2.0, Unit.MM),
        row_col_gap_nm=to_nm(4.0, Unit.MM),
    )
    by_id = {t.item_id: t for t in res}
    # Both Group A items share row y=10.0; Group B sits 2mm below (10 + 1 + 2 + 1 = 14.0).
    assert from_nm(by_id["d1"].new_position.y, Unit.MM) == 10.0
    assert from_nm(by_id["d2"].new_position.y, Unit.MM) == 10.0
    assert from_nm(by_id["r1"].new_position.y, Unit.MM) == 14.0
    assert from_nm(by_id["r2"].new_position.y, Unit.MM) == 14.0
    # Pairs aligned vertically and spaced 4mm apart horizontally (w=2 -> pitch=6).
    assert from_nm(by_id["d1"].new_position.x, Unit.MM) == 0.0
    assert from_nm(by_id["r1"].new_position.x, Unit.MM) == 0.0
    assert from_nm(by_id["d2"].new_position.x, Unit.MM) == 6.0
    assert from_nm(by_id["r2"].new_position.x, Unit.MM) == 6.0
    assert compute_pair_auto_layout([], group_b, Axis.HORIZONTAL) == []


def test_swap_positions_and_reverse_order() -> None:
    a = make_item("1", "D1", x_mm=10.0, y_mm=20.0, angle_deg=0.0)
    b = make_item("2", "D2", x_mm=30.0, y_mm=40.0, angle_deg=90.0)
    swapped = compute_swap_positions([a, b])
    assert swapped[0].new_position == b.position
    assert swapped[0].new_orientation_deg == 0.0
    assert swapped[1].new_position == a.position
    assert swapped[1].new_orientation_deg == 90.0
    assert compute_swap_positions([a]) == []

    c = make_item("3", "D3", x_mm=50.0, y_mm=60.0)
    rev_h = compute_reverse_order([a, b, c], Axis.HORIZONTAL)
    assert [from_nm(t.new_position.x, Unit.MM) for t in rev_h] == [50.0, 30.0, 10.0]
    rev_v = compute_reverse_order([a, b, c], Axis.VERTICAL)
    assert [from_nm(t.new_position.y, Unit.MM) for t in rev_v] == [60.0, 40.0, 20.0]


def test_mirror_formation_preserves_spacing() -> None:
    a = make_item("1", "D1", x_mm=0.0, y_mm=10.0)
    b = make_item("2", "D2", x_mm=2.0, y_mm=10.0)
    c = make_item("3", "D3", x_mm=10.0, y_mm=10.0)
    # Envelope X center = 5.0 -> mirrored X = [10.0, 8.0, 0.0]
    res = compute_mirror_formation([a, b, c], Axis.HORIZONTAL, ref_mode=ReferenceMode.ORIGIN)
    assert [from_nm(t.new_position.x, Unit.MM) for t in res] == [10.0, 8.0, 0.0]
    assert [from_nm(t.new_position.y, Unit.MM) for t in res] == [10.0, 10.0, 10.0]


def test_distribute_grid_aware_rounds_up_without_overlap() -> None:
    # Odd 2.15mm widths + 1.0mm requested gap on a 1.0mm grid -> raw pitch 3.15mm.
    # Naive align+snap would round gaps down/overlap; grid-aware rounds UP to 4.0mm pitch.
    items = [
        make_item("1", "D1", x_mm=0.2, y_mm=0.0, w_mm=2.15, h_mm=1.0),
        make_item("2", "D2", x_mm=4.0, y_mm=0.0, w_mm=2.15, h_mm=1.0),
        make_item("3", "D3", x_mm=9.0, y_mm=0.0, w_mm=2.15, h_mm=1.0),
    ]
    grid = to_nm(1.0, Unit.MM)
    gap = to_nm(1.0, Unit.MM)
    res = compute_distribute(
        items,
        axis=Axis.HORIZONTAL,
        spacing_nm=gap,
        anchor=Anchor.START,
        ref_mode=ReferenceMode.BBOX,
        grid_nm=grid,
    )
    xs = [t.new_position.x for t in res]
    # Every origin is an exact multiple of grid_nm.
    assert all(x % grid == 0 for x in xs)
    # Every edge-to-edge gap is >= requested 1.0mm gap (no overlap!).
    hw = to_nm(2.15, Unit.MM) / 2
    for left, right in zip(xs, xs[1:], strict=False):
        actual_gap = (right - hw) - (left + hw)
        assert actual_gap >= gap


def test_pair_auto_layout_grid_aware_no_overlap() -> None:
    leds = [
        make_item("d1", "D1", x_mm=10.3, y_mm=0.4, w_mm=2.3, h_mm=2.3),
        make_item("d2", "D2", x_mm=10.7, y_mm=5.2, w_mm=2.3, h_mm=2.3),
    ]
    resistors = [
        make_item("r1", "R1", x_mm=15.1, y_mm=1.2, w_mm=1.8, h_mm=1.2),
        make_item("r2", "R2", x_mm=15.9, y_mm=6.1, w_mm=1.8, h_mm=1.2),
    ]
    grid = to_nm(1.0, Unit.MM)
    pair_gap = to_nm(1.0, Unit.MM)
    row_gap = to_nm(1.0, Unit.MM)
    res = compute_pair_auto_layout(
        leds,
        resistors,
        axis=Axis.VERTICAL,
        pair_anchor=PairAnchor.GROUP_A,
        pair_side=PairSide.AFTER,
        anchor=Anchor.START,
        ref_mode=ReferenceMode.BBOX,
        pair_gap_nm=pair_gap,
        row_col_gap_nm=row_gap,
        grid_nm=grid,
    )
    by_id = {t.item_id: t for t in res}
    for tr in res:
        assert tr.new_position.x % grid == 0
        assert tr.new_position.y % grid == 0
    # Horizontal gap between D1 right edge and R1 left edge >= pair_gap.
    d1_right = by_id["d1"].new_position.x + to_nm(2.3, Unit.MM) / 2
    r1_left = by_id["r1"].new_position.x - to_nm(1.8, Unit.MM) / 2
    assert r1_left - d1_right >= pair_gap
    # Vertical gap between D1 bottom and D2 top >= row_gap.
    d1_bot = by_id["d1"].new_position.y + to_nm(2.3, Unit.MM) / 2
    d2_top = by_id["d2"].new_position.y - to_nm(2.3, Unit.MM) / 2
    assert d2_top - d1_bot >= row_gap
