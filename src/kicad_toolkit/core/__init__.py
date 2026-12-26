"""Core models, units, and editor adapters for KiCad Toolkit."""

from .adapters import (
    AdapterError,
    EditorAdapter,
    PcbIpcAdapter,
    SchematicAdapterStub,
)
from .models import (
    Anchor,
    BoundingBox,
    ItemSnapshot,
    ItemTransform,
    Vec2,
)
from .units import Unit, from_nm, to_nm

__all__ = [
    "AdapterError",
    "Anchor",
    "BoundingBox",
    "EditorAdapter",
    "ItemSnapshot",
    "ItemTransform",
    "PcbIpcAdapter",
    "SchematicAdapterStub",
    "Unit",
    "Vec2",
    "from_nm",
    "to_nm",
]
