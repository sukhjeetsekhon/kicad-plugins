"""Tool 8: Pre-Fab Checklist & Board Stats."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..core.models import BoardStatsSnapshot, BoundingBox, ItemSnapshot, ItemTransform, Vec2
from ..core.units import Unit, from_nm

_JLC_PROMO_LIMIT_MM = 100.0


@dataclass(frozen=True)
class BoardStatsReport:
    """Human-ready summary of board geometry, assembly counts, and pre-fab warnings."""

    has_outline: bool
    width_mm: float
    height_mm: float
    area_cm2: float
    jlc_large_board: bool
    copper_layers: int
    total_footprints: int
    smd_count: int
    tht_count: int
    other_count: int
    top_count: int
    bottom_count: int
    assembly_hint: str
    missing_lcsc_refs: tuple[str, ...]
    missing_lcsc_ids: tuple[str, ...]


def analyze_board_stats(snapshot: BoardStatsSnapshot) -> BoardStatsReport:
    """Compute pre-fab checklist metrics from a `BoardStatsSnapshot`."""
    if snapshot.edge_bbox is not None:
        w_mm = from_nm(snapshot.edge_bbox.width, Unit.MM)
        h_mm = from_nm(snapshot.edge_bbox.height, Unit.MM)
        area_cm2 = (w_mm * h_mm) / 100.0
        has_outline = True
        jlc_large = w_mm > _JLC_PROMO_LIMIT_MM or h_mm > _JLC_PROMO_LIMIT_MM
    else:
        w_mm = 0.0
        h_mm = 0.0
        area_cm2 = 0.0
        has_outline = False
        jlc_large = False

    smd = sum(1 for f in snapshot.footprints if f.mount_type == "SMD")
    tht = sum(1 for f in snapshot.footprints if f.mount_type == "THT")
    other = len(snapshot.footprints) - smd - tht
    top = sum(1 for f in snapshot.footprints if f.side == "F")
    bottom = sum(1 for f in snapshot.footprints if f.side == "B")

    if top > 0 and bottom > 0:
        hint = "2-sided (Standard PCBA)"
    elif top > 0 or bottom > 0:
        hint = "1-sided (Economic PCBA)"
    else:
        hint = "Empty"

    missing = sorted(
        (f for f in snapshot.footprints if not f.lcsc.strip()),
        key=lambda f: f.reference,
    )
    return BoardStatsReport(
        has_outline=has_outline,
        width_mm=w_mm,
        height_mm=h_mm,
        area_cm2=area_cm2,
        jlc_large_board=jlc_large,
        copper_layers=snapshot.copper_layers,
        total_footprints=len(snapshot.footprints),
        smd_count=smd,
        tht_count=tht,
        other_count=other,
        top_count=top,
        bottom_count=bottom,
        assembly_hint=hint,
        missing_lcsc_refs=tuple(f.reference for f in missing),
        missing_lcsc_ids=tuple(f.item_id for f in missing),
    )


def compute_corner_mounting_holes(
    items: Sequence[ItemSnapshot],
    edge_bbox: BoundingBox,
    inset_x_nm: int,
    inset_y_nm: int,
) -> list[ItemTransform]:
    """Snap up to 4 selected mounting holes to their nearest inset Edge.Cuts corners."""
    if not items:
        return []
    corners = [
        Vec2(edge_bbox.min_x + inset_x_nm, edge_bbox.min_y + inset_y_nm),
        Vec2(edge_bbox.max_x - inset_x_nm, edge_bbox.min_y + inset_y_nm),
        Vec2(edge_bbox.min_x + inset_x_nm, edge_bbox.max_y - inset_y_nm),
        Vec2(edge_bbox.max_x - inset_x_nm, edge_bbox.max_y - inset_y_nm),
    ]
    available = list(corners)
    transforms: list[ItemTransform] = []
    for item in items[:4]:
        best_idx = min(
            range(len(available)),
            key=lambda idx: (
                (item.position.x - available[idx].x) ** 2
                + (item.position.y - available[idx].y) ** 2
            ),
        )
        target = available.pop(best_idx)
        transforms.append(ItemTransform(item.item_id, target, item.orientation_deg))
    return transforms


def compute_center_on_board(
    items: Sequence[ItemSnapshot],
    edge_bbox: BoundingBox,
) -> list[ItemTransform]:
    """Move selected footprint(s) so their group center aligns with the board center."""
    if not items:
        return []
    min_x = min(i.bbox.min_x for i in items)
    min_y = min(i.bbox.min_y for i in items)
    max_x = max(i.bbox.max_x for i in items)
    max_y = max(i.bbox.max_y for i in items)
    cur_cx = round((min_x + max_x) / 2)
    cur_cy = round((min_y + max_y) / 2)
    bc = edge_bbox.center
    dx = bc.x - cur_cx
    dy = bc.y - cur_cy
    return [
        ItemTransform(i.item_id, Vec2(i.position.x + dx, i.position.y + dy), i.orientation_deg)
        for i in items
    ]
