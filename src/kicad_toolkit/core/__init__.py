"""Core models, units, and editor adapters for KiCad Toolkit."""

from .adapters import (
    AdapterError,
    EditorAdapter,
    PcbIpcAdapter,
    SchematicAdapterStub,
)
from .models import (
    Anchor,
    BoardTextSpec,
    BomFootprint,
    BoundingBox,
    HeaderSnapshot,
    ItemSnapshot,
    ItemTransform,
    PadSnapshot,
    SilkLayer,
    TextJustify,
    Vec2,
)
from .units import Unit, from_nm, to_nm

__all__ = [
    "AdapterError",
    "Anchor",
    "BoardTextSpec",
    "BomFootprint",
    "BoundingBox",
    "EditorAdapter",
    "HeaderSnapshot",
    "ItemSnapshot",
    "ItemTransform",
    "PadSnapshot",
    "PcbIpcAdapter",
    "SchematicAdapterStub",
    "SilkLayer",
    "TextJustify",
    "Unit",
    "Vec2",
    "from_nm",
    "to_nm",
]
