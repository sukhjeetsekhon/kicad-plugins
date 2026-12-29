# Architecture

`KiCad Toolkit` separates **tool geometry/math**, **editor adapters**, and **wxPython GUI panels** so new tools can be added one at a time and tested without requiring a live KiCad window.

```
src/kicad_toolkit/
├── __main__.py              # Launches the wxPython floating palette
├── core/
│   ├── models.py            # Vec2, BoundingBox, ItemSnapshot, ItemTransform, Anchor, BomFootprint
│   ├── units.py             # mm / mil / in <-> nanometers (nm)
│   ├── jlc_client.py        # Stdlib JLCPCB component lookup client + JSON cache
│   └── adapters.py          # EditorAdapter protocol, PcbIpcAdapter, SchematicAdapterStub
├── tools/
│   ├── align_distribute.py  # Tool 1: Align & Distribute + Pair Align/Space/Auto (pure functions)
│   ├── rotate_in_place.py   # Tool 2: Rotate In-Place (pure functions)
│   ├── header_labels.py     # Tool 3: Header Pin Silkscreen Labeler (pure functions)
│   └── jlc_cost.py          # Tool 4: JLCPCB BOM Cost Estimator (pure functions)
└── gui/
    ├── main_window.py       # Always-on-top tabbed palette + Clean View toggle
    ├── icons.py             # Programmatic 16x16 white-badge button icons
    ├── align_panel.py       # UI for Tool 1 (scrollable)
    ├── rotate_panel.py      # UI for Tool 2 (scrollable)
    ├── header_labels_panel.py # UI for Tool 3
    └── jlc_cost_panel.py    # UI for Tool 4 (scrollable)
```

## Design Principles

1. **Integer nanometers internally** — matches KiCad PCB coordinates (`+X` right, `+Y` down) and avoids floating-point drift across repeated edits.
2. **Pure tool functions** — every tool takes `list[ItemSnapshot]` and returns `list[ItemTransform]`, making them trivially testable with `pytest`.
3. **Single-commit undo** — `PcbIpcAdapter.apply_transforms` wraps all item updates in `begin_commit` / `push_commit` so `Ctrl+Z` undoes an entire operation cleanly.
4. **Editor adapter seam** — when KiCad's IPC API adds Schematic Editor support (or if a `.kicad_sch` file adapter is introduced later), new tools can reuse the same math without modification.
