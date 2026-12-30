"""Core models, units, and editor adapters for KiCad Toolkit."""

from .adapters import (
    AdapterError,
    EditorAdapter,
    PcbIpcAdapter,
    SchematicAdapterStub,
)
from .models import (
    Anchor,
    BoardFootprintInfo,
    BoardStatsSnapshot,
    BoardTextSpec,
    BomFootprint,
    BoundingBox,
    FieldTidySpec,
    HeaderSnapshot,
    ItemSnapshot,
    ItemTransform,
    PadSnapshot,
    RefPlacement,
    SilkLayer,
    TextJustify,
    Vec2,
)
from .units import Unit, from_nm, to_nm

__all__ = [
    "AdapterError",
    "Anchor",
    "BoardFootprintInfo",
    "BoardStatsSnapshot",
    "BoardTextSpec",
    "BomFootprint",
    "BoundingBox",
    "EditorAdapter",
    "FieldTidySpec",
    "HeaderSnapshot",
    "ItemSnapshot",
    "ItemTransform",
    "PadSnapshot",
    "PcbIpcAdapter",
    "RefPlacement",
    "SchematicAdapterStub",
    "SilkLayer",
    "TextJustify",
    "Unit",
    "Vec2",
    "from_nm",
    "to_nm",
]
