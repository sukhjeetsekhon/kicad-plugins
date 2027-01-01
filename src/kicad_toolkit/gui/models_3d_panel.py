"""UI panel for Tool 13: 3D Model Auto-Importer & Placeholder Generator."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.easyeda_3d_client import DEFAULT_MODELS_DIR, fetch_easyeda_3d_model
from ..tools.models_3d import (
    Model3DGroup,
    ModelSource,
    ModelStatus,
    build_kicad_3dmodel_index,
    default_kicad_3dmodel_dirs,
    find_kicad_3dmodel_match,
    generate_vrml_box,
    group_footprints_for_3d,
    guess_package_profile,
)

_SAFE_FILE_RE = re.compile(r"[^A-Za-z0-9._-]+")


class Models3DPanel(scrolledpanel.ScrolledPanel):
    """Scan board footprints for missing/broken 3D models and auto-populate them."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._groups: list[Model3DGroup] = []
        self._resolved_source: dict[str, str] = {}
        self._resolved_file: dict[str, str] = {}
        self._busy = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        top_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Scan & Sources")
        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        self.scan_btn = wx.Button(self, label="Scan Board")
        self.scan_btn.Bind(wx.EVT_BUTTON, self._on_scan)
        self.selected_only_cb = wx.CheckBox(self, label="Selected only")
        self.broken_cb = wx.CheckBox(self, label="Flag broken paths")
        self.broken_cb.SetValue(True)
        btn_row.Add(self.scan_btn, 0, wx.RIGHT, 8)
        btn_row.Add(self.selected_only_cb, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        btn_row.Add(self.broken_cb, 0, wx.ALIGN_CENTER_VERTICAL)
        top_box.Add(btn_row, 0, wx.EXPAND | wx.ALL, 6)

        src_row = wx.BoxSizer(wx.HORIZONTAL)
        self.use_easyeda_cb = wx.CheckBox(self, label="EasyEDA")
        self.use_easyeda_cb.SetValue(True)
        self.use_kicad_cb = wx.CheckBox(self, label="KiCad Lib")
        self.use_kicad_cb.SetValue(True)
        self.use_placeholder_cb = wx.CheckBox(self, label="Placeholder")
        self.use_placeholder_cb.SetValue(True)
        src_row.Add(self.use_easyeda_cb, 0, wx.RIGHT, 10)
        src_row.Add(self.use_kicad_cb, 0, wx.RIGHT, 10)
        src_row.Add(self.use_placeholder_cb, 0)
        top_box.Add(src_row, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        root.Add(top_box, 0, wx.EXPAND | wx.ALL, 6)

        self.summary_label = wx.StaticText(self, label="Click 'Scan Board' to inspect 3D models.")
        root.Add(self.summary_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.list_ctrl = wx.ListCtrl(
            self,
            style=wx.LC_REPORT | wx.LC_SINGLE_SEL | wx.BORDER_SUNKEN,
            size=(-1, 220),
        )
        self.list_ctrl.EnableCheckBoxes(True)
        self.list_ctrl.InsertColumn(0, "Refs (Qty)", width=95)
        self.list_ctrl.InsertColumn(1, "LCSC / Package", width=115)
        self.list_ctrl.InsertColumn(2, "Status", width=72)
        self.list_ctrl.InsertColumn(3, "Source", width=85)
        self.list_ctrl.InsertColumn(4, "File", width=140)
        root.Add(self.list_ctrl, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        self.gauge = wx.Gauge(self, range=100, size=(-1, 14))
        root.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        action_row = wx.BoxSizer(wx.HORIZONTAL)
        self.fix_btn = wx.Button(self, label="Auto-Fix Checked")
        self.fix_btn.Bind(wx.EVT_BUTTON, self._on_auto_fix)
        self.select_btn = wx.Button(self, label="Select on PCB")
        self.select_btn.Bind(wx.EVT_BUTTON, self._on_select_on_pcb)
        self.open_dir_btn = wx.Button(self, label="Open Models Dir")
        self.open_dir_btn.Bind(wx.EVT_BUTTON, self._on_open_dir)
        action_row.Add(self.fix_btn, 1, wx.RIGHT, 6)
        action_row.Add(self.select_btn, 0, wx.RIGHT, 6)
        action_row.Add(self.open_dir_btn, 0)
        root.Add(action_row, 0, wx.EXPAND | wx.ALL, 6)

        hint = wx.StaticText(
            self,
            label=f"Cache: {DEFAULT_MODELS_DIR}",
        )
        hint.SetForegroundColour(wx.Colour(110, 110, 110))
        root.Add(hint, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _populate_table(self) -> None:
        self.list_ctrl.DeleteAllItems()
        missing = 0
        broken = 0
        present = 0
        skipped = 0
        for row, grp in enumerate(self._groups):
            qty = len(grp.references)
            preview = ",".join(grp.references[:3])
            if qty > 3:
                preview += f"+{qty - 3}"
            idx = self.list_ctrl.InsertItem(row, f"{preview} ({qty})")
            self.list_ctrl.SetItem(idx, 1, grp.label)
            self.list_ctrl.SetItem(idx, 2, grp.status.value)
            src = self._resolved_source.get(
                grp.group_key,
                ModelSource.EXISTING.value if not grp.needs_fix else "—",
            )
            fname = self._resolved_file.get(
                grp.group_key,
                Path(grp.existing_paths[0]).name if grp.existing_paths else "—",
            )
            self.list_ctrl.SetItem(idx, 3, src)
            self.list_ctrl.SetItem(idx, 4, fname)
            self.list_ctrl.CheckItem(idx, grp.needs_fix)

            if grp.status is ModelStatus.MISSING:
                missing += qty
                self.list_ctrl.SetItemTextColour(idx, wx.Colour(180, 95, 0))
            elif grp.status is ModelStatus.BROKEN:
                broken += qty
                self.list_ctrl.SetItemTextColour(idx, wx.Colour(180, 35, 35))
            elif grp.status is ModelStatus.SKIPPED:
                skipped += qty
                self.list_ctrl.SetItemTextColour(idx, wx.Colour(120, 120, 130))
            else:
                present += qty
                self.list_ctrl.SetItemTextColour(idx, wx.Colour(30, 120, 45))

        self.summary_label.SetLabel(
            f"Groups: {len(self._groups)} | Missing: {missing} | "
            f"Broken: {broken} | Skipped: {skipped} | Present: {present}"
        )

    def _on_scan(self, _event: wx.Event) -> None:
        if self._busy:
            return
        adapter = self._get_adapter()
        try:
            fps = adapter.get_footprints_3d_info(selected_only=self.selected_only_cb.GetValue())
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return
        self._groups = group_footprints_for_3d(
            fps,
            treat_broken_as_missing=self.broken_cb.GetValue(),
        )
        self._resolved_source.clear()
        self._resolved_file.clear()
        self._populate_table()
        self.gauge.SetValue(0)
        self._set_status(f"Scanned {len(fps)} footprint(s) into {len(self._groups)} group(s).")

    def _on_auto_fix(self, _event: wx.Event) -> None:
        if self._busy:
            return
        targets = [
            grp for row, grp in enumerate(self._groups) if self.list_ctrl.IsItemChecked(row)
        ]
        if not targets:
            self._set_status("No rows checked for 3D model auto-fix.")
            return

        use_easyeda = self.use_easyeda_cb.GetValue()
        use_kicad = self.use_kicad_cb.GetValue()
        use_placeholder = self.use_placeholder_cb.GetValue()
        if not (use_easyeda or use_kicad or use_placeholder):
            self._set_status(
                "Enable at least one model source (EasyEDA / KiCad Lib / Placeholder)."
            )
            return

        self._busy = True
        self.fix_btn.Enable(False)
        self.scan_btn.Enable(False)
        self.gauge.SetValue(0)
        self._set_status(f"Fetching/generating 3D models for {len(targets)} group(s)...")

        def _worker() -> None:
            DEFAULT_MODELS_DIR.mkdir(parents=True, exist_ok=True)
            kicad_index = (
                build_kicad_3dmodel_index(default_kicad_3dmodel_dirs()) if use_kicad else {}
            )
            assignments: dict[str, str] = {}
            resolved_src: dict[str, str] = {}
            resolved_file: dict[str, str] = {}
            counts = {
                ModelSource.EASYEDA_STEP.value: 0,
                ModelSource.EASYEDA_WRL.value: 0,
                ModelSource.KICAD_LIB.value: 0,
                ModelSource.PLACEHOLDER.value: 0,
                ModelSource.SKIPPED.value: 0,
            }

            total = len(targets)
            for i, grp in enumerate(targets, start=1):
                chosen_path: Path | None = None
                source = ModelSource.SKIPPED

                # 1. EasyEDA/LCSC download
                if use_easyeda and grp.lcsc:
                    fetched = fetch_easyeda_3d_model(grp.lcsc, models_dir=DEFAULT_MODELS_DIR)
                    if fetched is not None:
                        chosen_path, kind = fetched
                        source = (
                            ModelSource.EASYEDA_STEP if kind == "step" else ModelSource.EASYEDA_WRL
                        )

                # 2. KiCad built-in 3D library match
                if chosen_path is None and use_kicad and kicad_index:
                    matched = find_kicad_3dmodel_match(grp.footprint_name, kicad_index)
                    if matched is not None:
                        chosen_path = matched
                        source = ModelSource.KICAD_LIB

                # 3. Procedural VRML placeholder box fallback
                if chosen_path is None and use_placeholder:
                    z_h, rgb, _cat = guess_package_profile(
                        grp.footprint_name,
                        grp.value,
                        grp.description,
                        grp.width_mm,
                        grp.height_mm,
                    )
                    safe = _SAFE_FILE_RE.sub("_", grp.label)[:48] or "part"
                    out_file = (
                        DEFAULT_MODELS_DIR
                        / f"placeholder_{safe}_{grp.width_mm:.1f}x{grp.height_mm:.1f}.wrl"
                    )
                    if not out_file.exists():
                        vrml = generate_vrml_box(grp.width_mm, grp.height_mm, z_h, rgb=rgb)
                        out_file.write_text(vrml, encoding="utf-8")
                    chosen_path = out_file
                    source = ModelSource.PLACEHOLDER

                counts[source.value] += 1
                resolved_src[grp.group_key] = source.value
                if chosen_path is not None:
                    resolved_file[grp.group_key] = chosen_path.name
                    for item_id in grp.item_ids:
                        assignments[item_id] = str(chosen_path)
                else:
                    resolved_file[grp.group_key] = "—"

                pct = int(round((i / total) * 100))
                wx.CallAfter(self._on_progress, pct, f"[{i}/{total}] {grp.label}: {source.value}")

            wx.CallAfter(self._on_worker_done, assignments, resolved_src, resolved_file, counts)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_progress(self, pct: int, msg: str) -> None:
        self.gauge.SetValue(max(0, min(100, pct)))
        self._set_status(msg)

    def _on_worker_done(
        self,
        assignments: dict[str, str],
        resolved_src: dict[str, str],
        resolved_file: dict[str, str],
        counts: dict[str, int],
    ) -> None:
        self._busy = False
        self.fix_btn.Enable(True)
        self.scan_btn.Enable(True)
        self._resolved_source.update(resolved_src)
        self._resolved_file.update(resolved_file)

        attached = 0
        if assignments:
            try:
                attached = self._get_adapter().attach_3d_models(
                    assignments,
                    "KiCad Toolkit: Auto-attach 3D models",
                    replace_existing=True,
                )
            except Exception as exc:
                self._set_status(f"Attach failed: {exc}")
                wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
                self._populate_table()
                return

        self._populate_table()
        self.gauge.SetValue(100)
        summary = (
            f"Attached {attached} footprint(s) — "
            f"STEP: {counts[ModelSource.EASYEDA_STEP.value]}, "
            f"WRL: {counts[ModelSource.EASYEDA_WRL.value]}, "
            f"KiCad: {counts[ModelSource.KICAD_LIB.value]}, "
            f"Placeholder: {counts[ModelSource.PLACEHOLDER.value]}, "
            f"Skipped: {counts[ModelSource.SKIPPED.value]}"
        )
        self._set_status(summary)

    def _on_select_on_pcb(self, _event: wx.Event) -> None:
        row = self.list_ctrl.GetFirstSelected()
        if row < 0 or row >= len(self._groups):
            return
        grp = self._groups[row]
        try:
            n = self._get_adapter().select_items_by_ids(grp.item_ids)
            self._set_status(f"Selected {n} footprint(s) for {grp.label}.")
        except Exception as exc:
            self._set_status(str(exc))

    def _on_open_dir(self, _event: wx.Event) -> None:
        DEFAULT_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(DEFAULT_MODELS_DIR))  # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(DEFAULT_MODELS_DIR)])
            else:
                subprocess.Popen(["xdg-open", str(DEFAULT_MODELS_DIR)])
        except Exception as exc:
            self._set_status(f"Could not open folder: {exc}")
