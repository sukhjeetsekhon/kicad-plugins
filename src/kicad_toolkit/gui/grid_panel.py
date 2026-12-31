"""UI panel for Tool 10: Snap to Grid."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.units import Unit, to_nm
from ..tools.align_distribute import ReferenceMode
from ..tools.snap_to_grid import compute_snap_to_grid


class GridPanel(scrolledpanel.ScrolledPanel):
    """Snap selected or all PCB footprints to a user-specified grid."""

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

        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Grid Options")
        grid = wx.FlexGridSizer(rows=3, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Grid size:"), 0, wx.ALIGN_CENTER_VERTICAL)
        size_row = wx.BoxSizer(wx.HORIZONTAL)
        self.grid_input = wx.TextCtrl(self, value="1.0")
        self.unit_choice = wx.Choice(self, choices=["mm", "mil", "in"])
        self.unit_choice.SetSelection(0)
        size_row.Add(self.grid_input, 1, wx.RIGHT, 6)
        size_row.Add(self.unit_choice, 0)
        grid.Add(size_row, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Presets (mm):"), 0, wx.ALIGN_CENTER_VERTICAL)
        presets_row = wx.BoxSizer(wx.HORIZONTAL)
        for val in ("0.5", "1.0", "1.27", "2.54"):
            b = wx.Button(self, label=val, size=(46, -1))
            b.Bind(wx.EVT_BUTTON, lambda _e, v=val: self._set_preset_mm(v))
            presets_row.Add(b, 1, wx.RIGHT, 4)
        grid.Add(presets_row, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Snap by:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.ref_choice = wx.Choice(
            self,
            choices=["Footprint origin", "Bounding box center"],
        )
        self.ref_choice.SetSelection(0)
        grid.Add(self.ref_choice, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.ALL, 8)

        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_sel = wx.Button(self, label="Snap Selection")
        btn_all = wx.Button(self, label="Snap All on Board")
        btn_row.Add(btn_sel, 1, wx.RIGHT, 6)
        btn_row.Add(btn_all, 1)
        root.Add(btn_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_sel.Bind(wx.EVT_BUTTON, lambda _e: self._run_snap(snap_all=False))
        btn_all.Bind(wx.EVT_BUTTON, lambda _e: self._run_snap(snap_all=True))

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _set_preset_mm(self, value: str) -> None:
        self.unit_choice.SetSelection(0)
        self.grid_input.SetValue(value)

    def _run_snap(self, *, snap_all: bool) -> None:
        raw = self.grid_input.GetValue().strip()
        try:
            grid_val = float(raw)
        except ValueError:
            wx.MessageBox(f"Invalid grid size: '{raw}'", "KiCad Toolkit", parent=self)
            return
        if grid_val <= 0:
            wx.MessageBox("Grid size must be greater than 0.", "KiCad Toolkit", parent=self)
            return

        unit = [Unit.MM, Unit.MIL, Unit.IN][self.unit_choice.GetSelection()]
        grid_nm = to_nm(grid_val, unit)
        ref_mode = (
            ReferenceMode.BBOX if self.ref_choice.GetSelection() == 1 else ReferenceMode.ORIGIN
        )
        scope_label = "all footprints" if snap_all else "selected footprints"
        desc = f"KiCad Toolkit: Snap {scope_label} to {grid_val:g} {unit.value} grid"

        try:
            adapter = self._get_adapter()
            items = adapter.get_all_items() if snap_all else adapter.get_selected_items()
            if not items:
                self._set_status(
                    "No footprints found on board."
                    if snap_all
                    else "Select at least 1 footprint first."
                )
                return
            transforms = compute_snap_to_grid(items, grid_nm=grid_nm, ref_mode=ref_mode)
            count = adapter.apply_transforms(transforms, desc)
            self._set_status(
                f"Snapped {count} footprint(s) to {grid_val:g} {unit.value} grid."
            )
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
