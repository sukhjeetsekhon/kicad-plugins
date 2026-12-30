"""Unit tests for Tool 8: Pre-Fab Checklist & Board Stats."""

from __future__ import annotations

import pytest

from conftest import make_item
from kicad_toolkit.core.models import (
    BoardFootprintInfo,
    BoardStatsSnapshot,
    BoundingBox,
)
from kicad_toolkit.core.units import Unit, from_nm, to_nm
from kicad_toolkit.tools.board_stats import (
    analyze_board_stats,
    compute_center_on_board,
    compute_corner_mounting_holes,
)


def test_analyze_board_stats_promo_and_large_tiers() -> None:
    bb_ok = BoundingBox(0, 0, to_nm(80.0, Unit.MM), to_nm(50.0, Unit.MM))
    fps = (
        BoardFootprintInfo("1", "R1", "10k", "C25804", "F", "SMD", BoundingBox(0, 0, 10, 10)),
        BoardFootprintInfo("2", "J1", "HDR", "", "B", "THT", BoundingBox(20, 20, 30, 30)),
    )
    rep = analyze_board_stats(BoardStatsSnapshot(bb_ok, copper_layers=4, footprints=fps))
    assert rep.has_outline is True
    assert rep.width_mm == pytest.approx(80.0)
    assert rep.height_mm == pytest.approx(50.0)
    assert rep.area_cm2 == pytest.approx(40.0)
    assert rep.jlc_large_board is False
    assert rep.copper_layers == 4
    assert rep.smd_count == 1
    assert rep.tht_count == 1
    assert rep.top_count == 1
    assert rep.bottom_count == 1
    assert rep.assembly_hint == "2-sided (Standard PCBA)"
    assert rep.missing_lcsc_refs == ("J1",)

    bb_big = BoundingBox(0, 0, to_nm(120.0, Unit.MM), to_nm(50.0, Unit.MM))
    rep_big = analyze_board_stats(BoardStatsSnapshot(bb_big, copper_layers=2, footprints=()))
    assert rep_big.jlc_large_board is True
    assert rep_big.assembly_hint == "Empty"


def test_corner_mounting_holes_and_center_on_board() -> None:
    edge = BoundingBox(0, 0, to_nm(100.0, Unit.MM), to_nm(60.0, Unit.MM))
    holes = [
        make_item("h1", "H1", x_mm=5.0, y_mm=5.0),
        make_item("h2", "H2", x_mm=95.0, y_mm=5.0),
        make_item("h3", "H3", x_mm=5.0, y_mm=55.0),
        make_item("h4", "H4", x_mm=95.0, y_mm=55.0),
    ]
    inset = to_nm(3.5, Unit.MM)
    res = compute_corner_mounting_holes(holes, edge, inset, inset)
    by_id = {t.item_id: (from_nm(t.new_position.x, Unit.MM),
                         from_nm(t.new_position.y, Unit.MM)) for t in res}
    assert by_id["h1"] == pytest.approx((3.5, 3.5))
    assert by_id["h2"] == pytest.approx((96.5, 3.5))
    assert by_id["h3"] == pytest.approx((3.5, 56.5))
    assert by_id["h4"] == pytest.approx((96.5, 56.5))

    centered = compute_center_on_board([make_item("u1", "U1", x_mm=10.0, y_mm=10.0)], edge)
    assert from_nm(centered[0].new_position.x, Unit.MM) == pytest.approx(50.0)
    assert from_nm(centered[0].new_position.y, Unit.MM) == pytest.approx(30.0)
