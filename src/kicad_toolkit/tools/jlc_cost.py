"""Tool 4: JLCPCB BOM Cost Estimator.

Groups PCB footprints by LCSC part number, applies quantity price breaks, adds
Extended part feeder loading fees ($3.00 default per unique Extended part) and
optional solder-joint placement fees, highlights low/out-of-stock parts, and
exports clean CSV summaries.
"""

from __future__ import annotations

import csv
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from ..core.jlc_client import JlcPartInfo
from ..core.models import BomFootprint


class AssemblyTier(str, Enum):
    """JLCPCB PCBA tier used to estimate Setup, Stencil, and Nitrogen fees."""

    AUTO = "auto"  # 1-sided -> Economic, 2-sided -> Standard
    ECONOMIC = "economic"
    STANDARD = "standard"


# Empirical JLCPCB per-order defaults (single side).
ECONOMIC_SETUP_FEE = 8.24
STANDARD_SETUP_FEE = 25.00
BASE_STENCIL_FEE = 1.55
BASE_NITROGEN_FEE = 0.91


def estimate_pcba_fees(tier: AssemblyTier, sides_used: int) -> tuple[str, float, float, float]:
    """Return `(effective_tier_label, setup_fee, stencil_fee, nitrogen_fee)`.

    Stencil and Nitrogen reflow scale linearly with the number of populated
    sides (1x for single-sided, 2x for double-sided).
    """
    sides = max(0, min(2, int(sides_used)))
    if sides == 0:
        return ("None", 0.0, 0.0, 0.0)

    if tier is AssemblyTier.AUTO:
        effective = "Standard" if sides >= 2 else "Economic"
    elif tier is AssemblyTier.STANDARD:
        effective = "Standard"
    else:
        effective = "Economic"

    setup = STANDARD_SETUP_FEE if effective == "Standard" else ECONOMIC_SETUP_FEE
    stencil = BASE_STENCIL_FEE * sides
    nitrogen = BASE_NITROGEN_FEE * sides
    return (effective, setup, stencil, nitrogen)


@dataclass(frozen=True)
class ManualOverride:
    """User-entered fallback/override for a specific LCSC part."""

    unit_price: float | None = None
    part_type: str | None = None  # "Basic", "Preferred", or "Extended"


@dataclass(frozen=True)
class BomGroup:
    """Aggregated footprints sharing the same LCSC code."""

    lcsc: str
    value: str
    references: tuple[str, ...]
    item_ids: tuple[str, ...]
    pads_per_board: int
    sides: tuple[str, ...] = ("F",)

    @property
    def qty_per_board(self) -> int:
        return len(self.references)


@dataclass(frozen=True)
class BomCostLine:
    """Cost breakdown for one unique LCSC line item."""

    group: BomGroup
    part_type: str
    stock: int
    total_qty: int
    unit_price: float
    parts_cost: float
    feeder_fee: float
    joint_fee: float
    low_stock: bool
    out_of_stock: bool
    dnp: bool = False

    @property
    def line_total(self) -> float:
        return self.parts_cost + self.feeder_fee + self.joint_fee


@dataclass(frozen=True)
class BomCostEstimate:
    """Full BOM + Economic PCBA cost estimate across all grouped LCSC parts."""

    boards: int
    lines: tuple[BomCostLine, ...]
    missing_lcsc_refs: tuple[str, ...]
    parts_subtotal: float
    feeder_fee_total: float
    extended_part_count: int
    joint_fee_total: float
    setup_fee: float
    stencil_fee: float
    nitrogen_fee: float
    grand_total: float
    dnp_count: int = 0
    active_sides: int = 1
    effective_tier: str = "Economic"

    @property
    def per_board_cost(self) -> float:
        return self.grand_total / self.boards if self.boards > 0 else 0.0


def group_bom_footprints(
    footprints: Sequence[BomFootprint],
) -> tuple[list[BomGroup], list[str]]:
    """Group BOM footprints by LCSC ID and collect refs missing an LCSC ID."""
    grouped: dict[str, list[BomFootprint]] = {}
    missing_refs: list[str] = []

    for fp in footprints:
        if fp.exclude_from_bom:
            continue
        code = fp.lcsc.strip().upper()
        if not code:
            missing_refs.append(fp.reference)
            continue
        grouped.setdefault(code, []).append(fp)

    groups: list[BomGroup] = []
    for code in sorted(grouped):
        fps = sorted(grouped[code], key=lambda f: f.reference)
        value = next((f.value for f in fps if f.value), "")
        groups.append(
            BomGroup(
                lcsc=code,
                value=value,
                references=tuple(f.reference for f in fps),
                item_ids=tuple(f.item_id for f in fps),
                pads_per_board=sum(f.pad_count for f in fps),
                sides=tuple(sorted({f.side for f in fps})),
            )
        )
    missing_refs.sort()
    return groups, missing_refs


