# Troubleshooting & Common Gotchas

This file documents known bugs, environment quirks, and gotchas encountered while developing and running **KiCad Toolkit** so we don't repeat them.

## 1. Windows bare `python` hits the Microsoft Store stub
- **Symptom**: Running `python` in PowerShell prints a Microsoft Store prompt or fails silently.
- **Fix**: Always use `py` (system Python launcher) or KiCad's bundled Python explicitly:
  `"C:\Program Files\KiCad\10.0\bin\python.exe"`.

## 2. KiCad IPC API (`kipy`) must be enabled in Preferences
- **Symptom**: Plugin opens with "Could not connect to KiCad IPC API" or socket connection refused.
- **Fix**: In KiCad, open **Preferences → Plugins** and check **Enable KiCad API**, then restart KiCad or reload plugins.

## 3. `kipy` is not preinstalled in KiCad's base `site-packages`
- **Symptom**: Importing `kipy` fails when running directly with KiCad's bundled `python.exe`.
- **Fix**: KiCad's IPC plugin manager automatically creates a plugin-specific virtualenv from `requirements.txt` (`kicad-python>=0.2.0`). For local dev outside the plugin manager, install `kicad-python` into a venv or with KiCad's Python (`pip install kicad-python`).

## 4. Coordinate system Y-axis points downward in KiCad PCB Editor
- **Symptom**: Vertical alignment/distribution moves footprints upside down or sorts bottom-to-top instead of top-to-bottom.
- **Fix**: In KiCad PCB coordinates (nanometers), `+X` is **right** and `+Y` is **down**.
  - `Top` = minimum `Y` (`min_y`)
  - `Bottom` = maximum `Y` (`max_y`)
  - `Left` = minimum `X` (`min_x`)
  - `Right` = maximum `X` (`max_x`)

## 5. Rotation Pivot vs. Footprint Origin
- **Symptom**: Rotating a footprint (especially connectors or asymmetric LEDs where Pin 1 is the origin) around its origin causes its visual center to swing off-axis.
- **Fix**: **Rotate In-Place** defaults to **Bounding Box Center** pivot. When rotating around a custom pivot `P`, we compute the vector `v = origin - P`, rotate `v` by `delta_deg`, and place the new origin at `P + rotate(v, delta_deg)`.

## 6. Multiple footprint moves must be wrapped in a single IPC commit
- **Symptom**: Pressing `Ctrl+Z` after aligning 10 footprints only undoes 1 footprint at a time.
- **Fix**: Wrap every tool execution in `board.begin_commit()` / `board.push_commit(commit, description)` (with `board.drop_commit(commit)` on error).

## 7. Schematic Editor IPC API availability
- **Symptom**: Plugin button only appears in the PCB Editor (`scopes: ["pcb"]`).
- **Fix**: As of KiCad 9/10, the IPC API focuses primarily on the PCB Editor. Tool logic uses a decoupled `EditorAdapter` protocol so a Schematic adapter can be added without rewriting tool math.

## 8. Always-on-top wxPython window on Windows
- **Symptom**: Calling `wx.STAY_ON_TOP` can hide modal error dialogs behind the palette if parents aren't set properly.
- **Fix**: Always pass `parent=self` to `wx.MessageBox` / dialogs inside the palette.

## 9. Relative imports in `tests/` fail under pytest
- **Symptom**: `ImportError: attempted relative import with no known parent package` when importing `from .conftest import ...`.
- **Fix**: Keep `tests/` without `__init__.py` and use flat imports (`from conftest import make_item`).

## 10. Ruff `I001` import sorting treats `conftest` as first-party
- **Symptom**: CI fails in `ruff check` with `I001` if `from conftest import ...` is grouped with third-party imports like `pytest` or separated from `kicad_toolkit`.
- **Fix**: Because `pyproject.toml` sets `src = ["src", "tests"]`, `conftest` belongs alphabetically in the first-party block right alongside `kicad_toolkit`. Always run `ruff check src tests scripts` (and `ruff check --fix`) locally before committing.

## 11. PCM "Install from File..." rejects zip without `metadata.json`
- **Symptom**: KiCad Plugin and Content Manager says `"The archive does not contain a valid metadata.json file"`.
- **Fix**: A PCM `.zip` must place `metadata.json` (with `"$schema": "https://go.kicad.org/pcm/schemas/v1"` and `"runtime": "ipc"` in `versions`) at the **root** of the archive, and put `plugin.json`, `requirements.txt`, and `src/` under `plugins/`. This is now enforced by `scripts/build_package.py` and `tests/test_packaging.py`.

## 12. Calling `wx.grid.Grid` values before saving active editor
- **Symptom**: Editing a pin label cell and immediately clicking **Generate Silkscreen Labels** uses the old text.
- **Fix**: Always call `self.grid.SaveEditControlValue()` before reading cell values from a `wx.grid.Grid`.

## 13. PCM `repository.json` rejects `"resources": {"homepage": ...}`
- **Symptom**: KiCad PCM says `At /resources, value: {"homepage": ...} required property 'url' not found in object`.
- **Fix**: In `metadata.json`, `resources` holds `{"homepage": "..."}`. In `repository.json`, `resources` is a downloadable archive object requiring `url`/`sha256`/`update_time_utc`/`update_timestamp`. Omit `resources` from `repository.json` when no resource archive is published (enforced in `scripts/generate_pcm_repo.py` and `tests/test_packaging.py`).

