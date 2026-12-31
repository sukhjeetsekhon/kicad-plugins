"""Unit tests for Tool 10: Snap to Grid."""

from __future__ import annotations

import pytest

from conftest import make_item
from kicad_toolkit.core.units import Unit, from_nm, to_nm
from kicad_toolkit.tools.align_distribute import ReferenceMode
from kicad_toolkit.tools.snap_to_grid import compute_snap_to_grid


def test_snap_to_grid_origin_and_bbox_center() -> None:
    items = [
        make_item("1", "R1", x_mm=1.2, y_mm=2.7, origin_offset_x_mm=0.1, origin_offset_y_mm=-0.1),
        make_item("2", "R2", x_mm=10.4, y_mm=5.6),
    ]
    grid = to_nm(1.0, Unit.MM)

    # Origin of R1 is (1.3, 2.6) -> snaps to (1.0, 3.0)
    origin_res = compute_snap_to_grid(items, grid, ref_mode=ReferenceMode.ORIGIN)
    assert from_nm(origin_res[0].new_position.x, Unit.MM) == pytest.approx(1.0)
    assert from_nm(origin_res[0].new_position.y, Unit.MM) == pytest.approx(3.0)
    assert from_nm(origin_res[1].new_position.x, Unit.MM) == pytest.approx(10.0)
    assert from_nm(origin_res[1].new_position.y, Unit.MM) == pytest.approx(6.0)

    # BBox center of R1 is (1.2, 2.7) -> shifts by (-0.2, +0.3) -> origin (1.1, 2.9)
    bbox_res = compute_snap_to_grid(items, grid, ref_mode=ReferenceMode.BBOX)
    assert from_nm(bbox_res[0].new_position.x, Unit.MM) == pytest.approx(1.1)
    assert from_nm(bbox_res[0].new_position.y, Unit.MM) == pytest.approx(2.9)


def test_snap_to_grid_invalid_grid_is_noop() -> None:
    item = make_item("1", "C1", x_mm=1.23, y_mm=4.56)
    assert compute_snap_to_grid([item], 0) == []
    assert compute_snap_to_grid([], 1_000_000) == []