def compute_bom_cost_estimate(
    groups: Sequence[BomGroup],
    missing_lcsc_refs: Sequence[str],
    part_info_map: Mapping[str, JlcPartInfo],
    *,
    boards: int = 5,
    extended_fee: float = 3.00,
    include_joint_fee: bool = False,
    joint_rate: float = 0.0017,
    include_pcba_fees: bool = False,
    setup_fee: float = 8.24,
    stencil_fee: float = 1.55,
    include_nitrogen_fee: bool = False,
    nitrogen_fee: float = 0.91,
    overrides: Mapping[str, ManualOverride] | None = None,
    dnp_codes: set[str] | frozenset[str] | None = None,
) -> BomCostEstimate:
    """Compute the full JLCPCB BOM cost estimate for `boards` boards."""
    qty_boards = max(1, int(boards))
    override_map = overrides or {}
    dnp_set = {c.strip().upper() for c in (dnp_codes or set())}
    lines: list[BomCostLine] = []

    parts_subtotal = 0.0
    feeder_fee_total = 0.0
    extended_count = 0
    joint_fee_total = 0.0
    dnp_count = 0

    for group in groups:
        info = part_info_map.get(group.lcsc)
        override = override_map.get(group.lcsc)
        total_qty = group.qty_per_board * qty_boards
        is_dnp = group.lcsc.upper() in dnp_set

        if override and override.part_type:
            part_type = override.part_type
        elif info is not None:
            part_type = info.part_type
        else:
            part_type = "Unknown"

        if override and override.unit_price is not None:
            unit_price = override.unit_price
        elif info is not None:
            unit_price = info.unit_price_for_qty(total_qty)
        else:
            unit_price = 0.0

        stock = info.stock if info is not None else 0
        has_info = info is not None or (override is not None and override.unit_price is not None)
        out_of_stock = not is_dnp and has_info and info is not None and stock <= 0
        low_stock = not is_dnp and has_info and info is not None and 0 < stock < total_qty

        if is_dnp:
            dnp_count += 1
            parts_cost = 0.0
            feeder_fee = 0.0
            joint_fee = 0.0
        else:
            parts_cost = unit_price * total_qty
            is_extended = part_type == "Extended"
            feeder_fee = extended_fee if is_extended else 0.0
            joint_fee = (
                (group.pads_per_board * qty_boards * joint_rate) if include_joint_fee else 0.0
            )
            if is_extended:
                extended_count += 1
            parts_subtotal += parts_cost
            feeder_fee_total += feeder_fee
            joint_fee_total += joint_fee

        lines.append(
            BomCostLine(
                group=group,
                part_type=part_type,
                stock=stock,
                total_qty=total_qty,
                unit_price=unit_price,
                parts_cost=parts_cost,
                feeder_fee=feeder_fee,
                joint_fee=joint_fee,
                low_stock=low_stock,
                out_of_stock=out_of_stock,
                dnp=is_dnp,
            )
        )

    # Sort placed Extended items first, then other placed parts, then DNP items.
    rank = {"Extended": 0, "Unknown": 1, "Preferred": 2, "Basic": 3}
    lines.sort(
        key=lambda ln: (
            1 if ln.dnp else 0,
            rank.get(ln.part_type, 1),
            -ln.line_total,
            ln.group.lcsc,
        )
    )

    has_placed_parts = any(not ln.dnp for ln in lines)
    placed_sides = sorted({s for ln in lines if not ln.dnp for s in ln.group.sides})
    active_sides = len(placed_sides) if has_placed_parts else 0
    effective_tier = "Standard" if active_sides >= 2 else ("Economic" if active_sides else "None")

    applied_setup = setup_fee if (include_pcba_fees and has_placed_parts) else 0.0
    applied_stencil = stencil_fee if (include_pcba_fees and has_placed_parts) else 0.0
    applied_nitrogen = (
        nitrogen_fee if (include_pcba_fees and include_nitrogen_fee and has_placed_parts) else 0.0
    )

    grand_total = (
        parts_subtotal
        + feeder_fee_total
        + joint_fee_total
        + applied_setup
        + applied_stencil
        + applied_nitrogen
    )
    return BomCostEstimate(
        boards=qty_boards,
        lines=tuple(lines),
        missing_lcsc_refs=tuple(missing_lcsc_refs),
        parts_subtotal=parts_subtotal,
        feeder_fee_total=feeder_fee_total,
        extended_part_count=extended_count,
        joint_fee_total=joint_fee_total,
        setup_fee=applied_setup,
        stencil_fee=applied_stencil,
        nitrogen_fee=applied_nitrogen,
        grand_total=grand_total,
        dnp_count=dnp_count,
        active_sides=active_sides,
        effective_tier=effective_tier,
    )


