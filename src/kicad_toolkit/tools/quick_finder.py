"""Tool 9: Component / Net Quick Finder."""

from __future__ import annotations

from collections.abc import Sequence
from enum import Enum

from ..core.models import BoardFootprintInfo


class FindField(str, Enum):
    """Which footprint metadata field to search."""

    ALL = "all"
    REFERENCE = "reference"
    VALUE = "value"
    LCSC = "lcsc"
    NET = "net"


def filter_footprints(
    footprints: Sequence[BoardFootprintInfo],
    query: str,
    field: FindField = FindField.ALL,
) -> list[BoardFootprintInfo]:
    """Return footprints matching `query` (case-insensitive substring match)."""
    needle = query.strip().lower()
    if not needle:
        return sorted(footprints, key=lambda f: f.reference)

    matches: list[BoardFootprintInfo] = []
    for fp in footprints:
        if field is FindField.REFERENCE:
            haystack = fp.reference.lower()
            hit = needle in haystack
        elif field is FindField.VALUE:
            hit = needle in fp.value.lower()
        elif field is FindField.LCSC:
            hit = needle in fp.lcsc.lower()
        elif field is FindField.NET:
            hit = any(needle in n.lower() for n in fp.nets)
        else:
            hit = (
                needle in fp.reference.lower()
                or needle in fp.value.lower()
                or needle in fp.lcsc.lower()
                or any(needle in n.lower() for n in fp.nets)
            )
        if hit:
            matches.append(fp)

    matches.sort(key=lambda f: f.reference)
    return matches
