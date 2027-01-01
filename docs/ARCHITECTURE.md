# Architecture

`KiCad Toolkit` separates **tool geometry/math**, **editor adapters**, and **wxPython GUI panels** so new tools can be added one at a time and tested without requiring a live KiCad window.

```
src/kicad_toolkit/
├── __main__.py                  # Entry point + startup crash logger
├── core/
│   ├── models.py                # Vec2, BoundingBox, ItemSnapshot, BomFootprint, FieldTidySpec
│   ├── units.py                 # mm / mil / in <-> nanometers (nm)
│   ├── settings.py              # Persistent JSON settings (~/.config/kicad-toolkit/settings.json)
│   ├── jlc_client.py            # Stdlib JLCPCB component lookup/search client + JSON cache
│   ├── easyeda_3d_client.py     # Stdlib EasyEDA 3D STEP/OBJ fetcher + OBJ->VRML converter
│   ├── mesh_export.py           # Pure-Python STL, 3MF, OBJ exporters + STEP backend detection
│   └── adapters.py              # EditorAdapter protocol, PcbIpcAdapter, SchematicAdapterStub
├── tools/
│   ├── align_distribute.py      # Tool 1: Align, Space, Pair, Swap, Reverse, Mirror
│   ├── rotate_in_place.py       # Tool 2: Rotate In-Place
│   ├── header_labels.py         # Tool 3: Header Pin Silkscreen Labeler
│   ├── jlc_cost.py              # Tool 4: JLCPCB BOM & PCBA Cost Estimator + Swap Finder
│   ├── circular_place.py        # Tool 6: Circular / Radial Placement
│   ├── matrix_layout.py         # Tool 7: Matrix / Array Layout Visualizer
│   ├── board_stats.py           # Tool 8: Pre-Fab Stats, Mounting Holes & Board Center
│   ├── quick_finder.py          # Tool 9: Component / Net Quick Finder
│   ├── snap_to_grid.py          # Tool 10: Snap to Grid
│   ├── place_by_sch.py          # Tool 11: Place By Schematic (stdlib S-expr parser)
│   ├── seq_labels.py            # Tool 12: Sequential Footprint Silkscreen Labels
│   ├── models_3d.py             # Tool 13: 3D Model Auto-Importer & VRML Placeholders
│   └── case_generator.py        # Tool 14: Parametric PCB Case Generator & OpenSCAD Export
└── gui/
    ├── main_window.py           # Floating 14-tab palette, Clean View toggle, SW_HIDE fix
    ├── icons.py                 # Programmatic 16x16 white-badge button icons
    ├── align_panel.py           # UI for Tool 1 (scrollable)
    ├── rotate_panel.py          # UI for Tool 2 (scrollable)
    ├── header_labels_panel.py   # UI for Tool 3
    ├── jlc_cost_panel.py        # UI for Tool 4 + BasicSwapDialog
    ├── swap_dialog.py           # Modal JLCPCB Basic/Preferred swap finder
    ├── refdes_tidy_panel.py     # UI for Tool 5 (scrollable)
    ├── circular_panel.py        # UI for Tool 6 (scrollable + 2D preview)
    ├── matrix_panel.py          # UI for Tool 7 (scrollable + drag-to-space 2D preview)
    ├── stats_panel.py           # UI for Tool 8 (scrollable)
    ├── finder_panel.py          # UI for Tool 9
    ├── grid_panel.py            # UI for Tool 10 (scrollable)
    ├── by_sch_panel.py          # UI for Tool 11 (scrollable)
    ├── seq_labels_panel.py      # UI for Tool 12 (scrollable)
    ├── models_3d_panel.py       # UI for Tool 13 (scrollable + background downloader)
    └── case_panel.py            # UI for Tool 14 (scrollable + 2D cutout preview)
```

## Design Principles

1. **Integer nanometers internally** — matches KiCad PCB coordinates (`+X` right, `+Y` down) and avoids floating-point drift across repeated edits.
2. **Pure tool functions** — every tool takes snapshots and returns transforms, making them trivially testable with `pytest`.
3. **Single-commit undo** — `PcbIpcAdapter` wraps board mutations in `begin_commit` / `push_commit` so `Ctrl+Z` reverts an entire operation cleanly.
4. **Editor adapter seam** — ready for future Schematic Editor support without rewriting tool math.
