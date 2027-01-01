# KiCad Toolkit

An extensible, always-on-top floating multi-tool palette for **KiCad 9+ / 10** built on the official **KiCad IPC API (`kicad-python` / `kipy`)** and **wxPython**.

## Features

### 1. Align & Space (`Align & Space` tab)
- Align selected footprints (or captured **Group A / Group B** via the **Target** selector) into a **horizontal row** or **vertical column**.
- Supports selecting KiCad **PCB Groups** directly — grouped footprints are automatically expanded into unique member footprints.
- Evenly **space / distribute** footprints along X or Y by a user-entered distance/gap, preserving existing left-to-right / top-to-bottom order.
- **Anchor selector**:
  - `Center of selection` (expands/contracts symmetrically around the group center)
  - `Start (Leftmost / Topmost)`
  - `End (Rightmost / Bottommost)`
- **Measure by toggle**:
  - `Bounding box (edge-to-edge)` (default — avoids overlaps for mixed-size parts)
  - `Footprint origin (center-to-center)` (uniform pitch like `2.54 mm`)
- **Units**: `mm` (default), `mil`, or `in`.
- **Grid-Aware Snap (`Snap to grid`)**: Checkbox + grid size right inside **Align & Space** (persisted with the `Grid` tab). Snaps all origins exact-on-grid and rounds spacing **up** so every gap stays `>=` your requested gap with zero overlaps across Align, Space, Pair Align, Space Pairs, and Auto Columns/Rows.
- **Pair Align (Group A ↔ Group B)**:
  - Capture two groups (e.g., select 10 LEDs → **Set Group A**, select 10 resistors → **Set Group B**), align each group directly with **`A Row` / `A Col` / `B Row` / `B Col`**, then align pairs horizontally or vertically in one click.
  - Pair by **Spatial order** or **Reference number** (`D1↔R1`).
  - Keep **Group A fixed (B moves)**, **Group B fixed (A moves)**, or **Meet at midpoint**.
  - Optional gap reusing the tab's `Gap / Pitch`, `Unit`, and `Measure by` controls, with **Gap side** (`Auto`, `Before`, `After`).
  - **Space Pairs H / V**: Space `(A_i, B_i)` pairs as **rigid units** using the separate **Row / Col gap** input so columns/rows stay cleanly separated and pair alignment never drifts. Uses the union bounding box in `BBOX` mode (prevents overlaps) and Group A's origin (or midpoint) in `ORIGIN` mode.
  - **Auto Columns / Auto Rows**: One-click full layout combining align A + align B + pair-align + rigid pair spacing in a single undoable commit.
- **Swap, Reverse & Mirror**: **Swap 2** exchanges the exact positions of two footprints; **Reverse H / V** flips the spatial order along X or Y; **Mirror X / Y** mirrors a selection across its center while preserving spacing.
- **Clean View Toggle**: Checkbox in the top header bar temporarily hides `F.SilkS`, `B.SilkS`, `F.Fab`, and `B.Fab` (pure viewport visibility toggle, restores exact previous state when unchecked or when closing the window).
- **Scrollable Tool Panels**: Align & Space and Rotate In-Place scroll vertically so the palette stays compact on smaller screens.
- **Visual Button Icons**: Programmatic 16×16 high-contrast white-badge icons on Align, Space, Pair Align, Space Pairs, Auto Columns/Rows, and Rotate buttons.
- **Single-step Undo**: Every action commits atomically so `Ctrl+Z` reverts all moved footprints at once.

### 2. Rotate In-Place (`Rotate In-Place` tab)
- Select multiple footprints (e.g., a row of LEDs) and rotate **each footprint about its own pivot** without changing the group's order or position.
- **Pivot toggle**:
  - `Bounding box center (visual)` (default — keeps asymmetric footprints centered visually)
  - `Footprint origin (Pin 1 / anchor)`
- **Controls**: Quick relative buttons (`-90° CW`, `180°`, `+90° CCW`) plus a custom degree input with **Relative / Absolute** mode.

