"""Unit tests for persistent ToolkitSettings."""

from __future__ import annotations

from kicad_toolkit.core.settings import ToolkitSettings, load_settings, save_settings


def test_settings_roundtrip_and_fallback(tmp_path) -> None:
    cfg_path = tmp_path / "settings.json"
    # Missing file falls back to defaults.
    defaults = load_settings(cfg_path)
    assert defaults.on_top is True
    assert defaults.jlc_setup_fee == "8.24"

    custom = ToolkitSettings(
        on_top=False,
        align_gap="3.5",
        jlc_boards="10",
        hole_inset_x="4.0",
    )
    save_settings(custom, cfg_path)
    reloaded = load_settings(cfg_path)
    assert reloaded == custom

    # Corrupt JSON falls back cleanly without raising.
    cfg_path.write_text("{not valid json", encoding="utf-8")
    assert load_settings(cfg_path) == ToolkitSettings()