## 14. IPC plugin installed & enabled in `pcbnew.json`, but missing toolbar icon
- **Symptom**: Plugin appears in PCM and `pcbnew.json` (`"plugins.actions": [{"...open-palette": true}]`), yet isn't visible alongside the top-right toolbar icons.
- **Fix**: Include explicit 24×24 PNG icons via `"icons-light"` and `"icons-dark"` in `plugin.json` (and bundle `resources/` in `build_package.py`). Also verify **Tools → External Plugins** and **Preferences → PCB Editor → Action Plugins / Customize Toolbars** — after installing or updating via PCM, restart the PCB Editor. On Windows with OneDrive, KiCad's real PCM plugins directory is `[Environment]::GetFolderPath('MyDocuments')\KiCad\10.0\3rdparty\plugins`, not necessarily `%USERPROFILE%\Documents`.

## 15. `kipy` 0.9.x: `BoardText.attributes.angle` vs `FootprintInstance.orientation` and `Group.items`
- **Symptom**: Clicking **Generate Silkscreen Labels** fails/hangs with `TypeError: must be real number, not Angle` when setting `bt.attributes.angle = Angle.from_degrees(...)`, and `Group` has no `.add_item()` method.
- **Fix**: Use `attrs.angle = float(spec.orientation_deg)` for `BoardText` (whereas `FootprintInstance.orientation` still takes `Angle.from_degrees(...)`), assign `group.items = list(items)` instead of `group.add_item()`, and catch `Exception` in GUI button handlers so unexpected IPC errors report cleanly instead of stalling the UI.

## 16. wxMSW: 32-bit `wx.Bitmap` cleared with `BRUSHSTYLE_TRANSPARENT` renders solid black
- **Symptom**: Programmatic button icons created with `wx.Bitmap(size, size, 32)` + `dc.SetBackground(wx.Brush(wx.Colour(0, 0, 0, 0), wx.BRUSHSTYLE_TRANSPARENT))` show a black square background on Windows.
- **Fix**: Use a 24-bit `wx.Bitmap(size, size, 24)` filled with an explicit crisp white badge background (`#FFFFFF`) and subtle slate border (`#CBD5E1`) with dark slate (`#1E293B`) shapes and blue (`#1D4ED8`) guides. Verified pixel-by-pixel in KiCad 10's wxPython 4.3.2.

## 17. KiCad 9/10 `get_layer_name` returns `F.Silkscreen` / `B.Silkscreen` (not `F.SilkS` / `B.SilkS`)
- **Symptom**: Clean View hid `F.Fab` / `B.Fab` but left Silkscreen visible when matching only `"F.SilkS"` / `"B.SilkS"`.
- **Fix**: Match both `"F.Silkscreen"`/`"B.Silkscreen"` and legacy `"F.SilkS"`/`"B.SilkS"` in `_CLEAN_VIEW_LAYERS`.

## 18. Startup diagnostics & nested `ScrolledPanel` + `wx.grid.Grid`
- **Symptom**: Clicking the plugin toolbar icon shows a busy cursor and nothing appears (leaving orphaned `pythonw.exe` processes).
- **Fix**: `__main__.py` now logs any startup exception to `~/.cache/kicad-toolkit/startup.log`, `run_gui()` explicitly calls `Raise()` + `SetFocus()`, `JlcCostPanel` uses a plain `wx.Panel` (since `wx.grid.Grid` handles its own scrolling), and `JlcClient` initializes lazily on first scan.

## 19. KiCad launches `pythonw.exe` with `SW_HIDE`, leaving window `vis=False`
- **Symptom**: `EnumWindows` shows `KiCad Toolkit v0.6.x` exists and is running, but `IsWindowVisible` is `False` (never appears on screen).
- **Fix**: Win32 ignores `nCmdShow` on the very first `ShowWindow()` call when a process is spawned with `STARTUPINFO.wShowWindow = SW_HIDE`. `_force_show_window()` calls `frame.Show(True)` followed by Win32 `ShowWindow(hwnd, SW_SHOW)` + `SetForegroundWindow(hwnd)`. `_bring_existing_to_front()` also prevents duplicate hidden/open instances (and skips hung windows via `SendMessageTimeoutW`).

## 20. Windows 4 KB unread `stderr` pipe deadlock inside `wxStaticBoxSizer`
- **Symptom**: Adding a 4th tab (`JlcCostPanel`) pushed `wxStaticBoxSizer` stderr notices over Windows' 4,096-byte anonymous pipe buffer. Because KiCad spawns `pythonw.exe` with an unread `stderr` pipe, `write(stderr)` blocked the UI thread forever (`SendMessageTimeoutW == 0`, `vis=False`) before `frame.Show()` was reached.
- **Fix**: Call `wx.Log.EnableLogging(False)` and hold `_log_null = wx.LogNull()` in `run_gui()` so `stderr bytes=0` (proven with `subprocess.Popen(..., startupinfo=SW_HIDE, stdout=PIPE, stderr=PIPE)` → `vis=True responding=True stdout=0 stderr=0`).

## 21. `kipy` 0.9.x: `Footprint3DModel` lives in `defn.items` / `defn.add_item()`, not `defn.proto.models`
- **Symptom**: `attach_3d_models()` downloaded/generated the 3D model files into `~/.cache/kicad-toolkit/3dmodels/` cleanly, but attached **0** models to the board footprints because `defn.proto.models` does not exist in `kipy 0.9.x`.
- **Fix**: Filter `Footprint3DModel` entries out of `defn._unwrapped_items` when replacing, call `defn.add_item(model)`, and let `FootprintInstance.proto` pack `_definition` on `board.update_items(...)`. Never silently swallow exceptions in that loop.