def export_estimate_csv(estimate: BomCostEstimate, path: Path) -> None:
    """Write a clean CSV report of the JLCPCB BOM cost estimate."""
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "Place",
                "LCSC",
                "Value",
                "References",
                "Type",
                "Stock",
                "Qty/Board",
                "Total Qty",
                "Unit Price ($)",
                "Parts Cost ($)",
                "Feeder Fee ($)",
                "Joint Fee ($)",
                "Line Total ($)",
            ]
        )
        for ln in estimate.lines:
            writer.writerow(
                [
                    "DNP" if ln.dnp else "Yes",
                    ln.group.lcsc,
                    ln.group.value,
                    " ".join(ln.group.references),
                    ln.part_type,
                    ln.stock,
                    ln.group.qty_per_board,
                    ln.total_qty,
                    f"{ln.unit_price:.5f}",
                    f"{ln.parts_cost:.4f}",
                    f"{ln.feeder_fee:.2f}",
                    f"{ln.joint_fee:.4f}",
                    f"{ln.line_total:.4f}",
                ]
            )
        writer.writerow([])
        writer.writerow(["Boards", estimate.boards])
        writer.writerow(["DNP Parts", estimate.dnp_count])
        writer.writerow(["Parts Subtotal ($)", f"{estimate.parts_subtotal:.4f}"])
        writer.writerow(["Extended Parts", estimate.extended_part_count])
        writer.writerow(["Extended Feeder Fees ($)", f"{estimate.feeder_fee_total:.2f}"])
        writer.writerow(["SMT Assembly / Joint Fees ($)", f"{estimate.joint_fee_total:.4f}"])
        writer.writerow(["Setup Fee ($)", f"{estimate.setup_fee:.2f}"])
        writer.writerow(["Stencil Fee ($)", f"{estimate.stencil_fee:.2f}"])
        writer.writerow(["Nitrogen Reflow Fee ($)", f"{estimate.nitrogen_fee:.2f}"])
        writer.writerow(["Estimated PCBA Total ($)", f"{estimate.grand_total:.4f}"])
        writer.writerow(["Per Board ($)", f"{estimate.per_board_cost:.4f}"])
        if estimate.missing_lcsc_refs:
            writer.writerow(["Missing LCSC Refs", " ".join(estimate.missing_lcsc_refs)])


@dataclass(frozen=True)
class SwapCandidate:
    """In-stock Basic or Preferred replacement candidate with savings math."""

    info: JlcPartInfo
    unit_price: float
    new_parts_cost: float
    savings: float


def rank_swap_candidates(
    current_line: BomCostLine,
    candidates: Sequence[JlcPartInfo],
) -> list[SwapCandidate]:
    """Filter and rank in-stock Basic/Preferred swaps by highest cost savings."""
    current_cost = current_line.parts_cost + current_line.feeder_fee
    current_code = current_line.group.lcsc.upper()
    total_qty = current_line.total_qty

    ranked: list[SwapCandidate] = []
    for cand in candidates:
        if cand.lcsc.upper() == current_code:
            continue
        if cand.part_type not in ("Basic", "Preferred"):
            continue
        if cand.stock <= 0:
            continue
        unit_price = cand.unit_price_for_qty(total_qty)
        new_parts_cost = unit_price * total_qty
        savings = current_cost - new_parts_cost
        ranked.append(
            SwapCandidate(
                info=cand,
                unit_price=unit_price,
                new_parts_cost=new_parts_cost,
                savings=savings,
            )
        )

    ranked.sort(key=lambda c: (-c.savings, -c.info.stock, c.info.lcsc))
    return ranked
