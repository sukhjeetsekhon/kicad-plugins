"""Tool 12: Sequential Silkscreen Footprint Labels (e.g. 1 2 3 4 5, LED1..LED5)."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from enum import Enum

from ..core.models import BoardTextSpec, ItemSnapshot, TextJustify, Vec2
from .header_labels import LabelLayerMode, resolve_layers

_REF_NUM_RE = re.compile(r"(\d+)$")


class SeqOrder(str, Enum):
    """Order in which selected footprints receive sequential labels."""

    LEFT_TO_RIGHT = "l2r"
    RIGHT_TO_LEFT = "r2l"
    TOP_TO_BOTTOM = "t2b"
    BOTTOM_TO_TOP = "b2t"
    REFERENCE_NUMBER = "ref_num"


class SeqSide(str, Enum):
    """Side of each footprint bounding box where the label is placed."""

    ABOVE = "above"
    BELOW = "below"
    LEFT = "left"
    RIGHT = "right"
    CENTER = "center"


def generate_sequence_texts(
    count: int,
    *,
    start: int = 1,
    step: int = 1,
    prefix: str = "",
    suffix: str = "",
    zero_pad: int = 0,
) -> list[str]:
    """Generate `count` formatted numeric labels."""
    if count <= 0:
        return []
    labels: list[str] = []
    for i in range(count):
        num = start + i * step
        num_str = str(num).zfill(zero_pad) if zero_pad > 0 else str(num)
        labels.append(f"{prefix}{num_str}{suffix}")
    return labels


def parse_custom_list(raw: str) -> list[str]:
    """Parse a comma- or whitespace-separated custom label list."""
    return [tok.strip() for tok in re.split(r"[\s,]+", raw.strip()) if tok.strip()]


def seq_label_group_name(item_ids: Sequence[str]) -> str:
    """Stable PCB group name keyed by sorted footprint IDs for clean replacement."""
    digest = hashlib.sha1(",".join(sorted(item_ids)).encode("utf-8")).hexdigest()[:8]
    return f"kicad-toolkit:seq:{digest}"


def _ref_key(item: ItemSnapshot) -> tuple[int, int, str]:
    match = _REF_NUM_RE.search(item.reference.strip())
    if match:
        return (0, int(match.group(1)), item.reference)
    return (1, 0, item.reference)


def _sort_items(items: Sequence[ItemSnapshot], order: SeqOrder) -> list[ItemSnapshot]:
    if order is SeqOrder.LEFT_TO_RIGHT:
        return sorted(items, key=lambda i: (i.bbox.center.x, i.bbox.center.y, i.reference))
    if order is SeqOrder.RIGHT_TO_LEFT:
        return sorted(items, key=lambda i: (-i.bbox.center.x, i.bbox.center.y, i.reference))
    if order is SeqOrder.TOP_TO_BOTTOM:
        return sorted(items, key=lambda i: (i.bbox.center.y, i.bbox.center.x, i.reference))
    if order is SeqOrder.BOTTOM_TO_TOP:
        return sorted(items, key=lambda i: (-i.bbox.center.y, i.bbox.center.x, i.reference))
    return sorted(items, key=_ref_key)


def compute_seq_labels(
    items: Sequence[ItemSnapshot],
    labels: Sequence[str],
    *,
    order: SeqOrder = SeqOrder.LEFT_TO_RIGHT,
    side: SeqSide = SeqSide.ABOVE,
    offset_nm: int = 1_000_000,
    layer_mode: LabelLayerMode = LabelLayerMode.AUTO,
    orientation_deg: float = 0.0,
    height_nm: int = 1_000_000,
    thickness_nm: int = 150_000,
    is_bottom_map: Mapping[str, bool] | None = None,
) -> list[BoardTextSpec]:
    """Compute silkscreen `BoardTextSpec` items placed next to each footprint."""
    if not items or not labels:
        return []

    ordered = _sort_items(items, order)
    bottom_lookup = is_bottom_map or {}
    specs: list[BoardTextSpec] = []

    for item, text in zip(ordered, labels, strict=False):
        clean = text.strip()
        if not clean:
            continue
        bb = item.bbox
        c = bb.center
        if side is SeqSide.ABOVE:
            pos = Vec2(c.x, bb.min_y - offset_nm)
            base_justify = TextJustify.CENTER
        elif side is SeqSide.BELOW:
            pos = Vec2(c.x, bb.max_y + offset_nm)
            base_justify = TextJustify.CENTER
        elif side is SeqSide.LEFT:
            pos = Vec2(bb.min_x - offset_nm, c.y)
            base_justify = TextJustify.RIGHT
        elif side is SeqSide.RIGHT:
            pos = Vec2(bb.max_x + offset_nm, c.y)
            base_justify = TextJustify.LEFT
        else:
            pos = c
            base_justify = TextJustify.CENTER

        layers = resolve_layers(layer_mode, is_bottom_side=bottom_lookup.get(item.item_id, False))
        for layer, mirrored in layers:
            justify = base_justify
            if mirrored:
                if base_justify is TextJustify.LEFT:
                    justify = TextJustify.RIGHT
                elif base_justify is TextJustify.RIGHT:
                    justify = TextJustify.LEFT
            specs.append(
                BoardTextSpec(
                    text=clean,
                    position=pos,
                    layer=layer,
                    orientation_deg=orientation_deg,
                    height_nm=height_nm,
                    thickness_nm=thickness_nm,
                    justify=justify,
                    mirrored=mirrored,
                )
            )
    return specs
