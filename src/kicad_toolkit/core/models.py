"""Pure geometry and transform models shared across all KiCad Toolkit tools.

All coordinates and dimensions use **nanometers (nm)** internally, matching
KiCad's native PCB integer coordinate system (where +X is right, +Y is down).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Anchor(str, Enum):
    """Which edge or center of the selection stays anchored."""

    START = "start"  # Leftmost (X) / Topmost (Y)
    CENTER = "center"  # Center of selection
    END = "end"  # Rightmost (X) / Bottommost (Y)


@dataclass(frozen=True)
class Vec2:
    """2D point or offset in nanometers."""

    x: int
    y: int

    def __add__(self, other: Vec2) -> Vec2:
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec2) -> Vec2:
        return Vec2(self.x - other.x, self.y - other.y)


@dataclass(frozen=True)
class BoundingBox:
    """Axis-aligned bounding box in nanometers."""

    min_x: int
    min_y: int
    max_x: int
    max_y: int

    @property
    def width(self) -> int:
        return self.max_x - self.min_x

    @property
    def height(self) -> int:
        return self.max_y - self.min_y

    @property
    def center(self) -> Vec2:
        return Vec2(
            round((self.min_x + self.max_x) / 2),
            round((self.min_y + self.max_y) / 2),
        )


@dataclass(frozen=True)
class ItemSnapshot:
    """Immutable snapshot of a selected footprint (or schematic symbol)."""

    item_id: str
    reference: str
    position: Vec2
    orientation_deg: float
    bbox: BoundingBox

    @property
    def origin_offset_from_bbox_center(self) -> Vec2:
        c = self.bbox.center
        return Vec2(self.position.x - c.x, self.position.y - c.y)


@dataclass(frozen=True)
class ItemTransform:
    """Target position and orientation to apply to an item."""

    item_id: str
    new_position: Vec2
    new_orientation_deg: float


class SilkLayer(str, Enum):
    """Target silkscreen layer for generated board text."""

    F_SILKS = "F.SilkS"
    B_SILKS = "B.SilkS"


class TextJustify(str, Enum):
    """Horizontal justification relative to the text anchor point."""

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


@dataclass(frozen=True)
class PadSnapshot:
    """Immutable snapshot of a footprint pad used for header pin labeling."""

    number: str
    position: Vec2
    size_x: int
    size_y: int
    net_name: str = ""


@dataclass(frozen=True)
class HeaderSnapshot:
    """Immutable snapshot of a selected header footprint and its pads."""

    item_id: str
    reference: str
    is_bottom_side: bool
    orientation_deg: float
    pads: tuple[PadSnapshot, ...]


@dataclass(frozen=True)
class BoardTextSpec:
    """Specification for a silkscreen text label to create on the PCB."""

    text: str
    position: Vec2
    layer: SilkLayer
    orientation_deg: float
    height_nm: int
    thickness_nm: int
    justify: TextJustify = TextJustify.LEFT
    mirrored: bool = False


@dataclass(frozen=True)
class BomFootprint:
    """Snapshot of a PCB footprint for BOM/cost estimation."""

    item_id: str
    reference: str
    value: str
    lcsc: str
    pad_count: int
    exclude_from_bom: bool = False
    side: str = "F"  # "F" (front/top) or "B" (back/bottom)


class RefPlacement(str, Enum):
    """Target position for a footprint's RefDes relative to its bounding box."""

    KEEP = "keep"
    CENTER = "center"
    ABOVE = "above"
    BELOW = "below"
    LEFT = "left"
    RIGHT = "right"


@dataclass(frozen=True)
class FieldTidySpec:
    """Batch styling and placement rule for footprint Reference/Value fields."""

    scope_all: bool = False
    ref_placement: RefPlacement = RefPlacement.KEEP
    ref_offset_nm: int = 500_000
    ref_height_nm: int | None = None
    ref_thickness_nm: int | None = None
    ref_angle_deg: float | None = None
    ref_visible: bool | None = None
    value_visible: bool | None = None


@dataclass(frozen=True)
class BoardFootprintInfo:
    """Rich snapshot of a PCB footprint for pre-fab stats and quick finder."""

    item_id: str
    reference: str
    value: str
    lcsc: str
    side: str  # "F" or "B"
    mount_type: str  # "SMD", "THT", or "Other"
    bbox: BoundingBox
    nets: tuple[str, ...] = ()


@dataclass(frozen=True)
class BoardStatsSnapshot:
    """Board-level snapshot used by Pre-Fab Stats and Mounting Hole placement."""

    edge_bbox: BoundingBox | None
    copper_layers: int
    footprints: tuple[BoardFootprintInfo, ...]


@dataclass(frozen=True)
class Footprint3DInfo:
    """Snapshot of a PCB footprint's 3D model metadata and size."""

    item_id: str
    reference: str
    value: str
    lcsc: str
    footprint_name: str
    description: str
    bbox: BoundingBox
    existing_models: tuple[str, ...] = ()
