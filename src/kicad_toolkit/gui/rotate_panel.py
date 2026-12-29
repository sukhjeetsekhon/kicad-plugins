"""UI panel for Tool 2: Rotate In-Place."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import AdapterError, EditorAdapter
from ..tools.rotate_in_place import AngleMode, PivotMode, compute_rotate_in_place
from .icons import attach_icon


class RotateInPlacePanel(scrolledpanel.ScrolledPanel):
    """Compact panel for rotating each selected footprint around its own pivot."""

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

        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Options")
        grid = wx.FlexGridSizer(rows=2, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Pivot:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.pivot_choice = wx.Choice(
            self,
            choices=[
                "Bounding box center (visual)",
                "Footprint origin (Pin 1 / anchor)",
            ],
        )
        self.pivot_choice.SetSelection(0)
        grid.Add(self.pivot_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Angle mode:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.mode_choice = wx.Choice(
            self,
            choices=[
                "Relative (add to current)",
                "Absolute (set exact angle)",
            ],
        )
        self.mode_choice.SetSelection(0)
        grid.Add(self.mode_choice, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.ALL, 8)

        # Quick rotation buttons
        quick_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Quick Rotate (Relative)")
        btn_ccw = wx.Button(self, label="+90° CCW")
        btn_cw = wx.Button(self, label="-90° CW")
        btn_180 = wx.Button(self, label="180°")
        attach_icon(btn_cw, "rot_cw")
        attach_icon(btn_180, "rot_180")
        attach_icon(btn_ccw, "rot_ccw")
        quick_box.Add(btn_cw, 1, wx.RIGHT, 6)
        quick_box.Add(btn_180, 1, wx.RIGHT, 6)
        quick_box.Add(btn_ccw, 1)
        root.Add(quick_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Custom angle
        custom_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Custom Angle (°)")
        self.angle_input = wx.TextCtrl(self, value="90")
        btn_apply = wx.Button(self, label="Apply")
        custom_box.Add(self.angle_input, 1, wx.RIGHT, 6)
        custom_box.Add(btn_apply, 0)
        root.Add(custom_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_cw.Bind(wx.EVT_BUTTON, lambda _e: self._apply(-90.0, AngleMode.RELATIVE))
        btn_180.Bind(wx.EVT_BUTTON, lambda _e: self._apply(180.0, AngleMode.RELATIVE))
        btn_ccw.Bind(wx.EVT_BUTTON, lambda _e: self._apply(90.0, AngleMode.RELATIVE))
        btn_apply.Bind(wx.EVT_BUTTON, self._on_apply_custom)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _selected_pivot(self) -> PivotMode:
        return PivotMode.ORIGIN if self.pivot_choice.GetSelection() == 1 else PivotMode.BBOX_CENTER

    def _selected_angle_mode(self) -> AngleMode:
        return AngleMode.ABSOLUTE if self.mode_choice.GetSelection() == 1 else AngleMode.RELATIVE

    def _on_apply_custom(self, _event: wx.Event) -> None:
        raw = self.angle_input.GetValue().strip()
        try:
            angle = float(raw)
        except ValueError:
            wx.MessageBox(f"Invalid angle: '{raw}'", "KiCad Toolkit", parent=self)
            return
        self._apply(angle, self._selected_angle_mode())

    def _apply(self, angle_deg: float, angle_mode: AngleMode) -> None:
        pivot = self._selected_pivot()
        mode_word = "relative" if angle_mode is AngleMode.RELATIVE else "absolute"
        desc = f"KiCad Toolkit: Rotate in-place ({angle_deg:g}° {mode_word})"
        try:
            adapter = self._get_adapter()
            items = adapter.get_selected_items()
            if not items:
                self._set_status("Select at least 1 footprint first.")
                return
            transforms = compute_rotate_in_place(
                items,
                angle_deg=angle_deg,
                pivot_mode=pivot,
                angle_mode=angle_mode,
            )
            count = adapter.apply_transforms(transforms, desc)
            self._set_status(f"Rotated {count} footprint(s) by {angle_deg:g}° ({mode_word}).")
        except AdapterError as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
