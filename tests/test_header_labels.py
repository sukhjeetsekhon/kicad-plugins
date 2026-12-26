"""Unit tests for Tool 3: Header Pin Silkscreen Labeler."""

from __future__ import annotations

import pytest

from kicad_toolkit.core.models import (
    HeaderSnapshot,
    PadSnapshot,
    SilkLayer,
    TextJustify,
    Vec2,
)
from kicad_toolkit.core.units import Unit, from_nm, to_nm
from kicad_toolkit.tools.header_labels import (
    LabelLayerMode,
    LabelOrientationMode,
    LabelSide,
    compute_header_labels,
    default_labels_for_header,
    is_unconnected_net,
    label_group_name,
    resolve_layers,
    strip_net_prefix,
)


def _pad(number: str, x_mm: float, y_mm: float, net: str = "", size_mm: float = 1.7) -> PadSnapshot:
    s = to_nm(size_mm, Unit.MM)
    return PadSnapshot(
        number=number,
        position=Vec2(to_nm(x_mm, Unit.MM), to_nm(y_mm, Unit.MM)),
        size_x=s,
        size_y=s,
        net_name=net,
    )


def test_strip_net_prefix_and_unconnected() -> None:
    assert strip_net_prefix("/GND") == "GND"
    assert strip_net_prefix("/Power/5V") == "5V"
    assert strip_net_prefix("SDA") == "SDA"
    assert is_unconnected_net("") is True
    assert is_unconnected_net("unconnected-(J1-Pin_3-Pad3)") is True
    assert is_unconnected_net("/VCC") is False


def test_default_labels_for_header() -> None:
    header = HeaderSnapshot(
        item_id="1",
        reference="J1",
        is_bottom_side=False,
        orientation_deg=0.0,
        pads=(
            _pad("1", 0.0, 0.0, "/Power/5V"),
            _pad("2", 0.0, 2.54, "/GND"),
            _pad("3", 0.0, 5.08, "unconnected-(J1-Pin_3-Pad3)"),
        ),
    )
    labels = default_labels_for_header(header, strip_prefix=True, skip_unconnected=True)
    assert labels == {"1": "5V", "2": "GND", "3": ""}


def test_single_row_vertical_right_and_left() -> None:
    header = HeaderSnapshot(
        item_id="1",
        reference="J1",
        is_bottom_side=False,
        orientation_deg=0.0,
        pads=(
            _pad("1", 10.0, 0.0, "GND", size_mm=2.0),
            _pad("2", 10.0, 2.54, "VCC", size_mm=2.0),
        ),
    )
    offset = to_nm(1.0, Unit.MM)
    right = compute_header_labels(
        header,
        {"1": "GND", "2": "VCC"},
        side_override=LabelSide.RIGHT,
        offset_nm=offset,
    )
    assert len(right) == 2
    # Pad right edge is 11.0 + 1.0 offset = 12.0 mm, vertically centered on pad Y.
    assert [from_nm(s.position.x, Unit.MM) for s in right] == pytest.approx([12.0, 12.0])
    assert [from_nm(s.position.y, Unit.MM) for s in right] == pytest.approx([0.0, 2.54])
    assert all(s.justify is TextJustify.LEFT for s in right)
    assert all(s.orientation_deg == 0.0 for s in right)

    left = compute_header_labels(
        header,
        {"1": "GND", "2": "VCC"},
        side_override=LabelSide.LEFT,
        offset_nm=offset,
    )
    # Pad left edge is 9.0 - 1.0 offset = 8.0 mm.
    assert [from_nm(s.position.x, Unit.MM) for s in left] == pytest.approx([8.0, 8.0])
    assert all(s.justify is TextJustify.RIGHT for s in left)


def test_single_row_horizontal_auto_top_perpendicular() -> None:
    header = HeaderSnapshot(
        item_id="1",
        reference="J2",
        is_bottom_side=False,
        orientation_deg=0.0,
        pads=(
            _pad("1", 0.0, 20.0, "TX", size_mm=2.0),
            _pad("2", 2.54, 20.0, "RX", size_mm=2.0),
        ),
    )
    specs = compute_header_labels(
        header,
        {"1": "TX", "2": "RX"},
        side_override=LabelSide.AUTO,
        orientation_mode=LabelOrientationMode.AUTO,
        offset_nm=to_nm(1.0, Unit.MM),
    )
    assert [from_nm(s.position.x, Unit.MM) for s in specs] == pytest.approx([0.0, 2.54])
    # Pad top edge is 19.0 - 1.0 offset = 18.0 mm.
    assert [from_nm(s.position.y, Unit.MM) for s in specs] == pytest.approx([18.0, 18.0])
    assert all(s.orientation_deg == 90.0 for s in specs)


def test_dual_row_vertical_places_labels_outward() -> None:
    header = HeaderSnapshot(
        item_id="1",
        reference="J3",
        is_bottom_side=False,
        orientation_deg=0.0,
        pads=(
            _pad("1", 10.0, 0.0, "A", size_mm=2.0),
            _pad("2", 12.54, 0.0, "B", size_mm=2.0),
            _pad("3", 10.0, 2.54, "C", size_mm=2.0),
            _pad("4", 12.54, 2.54, "D", size_mm=2.0),
        ),
    )
    specs = compute_header_labels(
        header,
        {"1": "A", "2": "B", "3": "C", "4": "D"},
        offset_nm=to_nm(1.0, Unit.MM),
    )
    by_text = {s.text: s for s in specs}
    assert from_nm(by_text["A"].position.x, Unit.MM) == pytest.approx(8.0)
    assert by_text["A"].justify is TextJustify.RIGHT
    assert from_nm(by_text["B"].position.x, Unit.MM) == pytest.approx(14.54)
    assert by_text["B"].justify is TextJustify.LEFT


def test_layer_modes_and_mirroring() -> None:
    assert resolve_layers(LabelLayerMode.AUTO, is_bottom_side=False) == [(SilkLayer.F_SILKS, False)]
    assert resolve_layers(LabelLayerMode.AUTO, is_bottom_side=True) == [(SilkLayer.B_SILKS, True)]
    assert resolve_layers(LabelLayerMode.BOTH, is_bottom_side=False) == [
        (SilkLayer.F_SILKS, False),
        (SilkLayer.B_SILKS, True),
    ]

    header = HeaderSnapshot(
        item_id="1",
        reference="J4",
        is_bottom_side=False,
        orientation_deg=0.0,
        pads=(_pad("1", 0.0, 0.0, "GND"),),
    )
    specs = compute_header_labels(
        header,
        {"1": "GND"},
        layer_mode=LabelLayerMode.BOTH,
        orientation_mode=LabelOrientationMode.DEG_180,
    )
    assert len(specs) == 2
    assert {s.layer for s in specs} == {SilkLayer.F_SILKS, SilkLayer.B_SILKS}
    assert all(s.orientation_deg == 180.0 for s in specs)
    assert label_group_name("J4") == "kicad-toolkit:labels:J4"
