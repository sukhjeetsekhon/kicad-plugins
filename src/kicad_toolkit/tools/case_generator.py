"""Tool 14: Parametric 3D-printable PCB Case / Enclosure Generator.

Pure-Python geometry engine that:
1. Auto-detects mounting holes (standoffs), header rows, edge ports (USB/barrel/
   connectors), screw terminals, and silkscreen text regions from PCB metadata.
2. Builds watertight, manifold triangle meshes for the **bottom tray** and
   **top lid** (snap-fit lip or screw-together), including real through-hole
   cutouts on walls and lid plus selectable ventilation patterns.
3. Emits a clean parametric OpenSCAD (`.scad`) script alongside `.3mf`/`.stl`/`.obj`.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from ..core.mesh_export import MeshPart, TriIdx, Vec3f
from ..core.models import BoundingBox, Footprint3DInfo


class LidStyle(str, Enum):
    """How the top lid fastens to the bottom tray."""

    SNAP_FIT = "snap_fit"
    SCREW_TOGETHER = "screw_together"


class VentPattern(str, Enum):
    """Ventilation pattern cut into the top lid."""

    NONE = "none"
    SLOTS = "slots"
    ROUND_GRID = "round_grid"
    HEX_GRID = "hex_grid"


class CutoutKind(str, Enum):
    """Semantic category for an auto-detected or manual enclosure opening."""

    HEADER = "Header"
    PORT = "Port"
    TERMINAL = "Terminal"
    SILKSCREEN = "Silkscreen"
    LED = "LED"
    VENT = "Vent"


@dataclass(frozen=True)
class FootprintOutline:
    """Lightweight PCB footprint outline centered on `(0, 0)` in mm for preview."""

    reference: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float


@dataclass(frozen=True)
class CaseParams:
    """User-editable mechanical parameters for the enclosure (all in mm)."""

    board_w_mm: float = 50.0
    board_h_mm: float = 40.0
    wall_mm: float = 2.0
    clearance_mm: float = 0.5
    floor_mm: float = 2.0
    lid_thickness_mm: float = 2.0
    pcb_thickness_mm: float = 1.6
    standoff_height_mm: float = 4.0
    inner_height_mm: float = 10.0
    lid_style: LidStyle = LidStyle.SNAP_FIT
    vent_pattern: VentPattern = VentPattern.SLOTS
    side_vents: bool = False
    vent_x_mm: float = 0.0
    vent_y_mm: float = 0.0
    vent_w_mm: float = 0.0  # 0 = full inner width minus margin
    vent_h_mm: float = 0.0  # 0 = full inner height minus margin
    snap_lip_height_mm: float = 2.6
    snap_lip_clearance_mm: float = 0.2
    snap_bead_depth_mm: float = 0.45
    corner_radius_mm: float = 3.0
    chamfer_mm: float = 0.8


@dataclass(frozen=True)
class Standoff:
    """Mounting-hole standoff centered on PCB coordinates (0, 0) in mm."""

    x_mm: float
    y_mm: float
    outer_dia_mm: float
    hole_dia_mm: float
    reference: str = "MH"
    enabled: bool = True


@dataclass(frozen=True)
class CaseCutout:
    """Rectangular opening in the lid (`side='top'`) or one of the 4 side walls."""

    kind: CutoutKind
    side: str  # "top", "left", "right", "front" (-Y), "back" (+Y)
    x_mm: float  # center X (or along-wall pos) relative to PCB center
    y_mm: float  # center Y relative to PCB center (unused for front/back wall z)
    width_mm: float  # span along X (or along-wall width)
    height_mm: float  # span along Y (for top) or Z opening height (for side walls)
    z_bottom_mm: float = 0.0  # bottom of side-wall opening measured from PCB top surface
    label: str = ""
    enabled: bool = True


def _guess_screw_spec(footprint_name: str, w_mm: float, h_mm: float) -> tuple[float, float]:
    hay = footprint_name.lower()
    if "m2.5" in hay or "m2_5" in hay:
        return 2.6, 5.6
    if "m2" in hay:
        return 2.1, 4.8
    if "m4" in hay:
        return 4.2, 8.2
    if "m3" in hay:
        return 3.1, 6.4
    span = min(w_mm, h_mm)
    if span <= 4.5:
        return 2.1, 4.8
    if span >= 7.0:
        return 3.1, 6.4
    return 2.6, 5.6


def thread_spec_for_hole(hole_dia_mm: float) -> tuple[str, float, float, float]:
    """Return `(label, major_d, pitch, pilot_d)` for ISO metric screw sizes."""
    if hole_dia_mm <= 2.3:
        return "M2", 2.0, 0.4, 1.65
    if hole_dia_mm <= 2.8:
        return "M2.5", 2.5, 0.45, 2.1
    if hole_dia_mm <= 3.6:
        return "M3", 3.0, 0.5, 2.55
    return "M4", 4.0, 0.7, 3.35


def extract_footprint_outlines(
    footprints: Sequence[Footprint3DInfo],
    edge_bbox: BoundingBox | None,
) -> list[FootprintOutline]:
    """Convert PCB footprint snapshots into centered `(x, y, w, h)` mm outlines."""
    if edge_bbox is not None:
        cx_nm = edge_bbox.center.x
        cy_nm = edge_bbox.center.y
    elif footprints:
        cx_nm = (min(f.bbox.min_x for f in footprints) + max(f.bbox.max_x for f in footprints)) / 2
        cy_nm = (min(f.bbox.min_y for f in footprints) + max(f.bbox.max_y for f in footprints)) / 2
    else:
        return []
    outlines: list[FootprintOutline] = []
    for fp in footprints:
        rx = (fp.bbox.center.x - cx_nm) / 1_000_000
        ry = -(fp.bbox.center.y - cy_nm) / 1_000_000
        outlines.append(
            FootprintOutline(
                reference=fp.reference,
                x_mm=round(rx, 2),
                y_mm=round(ry, 2),
                width_mm=max(0.5, round(fp.bbox.width / 1_000_000, 2)),
                height_mm=max(0.5, round(fp.bbox.height / 1_000_000, 2)),
            )
        )
    return outlines


def auto_detect_case_features(
    footprints: Sequence[Footprint3DInfo],
    edge_bbox: BoundingBox | None,
    silkscreen_bboxes: Sequence[tuple[str, BoundingBox]] = (),
) -> tuple[float, float, list[Standoff], list[CaseCutout]]:
    """Detect PCB size, standoffs, headers, side ports, terminals, and silkscreen windows."""
    if edge_bbox is not None:
        bw = max(10.0, edge_bbox.width / 1_000_000)
        bh = max(10.0, edge_bbox.height / 1_000_000)
        cx_nm = edge_bbox.center.x
        cy_nm = edge_bbox.center.y
    elif footprints:
        min_x = min(fp.bbox.min_x for fp in footprints)
        min_y = min(fp.bbox.min_y for fp in footprints)
        max_x = max(fp.bbox.max_x for fp in footprints)
        max_y = max(fp.bbox.max_y for fp in footprints)
        bw = max(10.0, (max_x - min_x) / 1_000_000)
        bh = max(10.0, (max_y - min_y) / 1_000_000)
        cx_nm = (min_x + max_x) / 2.0
        cy_nm = (min_y + max_y) / 2.0
    else:
        return 50.0, 40.0, [], []

    standoffs: list[Standoff] = []
    cutouts: list[CaseCutout] = []
    edge_thresh = 6.0  # mm from board edge to treat a connector as a side port

    for fp in footprints:
        w_mm = max(0.5, fp.bbox.width / 1_000_000)
        h_mm = max(0.5, fp.bbox.height / 1_000_000)
        rx = (fp.bbox.center.x - cx_nm) / 1_000_000
        ry = -(fp.bbox.center.y - cy_nm) / 1_000_000  # flip KiCad Y-down -> 3D Y-up
        hay = f"{fp.reference} {fp.value} {fp.footprint_name} {fp.description}".lower()

        if any(k in hay for k in ("mountinghole", "mounting_hole", "mh")):
            hole_d, outer_d = _guess_screw_spec(fp.footprint_name, w_mm, h_mm)
            standoffs.append(
                Standoff(
                    x_mm=round(rx, 2),
                    y_mm=round(ry, 2),
                    outer_dia_mm=outer_d,
                    hole_dia_mm=hole_d,
                    reference=fp.reference,
                )
            )
            continue

        if any(k in hay for k in ("terminal", "mkds", "phoenix", "screw_term", "kf301")):
            side = _nearest_edge(rx, ry, bw, bh)
            cutouts.append(
                CaseCutout(
                    kind=CutoutKind.TERMINAL,
                    side="top",
                    x_mm=round(rx, 2),
                    y_mm=round(ry, 2),
                    width_mm=round(w_mm + 1.2, 2),
                    height_mm=round(h_mm + 1.2, 2),
                    label=f"{fp.reference} ({fp.value or 'Terminal'})",
                )
            )
            along = ry if side in ("left", "right") else rx
            span = (h_mm if side in ("left", "right") else w_mm) + 1.5
            cutouts.append(
                CaseCutout(
                    kind=CutoutKind.TERMINAL,
                    side=side,
                    x_mm=round(along, 2),
                    y_mm=0.0,
                    width_mm=round(span, 2),
                    height_mm=7.5,
                    z_bottom_mm=0.5,
                    label=f"{fp.reference} side ({side})",
                )
            )
            continue

        if any(k in hay for k in ("usb", "rj45", "hdmi", "barrel", "dcjack", "audio", "jack")):
            side = _nearest_edge(rx, ry, bw, bh)
            along = ry if side in ("left", "right") else rx
            span = (h_mm if side in ("left", "right") else w_mm) + 1.5
            cutouts.append(
                CaseCutout(
                    kind=CutoutKind.PORT,
                    side=side,
                    x_mm=round(along, 2),
                    y_mm=0.0,
                    width_mm=round(max(6.0, span), 2),
                    height_mm=5.5,
                    z_bottom_mm=0.0,
                    label=f"{fp.reference} port ({side})",
                )
            )
            continue

        if any(k in hay for k in ("led", "ws2812", "sk6812", "neopixel")):
            pad = 0.8
            cutouts.append(
                CaseCutout(
                    kind=CutoutKind.LED,
                    side="top",
                    x_mm=round(rx, 2),
                    y_mm=round(ry, 2),
                    width_mm=round(max(2.6, w_mm + pad), 2),
                    height_mm=round(max(2.6, h_mm + pad), 2),
                    label=f"{fp.reference} LED",
                    enabled=True,
                )
            )
            continue

        if any(k in hay for k in ("pinheader", "pinsocket", "header", "jst")):
            dist_left = (bw / 2.0) + rx
            dist_right = (bw / 2.0) - rx
            dist_front = (bh / 2.0) + ry
            dist_back = (bh / 2.0) - ry
            if min(dist_left, dist_right, dist_front, dist_back) <= edge_thresh and "jst" in hay:
                side = _nearest_edge(rx, ry, bw, bh)
                along = ry if side in ("left", "right") else rx
                span = (h_mm if side in ("left", "right") else w_mm) + 1.5
                cutouts.append(
                    CaseCutout(
                        kind=CutoutKind.PORT,
                        side=side,
                        x_mm=round(along, 2),
                        y_mm=0.0,
                        width_mm=round(span, 2),
                        height_mm=6.0,
                        z_bottom_mm=0.0,
                        label=f"{fp.reference} JST ({side})",
                    )
                )
            else:
                cutouts.append(
                    CaseCutout(
                        kind=CutoutKind.HEADER,
                        side="top",
                        x_mm=round(rx, 2),
                        y_mm=round(ry, 2),
                        width_mm=round(w_mm + 1.2, 2),
                        height_mm=round(h_mm + 1.2, 2),
                        label=f"{fp.reference} header",
                    )
                )

    for text_val, sbox in silkscreen_bboxes:
        if not text_val.strip():
            continue
        sw = max(2.0, sbox.width / 1_000_000)
        sh = max(1.5, sbox.height / 1_000_000)
        sx = (sbox.center.x - cx_nm) / 1_000_000
        sy = -(sbox.center.y - cy_nm) / 1_000_000
        cutouts.append(
            CaseCutout(
                kind=CutoutKind.SILKSCREEN,
                side="top",
                x_mm=round(sx, 2),
                y_mm=round(sy, 2),
                width_mm=round(sw + 1.2, 2),
                height_mm=round(sh + 1.0, 2),
                label=f"Text '{text_val[:18]}'",
                enabled=False,  # Opt-in so lid stays clean unless requested
            )
        )

    return round(bw, 2), round(bh, 2), standoffs, cutouts


def _nearest_edge(rx: float, ry: float, bw: float, bh: float) -> str:
    dists = {
        "left": (bw / 2.0) + rx,
        "right": (bw / 2.0) - rx,
        "front": (bh / 2.0) + ry,
        "back": (bh / 2.0) - ry,
    }
    return min(dists, key=lambda k: dists[k])


def generate_vent_holes(
    pattern: VentPattern,
    inner_w: float,
    inner_h: float,
    blocked_rects: Sequence[tuple[float, float, float, float]],
    *,
    standoffs: Sequence[Standoff] = (),
    zone_x: float = 0.0,
    zone_y: float = 0.0,
    zone_w: float = 0.0,
    zone_h: float = 0.0,
) -> list[tuple[float, float, float, float]]:
    """Return rectangular `(x0, y0, x1, y1)` vent openings inside the lid.

    Strictly avoids both `blocked_rects` (cutouts) and every enabled standoff.
    When `zone_w > 0` / `zone_h > 0`, restricts vents to that customizable region.
    """
    if pattern is VentPattern.NONE:
        return []
    margin = 4.0
    bound_x0, bound_x1 = -inner_w / 2.0 + margin, inner_w / 2.0 - margin
    bound_y0, bound_y1 = -inner_h / 2.0 + margin, inner_h / 2.0 - margin
    x_min = max(bound_x0, zone_x - zone_w / 2.0) if zone_w > 0.0 else bound_x0
    x_max = min(bound_x1, zone_x + zone_w / 2.0) if zone_w > 0.0 else bound_x1
    y_min = max(bound_y0, zone_y - zone_h / 2.0) if zone_h > 0.0 else bound_y0
    y_max = min(bound_y1, zone_y + zone_h / 2.0) if zone_h > 0.0 else bound_y1
    if x_max <= x_min or y_max <= y_min:
        return []

    all_blocked = list(blocked_rects)
    for st in standoffs:
        if st.enabled:
            r = st.outer_dia_mm / 2.0 + 0.5
            all_blocked.append((st.x_mm - r, st.y_mm - r, st.x_mm + r, st.y_mm + r))

    def _clear(r: tuple[float, float, float, float]) -> bool:
        rx0, ry0, rx1, ry1 = r
        pad = 2.0
        for bx0, by0, bx1, by1 in all_blocked:
            if rx0 < bx1 + pad and rx1 > bx0 - pad and ry0 < by1 + pad and ry1 > by0 - pad:
                return False
        return True

    holes: list[tuple[float, float, float, float]] = []
    if pattern is VentPattern.SLOTS:
        slot_h = 2.2
        pitch_y = 5.0
        span_x = x_max - x_min
        if span_x < 4.0:
            return []
        slot_w = min(18.0, span_x * 0.45 if span_x >= 28.0 else span_x - 1.0)
        centers_x = (
            ((x_min + x_max) / 2.0,)
            if span_x < 28.0
            else (
                (x_min + x_max) / 2.0 - slot_w * 0.65,
                (x_min + x_max) / 2.0 + slot_w * 0.65,
            )
        )
        y = y_min + slot_h / 2.0
        while y + slot_h / 2.0 <= y_max:
            for cx in centers_x:
                rect = (cx - slot_w / 2.0, y - slot_h / 2.0, cx + slot_w / 2.0, y + slot_h / 2.0)
                if rect[0] >= x_min and rect[2] <= x_max and _clear(rect):
                    holes.append(rect)
            y += pitch_y
    elif pattern is VentPattern.ROUND_GRID:
        size = 3.0
        pitch = 6.0
        y = y_min + size / 2.0
        while y + size / 2.0 <= y_max:
            x = x_min + size / 2.0
            while x + size / 2.0 <= x_max:
                rect = (x - size / 2.0, y - size / 2.0, x + size / 2.0, y + size / 2.0)
                if _clear(rect):
                    holes.append(rect)
                x += pitch
            y += pitch
    elif pattern is VentPattern.HEX_GRID:
        size = 3.6
        pitch_x = 6.2
        pitch_y = 5.4
        row = 0
        y = y_min + size / 2.0
        while y + size / 2.0 <= y_max:
            offset = (pitch_x / 2.0) if (row % 2 == 1) else 0.0
            x = x_min + size / 2.0 + offset
            while x + size / 2.0 <= x_max:
                rect = (x - size / 2.0, y - size / 2.0, x + size / 2.0, y + size / 2.0)
                if _clear(rect):
                    holes.append(rect)
                x += pitch_x
            y += pitch_y
            row += 1
    return holes


class _MeshBuilder:
    """Simple helper accumulating watertight boxes and hollow cylinders."""

    def __init__(self) -> None:
        self.verts: list[Vec3f] = []
        self.tris: list[TriIdx] = []

    def add_box(self, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> None:
        if x1 - x0 <= 1e-5 or y1 - y0 <= 1e-5 or z1 - z0 <= 1e-5:
            return
        b = len(self.verts)
        self.verts.extend(
            [
                (x0, y0, z0),
                (x1, y0, z0),
                (x1, y1, z0),
                (x0, y1, z0),
                (x0, y0, z1),
                (x1, y0, z1),
                (x1, y1, z1),
                (x0, y1, z1),
            ]
        )
        # Outward CCW winding
        self.tris.extend(
            [
                (b + 0, b + 2, b + 1), (b + 0, b + 3, b + 2),  # bottom (-Z)
                (b + 4, b + 5, b + 6), (b + 4, b + 6, b + 7),  # top (+Z)
                (b + 0, b + 1, b + 5), (b + 0, b + 5, b + 4),  # front (-Y)
                (b + 2, b + 3, b + 7), (b + 2, b + 7, b + 6),  # back (+Y)
                (b + 3, b + 0, b + 4), (b + 3, b + 4, b + 7),  # left (-X)
                (b + 1, b + 2, b + 6), (b + 1, b + 6, b + 5),  # right (+X)
            ]
        )

    def add_tube(
        self,
        cx: float,
        cy: float,
        z0: float,
        z1: float,
        outer_r: float,
        inner_r: float,
        segments: int = 20,
    ) -> None:
        if z1 - z0 <= 1e-5 or outer_r <= inner_r + 1e-4:
            return
        b = len(self.verts)
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            ca, sa = math.cos(ang), math.sin(ang)
            self.verts.append((cx + outer_r * ca, cy + outer_r * sa, z0))  # +0 outer bot
            self.verts.append((cx + outer_r * ca, cy + outer_r * sa, z1))  # +1 outer top
            self.verts.append((cx + inner_r * ca, cy + inner_r * sa, z0))  # +2 inner bot
            self.verts.append((cx + inner_r * ca, cy + inner_r * sa, z1))  # +3 inner top
        for i in range(segments):
            j = (i + 1) % segments
            o0, o1, i0, i1 = b + 4 * i, b + 4 * i + 1, b + 4 * i + 2, b + 4 * i + 3
            no0, no1, ni0, ni1 = b + 4 * j, b + 4 * j + 1, b + 4 * j + 2, b + 4 * j + 3
            # Outer wall
            self.tris.extend([(o0, no0, no1), (o0, no1, o1)])
            # Inner wall
            self.tris.extend([(i0, ni1, ni0), (i0, i1, ni1)])
            # Top cap
            self.tris.extend([(o1, no1, ni1), (o1, ni1, i1)])
            # Bottom cap
            self.tris.extend([(o0, i0, ni0), (o0, ni0, no0)])


def _add_plate_with_rect_holes(
    mb: _MeshBuilder,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    z0: float,
    z1: float,
    holes: Sequence[tuple[float, float, float, float]],
) -> None:
    """Emit a watertight slab using exact X/Y coordinate compression around holes."""
    if not holes:
        mb.add_box(x0, y0, z0, x1, y1, z1)
        return
    xs = {round(x0, 4), round(x1, 4)}
    ys = {round(y0, 4), round(y1, 4)}
    clipped: list[tuple[float, float, float, float]] = []
    for hx0, hy0, hx1, hy1 in holes:
        cx0, cy0 = max(x0, hx0), max(y0, hy0)
        cx1, cy1 = min(x1, hx1), min(y1, hy1)
        if cx1 - cx0 > 0.05 and cy1 - cy0 > 0.05:
            clipped.append((cx0, cy0, cx1, cy1))
            xs.update((round(cx0, 4), round(cx1, 4)))
            ys.update((round(cy0, 4), round(cy1, 4)))
    if not clipped:
        mb.add_box(x0, y0, z0, x1, y1, z1)
        return
    sx = sorted(xs)
    sy = sorted(ys)
    for ix in range(len(sx) - 1):
        ax, bx = sx[ix], sx[ix + 1]
        mx = (ax + bx) / 2.0
        for iy in range(len(sy) - 1):
            ay, by = sy[iy], sy[iy + 1]
            my = (ay + by) / 2.0
            in_hole = any(hx0 <= mx <= hx1 and hy0 <= my <= hy1 for hx0, hy0, hx1, hy1 in clipped)
            if not in_hole:
                mb.add_box(ax, ay, z0, bx, by, z1)


def _add_wall_with_holes(
    mb: _MeshBuilder,
    side: str,
    inner_w: float,
    inner_h: float,
    wall: float,
    z_bot: float,
    z_top: float,
    holes_uv: Sequence[tuple[float, float, float, float]],
) -> None:
    """Emit one of the 4 outer walls with true rectangular through-holes."""
    outer_w = inner_w + 2.0 * wall
    outer_h = inner_h + 2.0 * wall
    if side in ("front", "back"):
        u0, u1 = -outer_w / 2.0, outer_w / 2.0
        y0 = -outer_h / 2.0 if side == "front" else inner_h / 2.0
        tmp = _MeshBuilder()
        _add_plate_with_rect_holes(tmp, u0, z_bot, u1, z_top, 0.0, wall, holes_uv)
        # Map (u, z, t) -> (x=u, y=y0+t, z=z)
        base = len(mb.verts)
        for u, z, t in tmp.verts:
            mb.verts.append((u, y0 + t, z))
        # Winding flips under (u,z,t)->(u,t,z)
        for i0, i1, i2 in tmp.tris:
            mb.tris.append((base + i0, base + i2, base + i1))
    else:
        u0, u1 = -outer_h / 2.0, outer_h / 2.0
        x0 = -outer_w / 2.0 if side == "left" else inner_w / 2.0
        tmp = _MeshBuilder()
        _add_plate_with_rect_holes(tmp, u0, z_bot, u1, z_top, 0.0, wall, holes_uv)
        # Map (u, z, t) -> (x=x0+t, y=u, z=z)
        base = len(mb.verts)
        for u, z, t in tmp.verts:
            mb.verts.append((x0 + t, u, z))
        for i0, i1, i2 in tmp.tris:
            mb.tris.append((base + i0, base + i1, base + i2))


def build_case_meshes(
    params: CaseParams,
    standoffs: Sequence[Standoff] = (),
    cutouts: Sequence[CaseCutout] = (),
) -> tuple[MeshPart, MeshPart]:
    """Build watertight `(bottom_part, lid_part)` mesh parts in millimeters."""
    inner_w = params.board_w_mm + 2.0 * params.clearance_mm
    inner_h = params.board_h_mm + 2.0 * params.clearance_mm
    outer_w = inner_w + 2.0 * params.wall_mm
    outer_h = inner_h + 2.0 * params.wall_mm
    pcb_top_z = params.floor_mm + params.standoff_height_mm + params.pcb_thickness_mm
    tray_top_z = params.floor_mm + params.standoff_height_mm + params.inner_height_mm

    bot = _MeshBuilder()
    # Floor plate
    bot.add_box(
        -outer_w / 2.0, -outer_h / 2.0, 0.0, outer_w / 2.0, outer_h / 2.0, params.floor_mm
    )

    # Collect side-wall holes
    side_holes: dict[str, list[tuple[float, float, float, float]]] = {
        "front": [], "back": [], "left": [], "right": []
    }
    for c in cutouts:
        if not c.enabled or c.side not in side_holes:
            continue
        zb = max(params.floor_mm, pcb_top_z + c.z_bottom_mm)
        zt = min(tray_top_z - 0.8, zb + c.height_mm)
        if zt > zb + 0.5:
            side_holes[c.side].append(
                (c.x_mm - c.width_mm / 2.0, zb, c.x_mm + c.width_mm / 2.0, zt)
            )
    if params.side_vents:
        vz0 = pcb_top_z + 2.0
        vz1 = min(tray_top_z - 2.0, vz0 + 2.5)
        if vz1 > vz0 + 0.5:
            for side, span in (("front", inner_w), ("back", inner_w)):
                if not side_holes[side] and span > 20.0:
                    for cx in (-span * 0.25, 0.0, span * 0.25):
                        side_holes[side].append((cx - 4.0, vz0, cx + 4.0, vz1))

    # Internal snap-fit catch grooves + front thumb pry-notch
    if params.lid_style is LidStyle.SNAP_FIT:
        gz0 = tray_top_z - params.snap_lip_height_mm * 0.55 - 0.45
        gz1 = gz0 + 0.9
        tab_x = max(5.0, min(14.0, inner_w * 0.28))
        tab_y = max(5.0, min(14.0, inner_h * 0.28))
        if gz0 > params.floor_mm + 1.0:
            side_holes["front"].append((-tab_x / 2.0, gz0, tab_x / 2.0, gz1))
            side_holes["back"].append((-tab_x / 2.0, gz0, tab_x / 2.0, gz1))
            side_holes["left"].append((-tab_y / 2.0, gz0, tab_y / 2.0, gz1))
            side_holes["right"].append((-tab_y / 2.0, gz0, tab_y / 2.0, gz1))
        # Subtle front thumb pry-notch right at the top rim
        side_holes["front"].append((-5.0, tray_top_z - 1.2, 5.0, tray_top_z + 0.1))

    for side in ("front", "back", "left", "right"):
        _add_wall_with_holes(
            bot, side, inner_w, inner_h, params.wall_mm, params.floor_mm, tray_top_z,
            side_holes[side],
        )

    # Lower standoffs (support bottom of PCB) using print-friendly pilot bores
    for st in standoffs:
        if not st.enabled:
            continue
        _label, _major, _pitch, pilot_d = thread_spec_for_hole(st.hole_dia_mm)
        bot.add_tube(
            st.x_mm,
            st.y_mm,
            params.floor_mm,
            params.floor_mm + params.standoff_height_mm,
            outer_r=st.outer_dia_mm / 2.0,
            inner_r=pilot_d / 2.0,
        )

    # Lid mesh (built resting on Z=0 for flat 3D printing!)
    lid = _MeshBuilder()
    top_holes: list[tuple[float, float, float, float]] = []
    for c in cutouts:
        if c.enabled and c.side == "top":
            top_holes.append(
                (
                    c.x_mm - c.width_mm / 2.0,
                    c.y_mm - c.height_mm / 2.0,
                    c.x_mm + c.width_mm / 2.0,
                    c.y_mm + c.height_mm / 2.0,
                )
            )
    if params.lid_style is LidStyle.SCREW_TOGETHER:
        for st in standoffs:
            if st.enabled:
                r = st.hole_dia_mm / 2.0
                top_holes.append((st.x_mm - r, st.y_mm - r, st.x_mm + r, st.y_mm + r))

    vent_holes = generate_vent_holes(
        params.vent_pattern,
        inner_w,
        inner_h,
        top_holes,
        standoffs=standoffs,
        zone_x=params.vent_x_mm,
        zone_y=params.vent_y_mm,
        zone_w=params.vent_w_mm,
        zone_h=params.vent_h_mm,
    )
    all_lid_holes = [*top_holes, *vent_holes]

    _add_plate_with_rect_holes(
        lid,
        -outer_w / 2.0,
        -outer_h / 2.0,
        outer_w / 2.0,
        outer_h / 2.0,
        0.0,
        params.lid_thickness_mm,
        all_lid_holes,
    )

    # Upper clamp bosses on underside of lid bridging down to PCB top surface
    upper_boss_h = params.inner_height_mm - params.pcb_thickness_mm
    if upper_boss_h > 0.5:
        for st in standoffs:
            if not st.enabled:
                continue
            _label, _major, _pitch, pilot_d = thread_spec_for_hole(st.hole_dia_mm)
            inner_r = (
                st.hole_dia_mm / 2.0
                if params.lid_style is LidStyle.SCREW_TOGETHER
                else pilot_d / 2.0
            )
            lid.add_tube(
                st.x_mm,
                -st.y_mm,  # lid prints upside-down (flipped around X when assembled)
                params.lid_thickness_mm,
                params.lid_thickness_mm + upper_boss_h,
                outer_r=st.outer_dia_mm / 2.0,
                inner_r=inner_r,
            )

    if params.lid_style is LidStyle.SNAP_FIT:
        lip_t = 1.2
        c_lip = params.snap_lip_clearance_mm
        lw = inner_w - 2.0 * c_lip
        lh = inner_h - 2.0 * c_lip
        lz0 = params.lid_thickness_mm
        lz1 = lz0 + params.snap_lip_height_mm
        if lw > 4.0 and lh > 4.0:
            lid.add_box(-lw / 2.0, -lh / 2.0, lz0, lw / 2.0, -lh / 2.0 + lip_t, lz1)
            lid.add_box(-lw / 2.0, lh / 2.0 - lip_t, lz0, lw / 2.0, lh / 2.0, lz1)
            lid.add_box(-lw / 2.0, -lh / 2.0 + lip_t, lz0, -lw / 2.0 + lip_t, lh / 2.0 - lip_t, lz1)
            lid.add_box(lw / 2.0 - lip_t, -lh / 2.0 + lip_t, lz0, lw / 2.0, lh / 2.0 - lip_t, lz1)
            # Raised snap-fit beads on 4 inner skirt sides matching tray grooves
            bead = params.snap_bead_depth_mm
            bz0 = lz0 + params.snap_lip_height_mm * 0.45 - 0.35
            bz1 = bz0 + 0.7
            tab_x = max(5.0, min(14.0, inner_w * 0.28))
            tab_y = max(5.0, min(14.0, inner_h * 0.28))
            lid.add_box(-tab_x / 2.0, -lh / 2.0 - bead, bz0, tab_x / 2.0, -lh / 2.0, bz1)
            lid.add_box(-tab_x / 2.0, lh / 2.0, bz0, tab_x / 2.0, lh / 2.0 + bead, bz1)
            lid.add_box(-lw / 2.0 - bead, -tab_y / 2.0, bz0, -lw / 2.0, tab_y / 2.0, bz1)
            lid.add_box(lw / 2.0, -tab_y / 2.0, bz0, lw / 2.0 + bead, tab_y / 2.0, bz1)

    bottom_part: MeshPart = ("case_bottom", bot.verts, bot.tris, (52, 73, 94))
    lid_part: MeshPart = ("case_lid", lid.verts, lid.tris, (148, 163, 184))
    return bottom_part, lid_part


def generate_openscad_script(
    params: CaseParams,
    standoffs: Sequence[Standoff] = (),
    cutouts: Sequence[CaseCutout] = (),
) -> str:
    """Emit a parametric OpenSCAD `.scad` script matching the generated case."""
    inner_w = params.board_w_mm + 2.0 * params.clearance_mm
    inner_h = params.board_h_mm + 2.0 * params.clearance_mm
    outer_w = inner_w + 2.0 * params.wall_mm
    outer_h = inner_h + 2.0 * params.wall_mm
    pcb_top_z = params.floor_mm + params.standoff_height_mm + params.pcb_thickness_mm
    tray_top_z = params.floor_mm + params.standoff_height_mm + params.inner_height_mm

    lines = [
        "// Parametric PCB Enclosure — Generated by KiCad Toolkit",
        f"board_w = {params.board_w_mm:.2f};",
        f"board_h = {params.board_h_mm:.2f};",
        f"wall = {params.wall_mm:.2f};",
        f"clearance = {params.clearance_mm:.2f};",
        f"floor_t = {params.floor_mm:.2f};",
        f"lid_t = {params.lid_thickness_mm:.2f};",
        f"standoff_h = {params.standoff_height_mm:.2f};",
        f"inner_h = {params.inner_height_mm:.2f};",
        f"outer_w = {outer_w:.2f};",
        f"outer_h = {outer_h:.2f};",
        f"tray_h = {tray_top_z:.2f};",
        "$fn = 32;",
        "",
        "module bottom_tray() {",
        "  difference() {",
        "    union() {",
        "      translate([-outer_w/2, -outer_h/2, 0]) cube([outer_w, outer_h, tray_h]);",
        "    }",
        f"    translate([-{inner_w/2:.2f}, -{inner_h/2:.2f}, floor_t]) "
        f"cube([{inner_w:.2f}, {inner_h:.2f}, tray_h]);",
    ]
    for c in cutouts:
        if not c.enabled or c.side == "top":
            continue
        zb = max(params.floor_mm, pcb_top_z + c.z_bottom_mm)
        if c.side in ("front", "back"):
            y = -outer_h / 2.0 - 0.5 if c.side == "front" else inner_h / 2.0 - 0.5
            lines.append(
                f"    translate([{c.x_mm - c.width_mm/2:.2f}, {y:.2f}, {zb:.2f}]) "
                f"cube([{c.width_mm:.2f}, {params.wall_mm + 1.0:.2f}, {c.height_mm:.2f}]);"
            )
        else:
            x = -outer_w / 2.0 - 0.5 if c.side == "left" else inner_w / 2.0 - 0.5
            lines.append(
                f"    translate([{x:.2f}, {c.x_mm - c.width_mm/2:.2f}, {zb:.2f}]) "
                f"cube([{params.wall_mm + 1.0:.2f}, {c.width_mm:.2f}, {c.height_mm:.2f}]);"
            )
    lines.append("  }")
    for st in standoffs:
        if st.enabled:
            lines.append(
                f"  translate([{st.x_mm:.2f}, {st.y_mm:.2f}, floor_t]) difference() {{ "
                f"cylinder(h=standoff_h, d={st.outer_dia_mm:.2f}); "
                f"cylinder(h=standoff_h+0.2, d={st.hole_dia_mm:.2f}); }}"
            )
    lines.extend(["}", "", "module top_lid() {", "  difference() {"])
    lines.append("    translate([-outer_w/2, -outer_h/2, 0]) cube([outer_w, outer_h, lid_t]);")
    for c in cutouts:
        if c.enabled and c.side == "top":
            lines.append(
                f"    translate([{c.x_mm - c.width_mm/2:.2f}, {c.y_mm - c.height_mm/2:.2f}, -0.5]) "
                f"cube([{c.width_mm:.2f}, {c.height_mm:.2f}, lid_t + 1.0]);"
            )
    lines.extend(["  }", "}", "", "bottom_tray();", "translate([0, outer_h + 10, 0]) top_lid();"])
    return "\n".join(lines) + "\n"
