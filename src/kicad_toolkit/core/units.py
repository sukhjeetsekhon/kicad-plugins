"""Unit conversion helpers between user-facing units and KiCad nanometers."""

from __future__ import annotations

from enum import Enum

NM_PER_MM: float = 1_000_000.0
NM_PER_INCH: float = 25_400_000.0
NM_PER_MIL: float = 25_400.0


class Unit(str, Enum):
    MM = "mm"
    MIL = "mil"
    IN = "in"


_FACTORS: dict[Unit, float] = {
    Unit.MM: NM_PER_MM,
    Unit.MIL: NM_PER_MIL,
    Unit.IN: NM_PER_INCH,
}


def to_nm(value: float, unit: Unit = Unit.MM) -> int:
    """Convert a length in the given unit to integer nanometers."""
    return round(float(value) * _FACTORS[unit])


def from_nm(nm: int, unit: Unit = Unit.MM) -> float:
    """Convert integer nanometers to a length in the given unit."""
    return nm / _FACTORS[unit]
