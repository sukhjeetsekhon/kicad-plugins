"""Tool 3: Header Pin Silkscreen Labeler.

Generates silkscreen text labels aligned and centered directly with each pad of
a selected 1-row or 2-row header footprint.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import Enum

from ..core.models import (
    BoardTextSpec,
    HeaderSnapshot,
    PadSnapshot,
    SilkLayer,
    TextJustify,
    Vec2,
)

# Tolerance (nm) used when clustering pads into rows/columns (0.25 mm).
_CLUSTER_TOL_NM = 250_000


class LabelLayerMode(str, Enum):
    """Which silkscreen layer(s) receive the generated pin labels."""

    AUTO = "auto"  # Match footprint side (F.SilkS for top, B.SilkS for bottom)
    FRONT = "front"  # F.SilkS only
    BACK = "back"  # B.SilkS only (mirrored)
    BOTH = "both"  # Both F.SilkS and B.SilkS


class LabelSide(str, Enum):
    """Side of a single-row header where labels are placed."""

    AUTO = "auto"  # Right for vertical rows, Top for horizontal rows
    LEFT = "left"
    RIGHT = "right"
    TOP = "top"
    BOTTOM = "bottom"


class LabelOrientationMode(str, Enum):
    """Text orientation relative to the header pads."""

    AUTO = "auto"  # Perpendicular / outward-readable from the pin row
    DEG_0 = "0"
    DEG_90 = "90"
    DEG_NEG_90 = "-90"
    DEG_180 = "180"


def strip_net_prefix(net_name: str) -> str:
    """Strip hierarchical sheet prefixes like '/Power/5V' -> '5V'."""
    cleaned = net_name.strip()
    if "/" in cleaned:
        cleaned = cleaned.rsplit("/", 1)[-1].strip()
    return cleaned


def is_unconnected_net(net_name: str) -> bool:
    """Return True if a KiCad net name represents an empty/unconnected pad."""
    lower = net_name.strip().lower()
    return not lower or lower.startswith("unconnected-(")


def label_group_name(reference: str) -> str:
    """Stable PCB group name used to cleanly replace a header's labels."""
    return f"kicad-toolkit:labels:{reference}"


def _cluster_coords(values: Sequence[int], tol_nm: int = _CLUSTER_TOL_NM) -> list[int]:
    """Group nearby integer coordinates and return each cluster's mean."""
    if not values:
        return []
    ordered = sorted(values)
    clusters: list[list[int]] = [[ordered[0]]]
    for val in ordered[1:]:
        if val - clusters[-1][-1] <= tol_nm:
            clusters[-1].append(val)
        else:
            clusters.append([val])
    return [round(sum(c) / len(c)) for c in clusters]


def _closest_cluster_index(value: int, centers: Sequence[int]) -> int:
    return min(range(len(centers)), key=lambda idx: abs(value - centers[idx]))


def resolve_layers(mode: LabelLayerMode, is_bottom_side: bool) -> list[tuple[SilkLayer, bool]]:
    """Return list of (SilkLayer, mirrored) pairs to generate."""
    if mode is LabelLayerMode.FRONT:
        return [(SilkLayer.F_SILKS, False)]
    if mode is LabelLayerMode.BACK:
        return [(SilkLayer.B_SILKS, True)]
    if mode is LabelLayerMode.BOTH:
        return [(SilkLayer.F_SILKS, False), (SilkLayer.B_SILKS, True)]
    # LabelLayerMode.AUTO
    if is_bottom_side:
        return [(SilkLayer.B_SILKS, True)]
    return [(SilkLayer.F_SILKS, False)]


