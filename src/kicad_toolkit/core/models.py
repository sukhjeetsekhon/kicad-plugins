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
