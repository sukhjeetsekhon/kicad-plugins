"""Unit tests for Tool 12: Sequential Silkscreen Footprint Labels."""

from __future__ import annotations

import pytest

from conftest import make_item
from kicad_toolkit.core.models import SilkLayer, TextJustify
from kicad_toolkit.core.units import Unit, from_nm, to_nm
from kicad_toolkit.tools.header_labels import LabelLayerMode
from kicad_toolkit.tools.seq_labels import (
    SeqOrder,
    SeqSide,
    compute_seq_labels,
    generate_sequence_texts,
    parse_custom_list,
    seq_label_group_name,
)


def test_generate_sequence_and_custom_list() -> None:
    assert generate_sequence_texts(5) == ["1", "2", "3", "4", "5"]
    assert generate_sequence_texts(3, start=0, step=2, prefix="CH", zero_pad=2) == [
        "CH00",
        "CH02",
        "CH04",
    ]
    assert parse_custom_list("PWR, TX  RX\nGND") == ["PWR", "TX", "RX", "GND"]


def test_compute_seq_labels_row_above_and_order() -> None:
    items = [
        make_item("3", "D3", x_mm=20.0, y_mm=10.0, w_mm=2.0, h_mm=2.0),
        make_item("1", "D1", x_mm=0.0, y_mm=10.0, w_mm=2.0, h_mm=2.0),
        make_item("2", "D2", x_mm=10.0, y_mm=10.0, w_mm=2.0, h_mm=2.0),
    ]
    labels = generate_sequence_texts(3)
    specs = compute_seq_labels(
        items,
        labels,
        order=SeqOrder.LEFT_TO_RIGHT,
        side=SeqSide.ABOVE,
        offset_nm=to_nm(1.0, Unit.MM),
    )
    assert [s.text for s in specs] == ["1", "2", "3"]
    assert [from_nm(s.position.x, Unit.MM) for s in specs] == pytest.approx([0.0, 10.0, 20.0])
    # Top edge is 9.0 - 1.0 offset = 8.0
    assert [from_nm(s.position.y, Unit.MM) for s in specs] == pytest.approx([8.0, 8.0, 8.0])
    assert all(s.justify is TextJustify.CENTER for s in specs)


def test_compute_seq_labels_back_mirroring_and_group_name() -> None:
    item = make_item("a", "D1", x_mm=5.0, y_mm=5.0, w_mm=2.0, h_mm=2.0)
    specs = compute_seq_labels(
        [item],
        ["1"],
        side=SeqSide.RIGHT,
        offset_nm=to_nm(1.0, Unit.MM),
        layer_mode=LabelLayerMode.AUTO,
        is_bottom_map={"a": True},
    )
    assert len(specs) == 1
    assert specs[0].layer is SilkLayer.B_SILKS
    assert specs[0].mirrored is True
    assert specs[0].justify is TextJustify.RIGHT
    assert seq_label_group_name(["b", "a"]) == seq_label_group_name(["a", "b"])