def _assign_pad_sides(
    pads: Sequence[PadSnapshot],
    side_override: LabelSide = LabelSide.AUTO,
) -> dict[str, LabelSide]:
    """Classify each pad as belonging to LEFT/RIGHT (vertical) or TOP/BOTTOM (horizontal).

    - 2-row headers automatically place labels outward from each row.
    - 1-row headers honor `side_override` (with `AUTO` picking RIGHT for vertical,
      TOP for horizontal).
    """
    if not pads:
        return {}

    x_clusters = _cluster_coords([p.position.x for p in pads])
    y_clusters = _cluster_coords([p.position.y for p in pads])

    x_span = max(p.position.x for p in pads) - min(p.position.x for p in pads)
    y_span = max(p.position.y for p in pads) - min(p.position.y for p in pads)
    is_vertical = y_span >= x_span

    # Dual-row detection: exactly 2 clusters along the minor axis.
    if is_vertical and len(x_clusters) == 2:
        return {
            p.number: (
                LabelSide.LEFT if _closest_cluster_index(p.position.x, x_clusters) == 0
                else LabelSide.RIGHT
            )
            for p in pads
        }
    if not is_vertical and len(y_clusters) == 2:
        return {
            p.number: (
                LabelSide.TOP if _closest_cluster_index(p.position.y, y_clusters) == 0
                else LabelSide.BOTTOM
            )
            for p in pads
        }

    # Single-row (or fallback): use override or sensible default.
    if side_override is LabelSide.AUTO:
        chosen = LabelSide.RIGHT if is_vertical else LabelSide.TOP
    else:
        chosen = side_override
    return {p.number: chosen for p in pads}


def _side_position_and_style(
    pad: PadSnapshot,
    side: LabelSide,
    offset_nm: int,
    orientation_mode: LabelOrientationMode,
    mirrored: bool,
) -> tuple[Vec2, float, TextJustify]:
    """Compute anchor position, rotation angle (deg), and justification for a pad label."""
    half_x = round(pad.size_x / 2)
    half_y = round(pad.size_y / 2)

    if side is LabelSide.RIGHT:
        pos = Vec2(pad.position.x + half_x + offset_nm, pad.position.y)
        auto_angle = 0.0
        justify = TextJustify.RIGHT if mirrored else TextJustify.LEFT
    elif side is LabelSide.LEFT:
        pos = Vec2(pad.position.x - half_x - offset_nm, pad.position.y)
        auto_angle = 0.0
        justify = TextJustify.LEFT if mirrored else TextJustify.RIGHT
    elif side is LabelSide.TOP:
        pos = Vec2(pad.position.x, pad.position.y - half_y - offset_nm)
        auto_angle = 90.0
        justify = TextJustify.RIGHT if mirrored else TextJustify.LEFT
    else:  # LabelSide.BOTTOM
        pos = Vec2(pad.position.x, pad.position.y + half_y + offset_nm)
        auto_angle = 90.0
        justify = TextJustify.LEFT if mirrored else TextJustify.RIGHT

    if orientation_mode is LabelOrientationMode.AUTO:
        angle = auto_angle
    else:
        angle = float(orientation_mode.value)

    return pos, angle, justify


def default_labels_for_header(
    header: HeaderSnapshot,
    *,
    strip_prefix: bool = True,
    skip_unconnected: bool = True,
) -> dict[str, str]:
    """Build default `{pad_number: label_text}` mapping from a header's nets."""
    labels: dict[str, str] = {}
    for pad in header.pads:
        if skip_unconnected and is_unconnected_net(pad.net_name):
            labels[pad.number] = ""
            continue
        text = strip_net_prefix(pad.net_name) if strip_prefix else pad.net_name.strip()
        labels[pad.number] = text
    return labels


def compute_header_labels(
    header: HeaderSnapshot,
    label_map: Mapping[str, str],
    *,
    layer_mode: LabelLayerMode = LabelLayerMode.AUTO,
    side_override: LabelSide = LabelSide.AUTO,
    orientation_mode: LabelOrientationMode = LabelOrientationMode.AUTO,
    offset_nm: int = 1_000_000,
    height_nm: int = 1_000_000,
    thickness_nm: int = 150_000,
) -> list[BoardTextSpec]:
    """Compute silkscreen `BoardTextSpec` items aligned with each labeled pad."""
    sides = _assign_pad_sides(header.pads, side_override=side_override)
    layers = resolve_layers(layer_mode, is_bottom_side=header.is_bottom_side)

    specs: list[BoardTextSpec] = []
    for pad in header.pads:
        text = label_map.get(pad.number, "").strip()
        if not text:
            continue
        side = sides[pad.number]
        for layer, mirrored in layers:
            pos, angle, justify = _side_position_and_style(
                pad=pad,
                side=side,
                offset_nm=offset_nm,
                orientation_mode=orientation_mode,
                mirrored=mirrored,
            )
            specs.append(
                BoardTextSpec(
                    text=text,
                    position=pos,
                    layer=layer,
                    orientation_deg=angle,
                    height_nm=height_nm,
                    thickness_nm=thickness_nm,
                    justify=justify,
                    mirrored=mirrored,
                )
            )
    return specs
