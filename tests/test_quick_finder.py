"""Unit tests for Tool 9: Component / Net Quick Finder."""

from __future__ import annotations

from kicad_toolkit.core.models import BoardFootprintInfo, BoundingBox
from kicad_toolkit.tools.quick_finder import FindField, filter_footprints


def test_filter_footprints_by_all_fields() -> None:
    bb = BoundingBox(0, 0, 10, 10)
    fps = [
        BoardFootprintInfo("1", "R1", "10k", "C25804", "F", "SMD", bb, ("GND", "/VCC")),
        BoardFootprintInfo("2", "U1", "ESP32", "C701341", "F", "SMD", bb, ("/3V3", "GND", "TX")),
        BoardFootprintInfo("3", "D1", "LED", "C2286", "B", "SMD", bb, ("LED_DATA",)),
    ]
    assert [f.reference for f in filter_footprints(fps, "gnd", FindField.NET)] == ["R1", "U1"]
    assert [f.reference for f in filter_footprints(fps, "esp", FindField.VALUE)] == ["U1"]
    assert [f.reference for f in filter_footprints(fps, "2286", FindField.LCSC)] == ["D1"]
    assert [f.reference for f in filter_footprints(fps, "r1", FindField.REFERENCE)] == ["R1"]
    assert [f.reference for f in filter_footprints(fps, "led", FindField.ALL)] == ["D1"]
    assert len(filter_footprints(fps, "")) == 3
