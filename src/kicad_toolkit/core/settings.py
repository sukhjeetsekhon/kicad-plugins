"""Persistent user settings & presets stored in ~/.config/kicad-toolkit/settings.json."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

DEFAULT_SETTINGS_PATH = Path.home() / ".config" / "kicad-toolkit" / "settings.json"


@dataclass
class ToolkitSettings:
    """User preferences persisted across KiCad Toolkit sessions."""

    on_top: bool = True
    align_gap: str = "2.0"
    align_pair_gap: str = "2.0"
    align_unit_idx: int = 0
    label_offset: str = "1.0"
    label_height: str = "1.0"
    label_thickness: str = "0.15"
    jlc_boards: str = "5"
    jlc_ext_fee: str = "3.00"
    jlc_setup_fee: str = "8.24"
    jlc_stencil_fee: str = "1.55"
    jlc_nitrogen_fee: str = "0.91"
    refdes_offset: str = "0.8"
    refdes_height: str = "1.0"
    refdes_thickness: str = "0.15"
    hole_inset_x: str = "3.5"
    hole_inset_y: str = "3.5"
    grid_size: str = "1.0"
    grid_unit_idx: int = 0
    align_snap_grid: bool = False
    sch_scale: str = "0.5"


def load_settings(path: Path = DEFAULT_SETTINGS_PATH) -> ToolkitSettings:
    """Load saved settings from disk, falling back to defaults on any error."""
    if not path.exists():
        return ToolkitSettings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return ToolkitSettings()
        allowed = {f.name for f in fields(ToolkitSettings)}
        filtered = {k: v for k, v in raw.items() if k in allowed}
        return ToolkitSettings(**filtered)
    except Exception:
        return ToolkitSettings()


def save_settings(settings: ToolkitSettings, path: Path = DEFAULT_SETTINGS_PATH) -> None:
    """Write settings JSON to disk safely."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(settings), indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass
