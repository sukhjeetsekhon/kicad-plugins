# KiCad Toolkit

An extensible, always-on-top floating multi-tool palette for **KiCad 9+ / 10** built on the official **KiCad IPC API (`kicad-python` / `kipy`)** and **wxPython**.

## Features

### 1. Align & Space (`Align & Space` tab)
- Align selected footprints into a **horizontal row** or **vertical column**.
- Evenly **space / distribute** footprints along X or Y by a user-entered distance/gap, preserving existing left-to-right / top-to-bottom order.
- **Anchor selector**:
  - `Center of selection` (expands/contracts symmetrically around the group center)
  - `Start (Leftmost / Topmost)`
  - `End (Rightmost / Bottommost)`
- **Measure by toggle**:
  - `Bounding box (edge-to-edge)` (default — avoids overlaps for mixed-size parts)
  - `Footprint origin (center-to-center)` (uniform pitch like `2.54 mm`)
- **Units**: `mm` (default), `mil`, or `in`.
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

### 3. Install from a packaged `.zip` (Plugin and Content Manager)
Run `py scripts/build_package.py` (or download `kicad-toolkit-plugin` from GitHub Actions artifacts / Releases). The `.zip` follows KiCad's PCM v1 layout (`metadata.json` at root + `plugins/` directory with `runtime: "ipc"`), so you can install it directly in KiCad:
1. Open **Plugin and Content Manager** from KiCad's main window.
2. Click **Install from File...** and select `kicad-toolkit-0.1.0.zip`.
3. Confirm installation and click **Apply Pending Changes**.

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
