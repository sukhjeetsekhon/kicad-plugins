"""Tests for editor adapters."""

from __future__ import annotations

import pytest

from kicad_toolkit.core.adapters import AdapterError, SchematicAdapterStub
from kicad_toolkit.core.models import FieldTidySpec


def test_schematic_adapter_stub_reports_unavailable() -> None:
    stub = SchematicAdapterStub()
    assert "Schematic" in stub.name
    with pytest.raises(AdapterError):
        stub.get_selected_items()
    with pytest.raises(AdapterError):
        stub.get_items_by_ids(["1"])
    with pytest.raises(AdapterError):
        stub.apply_transforms([], "noop")
    with pytest.raises(AdapterError):
        stub.get_selected_header()
    with pytest.raises(AdapterError):
        stub.create_board_texts([], "noop")
    with pytest.raises(AdapterError):
        stub.get_visible_layers()
    with pytest.raises(AdapterError):
        stub.set_visible_layers([])
    with pytest.raises(AdapterError):
        stub.get_bom_footprints()
    with pytest.raises(AdapterError):
        stub.select_items_by_ids(["1"])
    with pytest.raises(AdapterError):
        stub.tidy_footprint_fields(FieldTidySpec(), "noop")
    with pytest.raises(AdapterError):
        stub.get_board_stats_snapshot()
    with pytest.raises(AdapterError):
        stub.get_all_items()
    with pytest.raises(AdapterError):
        stub.get_board_schematic_path()
