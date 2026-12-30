"""Unit tests for Tool 7: Matrix / Array Layout Visualizer."""

from __future__ import annotations

from conftest import make_item
from kicad_toolkit.core.units import Unit, from_nm, to_nm
from kicad_toolkit.tools.matrix_layout import (
    MatrixAnchor,
    MatrixOrder,
    StartCorner,
    auto_grid_dims,
    compute_matrix_layout,
    generate_slot_order,
)


def test_auto_grid_dims() -> None:
    assert auto_grid_dims(1) == (1, 1)
    assert auto_grid_dims(4) == (2, 2)
    assert auto_grid_dims(12) == (3, 4)
    assert auto_grid_dims(10) == (3, 4)


def test_serpentine_row_order_and_corners() -> None:
    slots = generate_slot_order(2, 3, MatrixOrder.SERPENTINE_ROWS, StartCorner.TOP_LEFT)
    assert slots == [(0, 0), (0, 1), (0, 2), (1, 2), (1, 1), (1, 0)]

    br = generate_slot_order(2, 2, MatrixOrder.ROW_MAJOR, StartCorner.BOTTOM_RIGHT)
    assert br == [(1, 1), (1, 0), (0, 1), (0, 0)]


def test_compute_matrix_layout_top_left_anchor() -> None:
    items = [make_item(str(i), f"D{i}", x_mm=10.0, y_mm=20.0) for i in range(1, 5)]
    res = compute_matrix_layout(
        items,
        rows=2,
        cols=2,
        pitch_x_nm=to_nm(5.0, Unit.MM),
        pitch_y_nm=to_nm(4.0, Unit.MM),
        order=MatrixOrder.SERPENTINE_ROWS,
        start_corner=StartCorner.TOP_LEFT,
        anchor=MatrixAnchor.TOP_LEFT,
        rotation_deg=90.0,
    )
    coords = [
        (from_nm(t.new_position.x, Unit.MM), from_nm(t.new_position.y, Unit.MM))
        for t in res
    ]
    assert coords == [
        (10.0, 20.0),
        (15.0, 20.0),
        (15.0, 24.0),
        (10.0, 24.0),
    ]
    assert all(t.new_orientation_deg == 90.0 for t in res)