### 3. Pin Labels (`Pin Labels` tab)
- Select a **1-row or 2-row header** footprint and click **Load Selected Header**.
- Automatically populates an editable pin table from each pad's net name (with toggles to strip hierarchical `/` prefixes and skip unconnected/NC nets).
- **2-row headers** automatically place labels outward from each row so text never overlaps between rows.
- **Layer selector**: `Auto (match side)`, `Front (F.SilkS)`, `Back (B.SilkS)` (mirrored), or `Both sides`.
- **Orientation**: `Auto (perpendicular)` (outward-readable, centered directly on each pad) or manual `0°`, `90°`, `-90°`, `180°`.
- **Style**: Configurable offset from pad edge, text height, and stroke thickness (mm).
- **Clean re-runs**: Optional `Replace existing labels for this header` checkbox uses a per-header PCB group so tweaking offsets/text replaces only generated labels in a single undoable commit.

### 4. JLCPCB BOM Cost Estimator (`JLC Cost` tab)
- Scans all board footprints for LCSC part numbers (`LCSC`, `LCSC Part`, `LCSC#`, `LCSC_Part`, `JLCPCB`, `Part Number` — works out of the box with **JLCImport**).
- Looks up live **Basic / Preferred / Extended** status, stock count, and quantity price breaks via JLCPCB's public search API on a background thread (zero API key required, cached in `~/.cache/kicad-toolkit/jlc_cache.json`).
- **Auto PCBA Tier & Side Detection**: `Assembly tier` selector (`Auto (detect 1/2-sided)`, `Economic (1-sided)`, `Standard (1/2-sided)`) automatically detects populated PCB sides and scales **Setup** (`$8.24` Economic / `$25.00` Standard), **Stencil** (`$1.55 × sides`), and **Nitrogen reflow** (`$0.91 × sides`), while keeping every fee box editable. Marking all bottom-side parts DNP automatically drops a 2-sided board back to 1-sided Economic!
- **Cost breakdown**: unit part cost × total qty + editable **Extended feeder fee** (`$3.00` default per unique Extended part; Basic & Preferred = `$0`) + **SMT solder-joint fee** (`$0.0017 / pad`, ON by default) + **Setup / Stencil / Nitrogen reflow** (ON by default). Fixed assembly fees automatically drop to `$0.00` when no parts are placed.
- **Board quantity presets**: `5` / `10` / `20` / `50` or custom input.
- **Visual alerts**: Extended rows highlighted amber, low/out-of-stock rows highlighted red, Basic/Preferred green, and parts missing LCSC numbers listed separately.
- **Offline overrides**: `Type` and `Unit ($)` cells are directly editable.
- **Per-part Do Not Place (DNP)**: Uncheck the `Place` checkbox on any row to mark it DNP — dims the row and immediately removes its part cost, joint fee, and `$3.00` Extended feeder fee (if Extended). DNP choices persist across quantity edits and rescans during the session.
- **Basic / Preferred Swap Finder**: Select any row and click **Find Basic Swap** to search JLCPCB for in-stock Basic/Preferred replacements, ranked by total `$` savings (including eliminating the `$3.00` Extended feeder fee), with **Apply to Estimate**, **Copy LCSC**, and **Open on LCSC** actions.
- **Select on PCB** highlights all footprints using the selected LCSC row, and **Export CSV** saves a full cost report.

### 5. RefDes / Silkscreen Tidy (`RefDes Tidy` tab)
- Apply to **selected footprints** or **all footprints on board** in a single undoable commit.
- Batch resize `RefDes` height & stroke thickness (mm), normalize readable angle (`0°`, `90°`, `-90°`, `180°`), snap `RefDes` position (`Center`, `Above`, `Below`, `Left`, `Right` with offset), and batch Show/Hide `Reference` and `Value` fields.

### 6. Circular / Radial Placement (`Circular` tab)
- Arrange selected footprints evenly around a **circle or arc** with a **live 2D preview canvas**.
- Controls for **Radius** (`mm`/`mil`/`in`), **Start angle**, **Sweep angle** (`360°` full circle or partial arc), and **Auto-rotate** (`Outward`, `Inward`, `Tangent`, or `Keep current`).

### 7. Matrix / Array Visualizer (`Matrix` tab)
- Arrange selected footprints into a **Rows × Cols** matrix (with **Auto** dimension calculation).
- **Interactive 2D preview canvas**: click and drag inside the preview to dynamically stretch **X & Y pitch** live, with optional **data-flow / order arrows**.
- Supports **Serpentine Rows / Cols**, **Row-major**, **Col-major**, **Start corner** (`TL`/`TR`/`BL`/`BR`), **Anchor** (`Center`/`Top-Left`), and optional uniform rotation.

