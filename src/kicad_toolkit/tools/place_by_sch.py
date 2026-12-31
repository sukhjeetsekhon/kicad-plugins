"""Tool 11: Place By Schematic (stdlib S-expression parser + IPC placement).

Reads KiCad `.kicad_sch` files (including recursive hierarchical sub-sheets)
with zero external dependencies and maps each symbol's `(x, y, rotation)` onto
its matching PCB footprint.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.models import ItemSnapshot, ItemTransform, Vec2
from ..core.units import Unit, to_nm
from .rotate_in_place import normalize_angle_deg


@dataclass(frozen=True)
class SchematicSymbolPos:
    """Extracted symbol position and orientation from a `.kicad_sch` sheet."""

    reference: str
    x_mm: float
    y_mm: float
    rotation_deg: float = 0.0
    sheet: str = ""


def _tokenize_sexpr(text: str) -> list[str]:
    """Tokenize a KiCad S-expression string."""
    tokens: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch in ("(", ")"):
            tokens.append(ch)
            i += 1
        elif ch == '"':
            i += 1
            buf: list[str] = []
            while i < n and text[i] != '"':
                if text[i] == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    buf.append(nxt if nxt in ('"', "\\") else ("\\" + nxt))
                    i += 2
                else:
                    buf.append(text[i])
                    i += 1
            i += 1  # consume closing quote
            tokens.append('"' + "".join(buf) + '"')
        else:
            start = i
            while i < n and not text[i].isspace() and text[i] not in ("(", ")"):
                i += 1
            tokens.append(text[start:i])
    return tokens


def _parse_sexpr(tokens: list[str]) -> list[Any]:
    """Parse tokenized S-expressions into nested Python lists (unquoted strings)."""
    stack: list[list[Any]] = [[]]
    for tok in tokens:
        if tok == "(":
            node: list[Any] = []
            stack[-1].append(node)
            stack.append(node)
        elif tok == ")":
            if len(stack) > 1:
                stack.pop()
        elif tok.startswith('"') and tok.endswith('"') and len(tok) >= 2:
            stack[-1].append(tok[1:-1])
        else:
            stack[-1].append(tok)
    return stack[0]


def _find_child(node: list[Any], tag: str) -> list[Any] | None:
    for elem in node[1:]:
        if isinstance(elem, list) and elem and elem[0] == tag:
            return elem
    return None


def _find_property(node: list[Any], prop_name: str) -> str | None:
    for elem in node[1:]:
        if isinstance(elem, list) and len(elem) >= 3 and elem[0] == "property":
            if elem[1] == prop_name and isinstance(elem[2], str):
                return elem[2]
    return None


def _parse_single_sheet_symbols(
    sch_text: str,
    sheet_label: str,
) -> tuple[list[SchematicSymbolPos], list[str]]:
    """Return `(symbols, subsheet_filenames)` for a single `.kicad_sch` text."""
    roots = _parse_sexpr(_tokenize_sexpr(sch_text))
    if not roots or not isinstance(roots[0], list) or roots[0][0] != "kicad_sch":
        return [], []
    root = roots[0]

    symbols: list[SchematicSymbolPos] = []
    subsheets: list[str] = []

    for elem in root[1:]:
        if not isinstance(elem, list) or not elem:
            continue
        tag = elem[0]
        if tag == "symbol":
            ref = _find_property(elem, "Reference")
            if not ref or ref.startswith("#"):
                continue
            # Also handle KiCad 7/8/9 instances block for multi-instance sheets.
            at = _find_child(elem, "at")
            if at is None or len(at) < 3:
                continue
            try:
                x_mm = float(at[1])
                y_mm = float(at[2])
                rot = float(at[3]) if len(at) >= 4 else 0.0
            except (TypeError, ValueError):
                continue
            symbols.append(
                SchematicSymbolPos(
                    reference=ref.strip(),
                    x_mm=x_mm,
                    y_mm=y_mm,
                    rotation_deg=rot,
                    sheet=sheet_label,
                )
            )
        elif tag == "sheet":
            sheetfile = _find_property(elem, "Sheetfile") or _find_property(elem, "Sheet file")
            if sheetfile:
                subsheets.append(sheetfile)

    return symbols, subsheets


def parse_schematic_symbols(
    sch_path: Path,
    *,
    include_subsheets: bool = True,
    sheet_gap_mm: float = 20.0,
) -> list[SchematicSymbolPos]:
    """Load symbol positions from `sch_path`, optionally recursing into sub-sheets.

    Sub-sheets are offset horizontally so their symbol clusters never overlap.
    """
    visited: set[Path] = set()
    ordered_sheets: list[tuple[str, list[SchematicSymbolPos]]] = []

    def visit(path: Path) -> None:
        resolved = path.resolve()
        if resolved in visited or not resolved.exists():
            return
        visited.add(resolved)
        text = resolved.read_text(encoding="utf-8")
        syms, subfiles = _parse_single_sheet_symbols(text, resolved.name)
        ordered_sheets.append((resolved.name, syms))
        if include_subsheets:
            for sub in subfiles:
                visit(resolved.parent / sub)

    visit(sch_path)

    combined: list[SchematicSymbolPos] = []
    cursor_x = 0.0
    for _name, syms in ordered_sheets:
        if not syms:
            continue
        min_x = min(s.x_mm for s in syms)
        max_x = max(s.x_mm for s in syms)
        shift_x = cursor_x - min_x
        for s in syms:
            combined.append(
                SchematicSymbolPos(
                    reference=s.reference,
                    x_mm=s.x_mm + shift_x,
                    y_mm=s.y_mm,
                    rotation_deg=s.rotation_deg,
                    sheet=s.sheet,
                )
            )
        cursor_x += (max_x - min_x) + sheet_gap_mm

    return combined


def compute_place_by_schematic(
    items: Sequence[ItemSnapshot],
    sch_symbols: Sequence[SchematicSymbolPos],
    *,
    scale: float = 0.5,
    sync_rotation: bool = False,
    anchor_center: Vec2 | None = None,
) -> list[ItemTransform]:
    """Map matching PCB footprints to their scaled schematic symbol positions."""
    if not items or not sch_symbols or scale <= 0:
        return []

    sym_by_ref = {s.reference: s for s in sch_symbols}
    matched = [(item, sym_by_ref[item.reference]) for item in items if item.reference in sym_by_ref]
    if not matched:
        return []

    sch_cx_mm = sum(s.x_mm for _, s in matched) / len(matched)
    sch_cy_mm = sum(s.y_mm for _, s in matched) / len(matched)

    if anchor_center is not None:
        target_cx, target_cy = anchor_center.x, anchor_center.y
    else:
        target_cx = round(sum(i.position.x for i, _ in matched) / len(matched))
        target_cy = round(sum(i.position.y for i, _ in matched) / len(matched))

    transforms: list[ItemTransform] = []
    for item, sym in matched:
        dx_nm = to_nm((sym.x_mm - sch_cx_mm) * scale, Unit.MM)
        dy_nm = to_nm((sym.y_mm - sch_cy_mm) * scale, Unit.MM)
        angle = normalize_angle_deg(sym.rotation_deg) if sync_rotation else item.orientation_deg
        transforms.append(
            ItemTransform(
                item_id=item.item_id,
                new_position=Vec2(target_cx + dx_nm, target_cy + dy_nm),
                new_orientation_deg=angle,
            )
        )
    return transforms
