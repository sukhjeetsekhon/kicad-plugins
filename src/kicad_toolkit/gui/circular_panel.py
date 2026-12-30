"""UI panel for Tool 6: Circular / Radial Placement with live 2D preview."""

from __future__ import annotations

import math
from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.units import Unit, to_nm
from ..tools.circular_place import RadialRotateMode, compute_circular_placement


class _CirclePreview(wx.Panel):
    """Lightweight 2D preview canvas for circular/arc footprint placement."""

    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent, size=(-1, 180))
        self.SetMinSize((-1, 160))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._count = 8
        self._radius_mm = 10.0
        self._start_deg = 90.0
        self._sweep_deg = 360.0
        self._rot_mode = RadialRotateMode.OUTWARD
        self.Bind(wx.EVT_PAINT, self._on_paint)

    def update_params(
        self,
        count: int,
        radius_mm: float,
        start_deg: float,
        sweep_deg: float,
        rot_mode: RadialRotateMode,
    ) -> None:
        self._count = max(1, count)
        self._radius_mm = max(0.1, radius_mm)
        self._start_deg = start_deg
        self._sweep_deg = sweep_deg
        self._rot_mode = rot_mode
        self.Refresh()

    def _on_paint(self, _event: wx.Event) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(wx.Colour(248, 250, 252)))
        dc.Clear()

        w, h = self.GetClientSize()
        cx, cy = w // 2, h // 2
        draw_r = max(20, min(w, h) // 2 - 22)

        dc.SetPen(wx.Pen(wx.Colour(203, 213, 225), 1, wx.PENSTYLE_SHORT_DASH))
        dc.SetBrush(wx.TRANSPARENT_BRUSH)
        dc.DrawCircle(cx, cy, draw_r)
        dc.DrawLine(cx - 8, cy, cx + 8, cy)
        dc.DrawLine(cx, cy - 8, cx, cy + 8)

        n = self._count
        is_full = math.isclose(abs(self._sweep_deg), 360.0, abs_tol=1e-6)
        step = self._sweep_deg / n if (is_full or n == 1) else self._sweep_deg / (n - 1)

        dc.SetFont(wx.Font(7, wx.FONTFAMILY_SWISS, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD))
        for i in range(n):
            theta_deg = self._start_deg + i * step
            rad = math.radians(theta_deg)
            px = cx + round(draw_r * math.cos(rad))
            py = cy - round(draw_r * math.sin(rad))

            if self._rot_mode is not RadialRotateMode.KEEP:
                tick_deg = (
                    theta_deg
                    if self._rot_mode is RadialRotateMode.OUTWARD
                    else (theta_deg + 180.0 if self._rot_mode is RadialRotateMode.INWARD
                          else theta_deg + 90.0)
                )
                tr = math.radians(tick_deg)
                dc.SetPen(wx.Pen(wx.Colour(29, 78, 216), 2))
                dc.DrawLine(px, py, px + round(10 * math.cos(tr)), py - round(10 * math.sin(tr)))

            dc.SetPen(wx.Pen(wx.Colour(30, 41, 59), 1))
            dc.SetBrush(wx.Brush(wx.Colour(59, 130, 246)))
            dc.DrawCircle(px, py, 6)
            dc.SetTextForeground(wx.Colour(15, 23, 42))
            dc.DrawText(str(i + 1), px + 7, py - 6)

        dc.SetTextForeground(wx.Colour(71, 85, 105))
        dc.DrawText(f"R = {self._radius_mm:.2f} mm | N = {n}", 8, 6)


class CircularPanel(scrolledpanel.ScrolledPanel):
    """Arrange selected footprints around a circle or arc."""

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

        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Circle / Arc Parameters")
        grid = wx.FlexGridSizer(rows=5, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Radius:"), 0, wx.ALIGN_CENTER_VERTICAL)
        rad_row = wx.BoxSizer(wx.HORIZONTAL)
        self.radius_input = wx.TextCtrl(self, value="10.0")
        self.unit_choice = wx.Choice(self, choices=["mm", "mil", "in"])
        self.unit_choice.SetSelection(0)
        rad_row.Add(self.radius_input, 1, wx.RIGHT, 6)
        rad_row.Add(self.unit_choice, 0)
        grid.Add(rad_row, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Start angle (°):"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.start_input = wx.TextCtrl(self, value="90.0")
        grid.Add(self.start_input, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Sweep angle (°):"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.sweep_input = wx.TextCtrl(self, value="360.0")
        grid.Add(self.sweep_input, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Auto-rotate:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.rot_choice = wx.Choice(
            self,
            choices=["Point outward", "Point inward", "Tangent", "Keep current"],
        )
        self.rot_choice.SetSelection(0)
        grid.Add(self.rot_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Preview count:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.preview_count = wx.SpinCtrl(self, min=2, max=128, initial=8)
        grid.Add(self.preview_count, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.ALL, 8)

        self.preview = _CirclePreview(self)
        root.Add(self.preview, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_apply = wx.Button(self, label="Apply Circular Placement to Selection")
        root.Add(btn_apply, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        for ctrl in (self.radius_input, self.start_input, self.sweep_input):
            ctrl.Bind(wx.EVT_TEXT, lambda _e: self._refresh_preview())
        self.unit_choice.Bind(wx.EVT_CHOICE, lambda _e: self._refresh_preview())
        self.rot_choice.Bind(wx.EVT_CHOICE, lambda _e: self._refresh_preview())
        self.preview_count.Bind(wx.EVT_SPINCTRL, lambda _e: self._refresh_preview())
        btn_apply.Bind(wx.EVT_BUTTON, self._on_apply)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)
        self._refresh_preview()

    def _rot_mode(self) -> RadialRotateMode:
        return [
            RadialRotateMode.OUTWARD,
            RadialRotateMode.INWARD,
            RadialRotateMode.TANGENT,
            RadialRotateMode.KEEP,
        ][self.rot_choice.GetSelection()]

    def _read_params(self) -> tuple[int, float, float, float] | None:
        try:
            radius = float(self.radius_input.GetValue().strip())
            start = float(self.start_input.GetValue().strip())
            sweep = float(self.sweep_input.GetValue().strip())
        except ValueError:
            return None
        unit = [Unit.MM, Unit.MIL, Unit.IN][self.unit_choice.GetSelection()]
        radius_nm = to_nm(radius, unit)
        radius_mm = radius_nm / 1_000_000.0
        return radius_nm, radius_mm, start, sweep

    def _refresh_preview(self) -> None:
        parsed = self._read_params()
        if parsed is None:
            return
        _nm, radius_mm, start, sweep = parsed
        self.preview.update_params(
            self.preview_count.GetValue(), radius_mm, start, sweep, self._rot_mode()
        )

    def _on_apply(self, _event: wx.Event) -> None:
        parsed = self._read_params()
        if parsed is None:
            wx.MessageBox("Invalid circle/arc parameter.", "KiCad Toolkit", parent=self)
            return
        radius_nm, _mm, start, sweep = parsed
        try:
            adapter = self._get_adapter()
            items = adapter.get_selected_items()
            if len(items) < 2:
                self._set_status("Select at least 2 footprints to arrange in a circle.")
                return
            self.preview_count.SetValue(len(items))
            self._refresh_preview()
            transforms = compute_circular_placement(
                items,
                radius_nm=radius_nm,
                start_angle_deg=start,
                sweep_angle_deg=sweep,
                rotate_mode=self._rot_mode(),
            )
            count = adapter.apply_transforms(
                transforms, f"KiCad Toolkit: Circular placement ({len(items)} items)"
            )
            self._set_status(f"Arranged {count} footprint(s) on circle/arc.")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
