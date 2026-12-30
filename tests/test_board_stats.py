"""Unit tests for Tool 8: Pre-Fab Checklist & Board Stats."""

from __future__ import annotations

import pytest

from kicad_toolkit.core.models import (
    BoardFootprintInfo,
    BoardStatsSnapshot,
    BoundingBox,
)
from kicad_toolkit.core.units import Unit, to_nm
from kicad_toolkit.tools.board_stats import analyze_board_stats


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
