"""UI panel for Tool 5: RefDes / Silkscreen Tidy."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.models import FieldTidySpec, RefPlacement
from ..core.units import Unit, to_nm


class RefDesTidyPanel(scrolledpanel.ScrolledPanel):
    """Batch resize, orient, position, and toggle visibility of Reference/Value fields."""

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

        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Scope & Placement")
        grid = wx.FlexGridSizer(rows=4, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Apply to:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.scope_choice = wx.Choice(
            self,
            choices=["Selected footprints", "All footprints on board"],
        )
        self.scope_choice.SetSelection(0)
        grid.Add(self.scope_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="RefDes position:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.pos_choice = wx.Choice(
            self,
            choices=[
                "Keep current",
                "Center on footprint",
                "Above footprint",
                "Below footprint",
                "Left of footprint",
                "Right of footprint",
            ],
        )
        self.pos_choice.SetSelection(0)
        grid.Add(self.pos_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Offset (mm):"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.offset_input = wx.TextCtrl(self, value="0.8")
        grid.Add(self.offset_input, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="RefDes angle:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.angle_choice = wx.Choice(
            self,
            choices=["Keep current", "0° (readable)", "90°", "-90°", "180°"],
        )
        self.angle_choice.SetSelection(1)
        grid.Add(self.angle_choice, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.ALL, 8)

        size_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Text Size (mm)")
        size_grid = wx.FlexGridSizer(rows=2, cols=2, vgap=6, hgap=8)
        size_grid.AddGrowableCol(1, 1)

        self.resize_cb = wx.CheckBox(self, label="Set Height / Thickness")
        self.resize_cb.SetValue(True)
        size_grid.Add(self.resize_cb, 0, wx.ALIGN_CENTER_VERTICAL)
        dims = wx.BoxSizer(wx.HORIZONTAL)
        self.height_input = wx.TextCtrl(self, value="1.0", size=(60, -1))
        self.thick_input = wx.TextCtrl(self, value="0.15", size=(60, -1))
        dims.Add(self.height_input, 1, wx.RIGHT, 6)
        dims.Add(self.thick_input, 1)
        size_grid.Add(dims, 1, wx.EXPAND)
        size_box.Add(size_grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(size_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        vis_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Field Visibility")
        vis_grid = wx.FlexGridSizer(rows=2, cols=2, vgap=6, hgap=8)
        vis_grid.AddGrowableCol(1, 1)

        vis_grid.Add(wx.StaticText(self, label="Reference:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.ref_vis_choice = wx.Choice(self, choices=["Keep", "Show", "Hide"])
        self.ref_vis_choice.SetSelection(0)
        vis_grid.Add(self.ref_vis_choice, 1, wx.EXPAND)

        vis_grid.Add(wx.StaticText(self, label="Value:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.val_vis_choice = wx.Choice(self, choices=["Keep", "Show", "Hide"])
        self.val_vis_choice.SetSelection(2)
        vis_grid.Add(self.val_vis_choice, 1, wx.EXPAND)
        vis_box.Add(vis_grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(vis_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_apply = wx.Button(self, label="Apply RefDes Tidy")
        root.Add(btn_apply, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        btn_apply.Bind(wx.EVT_BUTTON, self._on_apply)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    @staticmethod
    def _parse_tri_bool(choice: wx.Choice) -> bool | None:
        idx = choice.GetSelection()
        if idx == 1:
            return True
        if idx == 2:
            return False
        return None

    def _on_apply(self, _event: wx.Event) -> None:
        try:
            offset_nm = to_nm(float(self.offset_input.GetValue().strip()), Unit.MM)
        except ValueError:
            wx.MessageBox("Invalid offset value.", "KiCad Toolkit", parent=self)
            return

        ref_h: int | None = None
        ref_t: int | None = None
        if self.resize_cb.GetValue():
            try:
                ref_h = to_nm(float(self.height_input.GetValue().strip()), Unit.MM)
                ref_t = to_nm(float(self.thick_input.GetValue().strip()), Unit.MM)
            except ValueError:
                wx.MessageBox("Invalid text height/thickness.", "KiCad Toolkit", parent=self)
                return

        placement = [
            RefPlacement.KEEP,
            RefPlacement.CENTER,
            RefPlacement.ABOVE,
            RefPlacement.BELOW,
            RefPlacement.LEFT,
            RefPlacement.RIGHT,
        ][self.pos_choice.GetSelection()]
        angle_deg = [None, 0.0, 90.0, -90.0, 180.0][self.angle_choice.GetSelection()]

        spec = FieldTidySpec(
            scope_all=self.scope_choice.GetSelection() == 1,
            ref_placement=placement,
            ref_offset_nm=offset_nm,
            ref_height_nm=ref_h,
            ref_thickness_nm=ref_t,
            ref_angle_deg=angle_deg,
            ref_visible=self._parse_tri_bool(self.ref_vis_choice),
            value_visible=self._parse_tri_bool(self.val_vis_choice),
        )
        try:
            count = self._get_adapter().tidy_footprint_fields(
                spec, "KiCad Toolkit: RefDes / Silkscreen Tidy"
            )
            if count == 0:
                self._set_status("No matching footprints found to tidy.")
            else:
                self._set_status(f"Tidied fields on {count} footprint(s).")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
