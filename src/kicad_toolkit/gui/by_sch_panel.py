"""UI panel for Tool 11: Place By Schematic."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..tools.place_by_sch import compute_place_by_schematic, parse_schematic_symbols


class BySchPanel(scrolledpanel.ScrolledPanel):
    """Lay out PCB footprints matching their positions in the schematic."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        file_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Schematic File (.kicad_sch)")
        path_row = wx.BoxSizer(wx.HORIZONTAL)
        self.path_input = wx.TextCtrl(self, value="")
        btn_detect = wx.Button(self, label="Auto", size=(48, -1))
        btn_browse = wx.Button(self, label="Browse...", size=(68, -1))
        path_row.Add(self.path_input, 1, wx.RIGHT, 4)
        path_row.Add(btn_detect, 0, wx.RIGHT, 4)
        path_row.Add(btn_browse, 0)
        file_box.Add(path_row, 0, wx.EXPAND | wx.ALL, 6)

        self.subsheets_cb = wx.CheckBox(self, label="Include hierarchical sub-sheets")
        self.subsheets_cb.SetValue(True)
        file_box.Add(self.subsheets_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        root.Add(file_box, 0, wx.EXPAND | wx.ALL, 8)

        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Placement Options")
        grid = wx.FlexGridSizer(rows=3, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Scale factor:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.scale_input = wx.TextCtrl(self, value="0.5")
        grid.Add(self.scale_input, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Scale presets:"), 0, wx.ALIGN_CENTER_VERTICAL)
        presets = wx.BoxSizer(wx.HORIZONTAL)
        for val in ("0.25", "0.5", "0.75", "1.0"):
            b = wx.Button(self, label=f"{val}x", size=(46, -1))
            b.Bind(wx.EVT_BUTTON, lambda _e, v=val: self.scale_input.SetValue(v))
            presets.Add(b, 1, wx.RIGHT, 4)
        grid.Add(presets, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Scope:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.scope_choice = wx.Choice(
            self,
            choices=["All footprints on board", "Selected footprints only"],
        )
        self.scope_choice.SetSelection(0)
        grid.Add(self.scope_choice, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)

        self.sync_rot_cb = wx.CheckBox(self, label="Sync symbol rotation to PCB footprints")
        self.sync_rot_cb.SetValue(False)
        opts_box.Add(self.sync_rot_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_place = wx.Button(self, label="Place By Schematic")
        root.Add(btn_place, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_detect.Bind(wx.EVT_BUTTON, self._on_auto_detect)
        btn_browse.Bind(wx.EVT_BUTTON, self._on_browse)
        btn_place.Bind(wx.EVT_BUTTON, self._on_place)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _on_auto_detect(self, _event: wx.Event) -> None:
        try:
            detected = self._get_adapter().get_board_schematic_path()
        except Exception as exc:
            self._set_status(str(exc))
            return
        if detected:
            self.path_input.SetValue(detected)
            self._set_status(f"Found schematic: {Path(detected).name}")
        else:
            self._set_status("Could not auto-detect .kicad_sch. Use Browse...")

    def _on_browse(self, _event: wx.Event) -> None:
        with wx.FileDialog(
            self,
            "Select KiCad Schematic",
            wildcard="KiCad Schematic (*.kicad_sch)|*.kicad_sch",
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        ) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.path_input.SetValue(dlg.GetPath())

    def _on_place(self, _event: wx.Event) -> None:
        raw_path = self.path_input.GetValue().strip()
        if not raw_path:
            self._on_auto_detect(None)
            raw_path = self.path_input.GetValue().strip()
        sch_path = Path(raw_path)
        if not raw_path or not sch_path.exists():
            self._set_status("Select a valid .kicad_sch file first.")
            return

        try:
            scale = float(self.scale_input.GetValue().strip())
        except ValueError:
            wx.MessageBox("Invalid scale factor.", "KiCad Toolkit", parent=self)
            return
        if scale <= 0:
            wx.MessageBox("Scale factor must be greater than 0.", "KiCad Toolkit", parent=self)
            return

        try:
            symbols = parse_schematic_symbols(
                sch_path,
                include_subsheets=self.subsheets_cb.GetValue(),
            )
            if not symbols:
                self._set_status("No schematic symbols found in selected file.")
                return

            adapter = self._get_adapter()
            use_all = self.scope_choice.GetSelection() == 0
            items = adapter.get_all_items() if use_all else adapter.get_selected_items()
            if not items:
                self._set_status("No target footprints found on PCB.")
                return

            transforms = compute_place_by_schematic(
                items,
                symbols,
                scale=scale,
                sync_rotation=self.sync_rot_cb.GetValue(),
            )
            if not transforms:
                self._set_status("No matching references between PCB and schematic.")
                return

            count = adapter.apply_transforms(
                transforms, f"KiCad Toolkit: Place by schematic ({sch_path.name})"
            )
            self._set_status(
                f"Placed {count} footprint(s) from {sch_path.name} (scale {scale:g}x)."
            )
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