### 8. Pre-Fab Checklist, Board Stats & Mounting Holes (`Stats` tab)
- Shows `Edge.Cuts` **board size (`W × H mm`, area `cm²`)**, **JLCPCB size-tier badge** (`≤100×100 mm`), copper layer count, SMD/THT/Other counts, Top/Bottom counts, and missing-LCSC checklist with one-click select.
- **Mounting Holes & Board Center**: Snap 1–4 mounting holes to exact inset corners from `Edge.Cuts` or center any selection on the board outline.

### 9. Component / Net Quick Finder (`Finder` tab)
- Live search across all board footprints by **RefDes**, **Value**, **LCSC**, or **Net**, with **Select Highlighted** and **Select All Matches** buttons.

### 10. Snap to Grid (`Grid` tab)
- Snap selected or **all footprints on the board** to a custom grid (`mm`/`mil`/`in`) with quick presets (`0.5`, `1.0`, `1.27`, `2.54 mm`).
- Toggle between **Footprint origin** (default) and **Bounding box center**.

### 11. Place By Schematic (`By Sch` tab)
- Auto-detects the sibling `.kicad_sch` next to the open PCB (with a **Browse...** fallback) using a built-in zero-dependency S-expression parser.
- Supports **recursive hierarchical sub-sheets**, **Scale multiplier** (default `0.5x`, presets `0.25x`/`0.5x`/`0.75x`/`1.0x`), **All vs Selected** scope, and optional **symbol rotation sync**.

### 12. Sequential Footprint Labels (`Seq Labels` tab)
- Place sequential silkscreen labels next to a selected group of footprints (e.g., `1 2 3 4 5` next to 5 LEDs in a row or column).
- **Modes**:
  - **Numeric sequence**: configurable `Start`, `Step`, `Zero pad`, and optional `Prefix` / `Suffix`.
  - **Custom list**: comma- or space-separated labels (e.g., `A B C D` or `PWR, TX, RX`).
- **Ordering**: `Left→Right`, `Right→Left`, `Top→Bottom`, `Bottom→Top`, or `Reference number`.
- **Placement & Styling**: Side (`Above`, `Below`, `Left`, `Right`, `Center`), offset from bounding-box edge (`mm`), Layer (`Auto`, `Front (F.Silkscreen)`, `Back (B.Silkscreen)` mirrored, `Both sides`), Orientation (`0°`, `90°`, `-90°`, `180°`), text height, and stroke thickness.
- **Replace existing labels**: Optional checkbox groups generated labels in a dedicated PCB group so re-running cleanly replaces prior labels in a single undoable commit.

### 13. 3D Model Auto-Importer (`3D Models` tab)
- Scans all (or selected) PCB footprints, **skips non-component footprints** by default (`MountingHole`, `MH*`, `Fiducial`, `TestPoint`, `NetTie`, logos/graphics — still checkable to override), flags both **missing** and **broken-path** 3D models, and deduplicates by **LCSC part number** or package/size.
- **3-stage fallback** (each toggleable):
  1. **EasyEDA / LCSC download** — fetches real `.step` (or converts `.obj` → `.wrl`) via EasyEDA's public component API.
  2. **KiCad built-in 3D library** — matches footprint names against installed `${KICAD*_3DMODEL_DIR}` `.step`/`.wrl` shapes (prefers `.step`).
  3. **Procedural VRML placeholder** — generates package-aware colored `.wrl` boxes sized to the footprint bounding box with guessed heights (resistors/caps low, ICs medium, headers tall).
- Saves downloaded and generated files to `~/.cache/kicad-toolkit/3dmodels/` using absolute paths (zero extra dependencies, runs on a background thread with live progress bar).
- **One-click attach** applies all resolved models to matching footprints in a **single undoable commit**, with per-row checkboxes, **Select on PCB**, and **Open Models Dir**.

### 14. Parametric PCB Case Generator (`Case` tab)
- Auto-detects PCB `Edge.Cuts` size, **mounting-hole standoffs** (M2/M2.5/M3/M4), **header rows**, **edge ports (USB/RJ45/barrel/JST)**, **screw terminals**, and **silkscreen text windows** (opt-in) with a **live 2D top-view cutout preview** and per-feature checkboxes.
- **Two-piece 3D-printable enclosure**: bottom tray + top lid with a **real snap-fit mechanism** (inner skirt lip + 4 raised snap beads on the lid, matching recessed catch grooves inside the tray walls, and a front thumb pry-notch) or **Screw-together** bosses, editable wall/floor/lid/clearance/standoff/inner-height dimensions.
- **Ventilation**: `Slots`, `Round grid`, `Hex / Honeycomb`, or `None`, plus optional **side ventilation slots**.
- **Pure-Python zero-dependency exporters + FreeCAD B-Rep enhancement**: `.3mf` (millimeter units + part colors), `.stl` (binary bottom + lid), `.obj`, parametric OpenSCAD `.scad`, and **native filleted `.step` + cleaner B-Rep `.stl`** automatically via headless `freecadcmd` (3 mm rounded outer corners + 0.8 mm top/bottom chamfers) when FreeCAD is installed.

### Saved Presets / Settings
- Your preferred gaps, units, RefDes sizes, header label defaults, JLCPCB fees, mounting-hole insets, and **On top** toggle persist automatically across sessions in `~/.config/kicad-toolkit/settings.json`.

### Schematic Editor Status
Tool math is decoupled behind an `EditorAdapter` protocol (`PcbIpcAdapter` today, `SchematicAdapterStub` placeholder ready for when KiCad's IPC API covers `eeschema` or a `.kicad_sch` adapter is added).

## Installation (KiCad 9+ / 10)

### 1. Enable the KiCad IPC API
1. Open KiCad.
2. Go to **Preferences → Plugins**.
3. Check **Enable KiCad API**.
4. Restart KiCad if prompted.

### 2. Install the plugin (Windows dev helper)
From the repo root in PowerShell:

```powershell
# Creates a directory junction into KiCad 10.0's plugins folder (instant updates on edit):
.\scripts\install_kicad_plugin.ps1

# Or pass a different KiCad version or copy files instead of linking:
.\scripts\install_kicad_plugin.ps1 -KiCadVersion 9.0 -Copy
```

### 3. Install & Auto-Update via KiCad Plugin and Content Manager (Recommended)
Add this repository **once** inside KiCad so new releases appear directly in PCM:
1. Open **Plugin and Content Manager** from KiCad's main window.
2. Click **Manage** → **Add Repository** and paste:
   ```text
   https://github.com/sukhjeetsekhon/kicad-plugins/releases/latest/download/repository.json
   ```
3. Switch to the **KiCad Toolkit Repository** dropdown, install **KiCad Toolkit**, and click **Apply Pending Changes**.
4. Whenever a new `vX.Y.Z` release is published, click **Updates** in PCM to upgrade with one click — no manual zip downloads needed.

*(Alternatively, download `kicad-toolkit-<version>.zip` from GitHub Releases and use **Install from File...** in PCM.)*

## Versioning Convention (SemVer)
This project follows **Semantic Versioning** (`MAJOR.MINOR.PATCH`), kept in sync across `src/kicad_toolkit/__init__.py`, `pyproject.toml`, and `metadata.json` (enforced by `tests/test_packaging.py`):
- **PATCH** (`0.2.x`) — bug fixes, lint/packaging fixes, small tweaks
- **MINOR** (`0.x.0`) — new tool or significant backwards-compatible feature (e.g., `0.2.0` added Header Pin Silkscreen Labeler)
- **MAJOR** (`x.0.0`) — breaking architecture/API changes or major milestone release

Each release tag `vX.Y.Z` triggers GitHub Actions to build the PCM `.zip`, generate `packages.json` and `repository.json` with exact SHA-256 checksums, and publish them to the GitHub Release.

### 4. Launch in KiCad
Open a PCB in the **PCB Editor** and click the **KiCad Toolkit** button on the toolbar.

## Running Tests & Packaging Locally

```powershell
# Run unit tests (no live KiCad required)
pytest -v

# Build distributable plugin zip into dist/
py scripts/build_package.py
```

## Documentation
- [Architecture](docs/ARCHITECTURE.md)
- [Troubleshooting & Common Gotchas](docs/TROUBLESHOOTING.md)

## CI/CD
GitHub Actions (`.github/workflows/ci.yml`) runs `ruff check` and `pytest` on both **Ubuntu** and **Windows** (`fail-fast: false`). The `package` job runs with `if: ${{ !cancelled() }}` so the plugin `.zip` artifact still builds and publishes even if one OS test job fails. Pushing a `v*` tag automatically creates a GitHub Release with the packaged `.zip`.
