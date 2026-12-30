"""UI panel for Tool 7: Matrix / Array Visualizer with drag-to-space preview."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.units import Unit, to_nm
from ..tools.matrix_layout import (
    MatrixAnchor,
    MatrixOrder,
    StartCorner,
    auto_grid_dims,
    compute_matrix_layout,
    generate_slot_order,
)


class _MatrixPreview(wx.Panel):
    """Interactive 2D matrix preview canvas; drag to adjust X/Y pitch live."""

    def __init__(
        self,
        parent: wx.Window,
        on_pitch_drag: Callable[[float, float], None],
    ) -> None:
        super().__init__(parent, size=(-1, 200))
        self.SetMinSize((-1, 180))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._on_pitch_drag = on_pitch_drag
        self._rows = 3
        self._cols = 4
        self._count = 12
        self._pitch_x_mm = 5.0
        self._pitch_y_mm = 5.0
        self._order = MatrixOrder.SERPENTINE_ROWS
        self._corner = StartCorner.TOP_LEFT
        self._show_arrows = True
        self._dragging = False
        self._drag_origin = (0, 0)
        self._drag_start_pitch = (5.0, 5.0)

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_down)
        self.Bind(wx.EVT_LEFT_UP, self._on_up)
        self.Bind(wx.EVT_MOTION, self._on_motion)

    def update_params(
        self,
        rows: int,
        cols: int,
        count: int,
        pitch_x_mm: float,
        pitch_y_mm: float,
        order: MatrixOrder,
        corner: StartCorner,
        show_arrows: bool,
    ) -> None:
        self._rows = max(1, rows)
        self._cols = max(1, cols)
        self._count = max(1, min(count, self._rows * self._cols))
        self._pitch_x_mm = max(0.2, pitch_x_mm)
        self._pitch_y_mm = max(0.2, pitch_y_mm)
        self._order = order
        self._corner = corner
        self._show_arrows = show_arrows
        self.Refresh()

    def _on_down(self, event: wx.MouseEvent) -> None:
        self._dragging = True
        self._drag_origin = (event.GetX(), event.GetY())
        self._drag_start_pitch = (self._pitch_x_mm, self._pitch_y_mm)
        self.CaptureMouse()

    def _on_up(self, _event: wx.MouseEvent) -> None:
        if self._dragging:
            self._dragging = False
            if self.HasCapture():
                self.ReleaseMouse()

    def _on_motion(self, event: wx.MouseEvent) -> None:
        if not self._dragging or not event.Dragging():
            return
        dx = event.GetX() - self._drag_origin[0]
        dy = event.GetY() - self._drag_origin[1]
        new_px = max(0.5, self._drag_start_pitch[0] + dx * 0.1)
        new_py = max(0.5, self._drag_start_pitch[1] + dy * 0.1)
        self._on_pitch_drag(new_px, new_py)

    def _on_paint(self, _event: wx.Event) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(wx.Colour(248, 250, 252)))
        dc.Clear()

        w, h = self.GetClientSize()
        pad = 24
        span_x = max(1.0, (self._cols - 1) * self._pitch_x_mm)
        span_y = max(1.0, (self._rows - 1) * self._pitch_y_mm)
        scale_x = (w - 2 * pad) / span_x if self._cols > 1 else 1.0
        scale_y = (h - 2 * pad - 14) / span_y if self._rows > 1 else 1.0
        scale = min(scale_x, scale_y) if (self._cols > 1 or self._rows > 1) else 1.0

        draw_w = (self._cols - 1) * self._pitch_x_mm * scale
        draw_h = (self._rows - 1) * self._pitch_y_mm * scale
        ox = (w - draw_w) / 2.0
        oy = (h - draw_h) / 2.0 + 6

        slots = generate_slot_order(self._rows, self._cols, self._order, self._corner)
        active = slots[: self._count]
        pts = [
            (round(ox + c * self._pitch_x_mm * scale), round(oy + r * self._pitch_y_mm * scale))
            for r, c in active
        ]

        if self._show_arrows and len(pts) > 1:
            dc.SetPen(wx.Pen(wx.Colour(29, 78, 216), 2))
            for (x1, y1), (x2, y2) in zip(pts, pts[1:], strict=False):
                dc.DrawLine(x1, y1, x2, y2)

        dc.SetFont(wx.Font(7, wx.FONTFAMILY_SWISS, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD))
        for idx, (px, py) in enumerate(pts, start=1):
            dc.SetPen(wx.Pen(wx.Colour(30, 41, 59), 1))
            dc.SetBrush(wx.Brush(wx.Colour(59, 130, 246) if idx == 1 else wx.Colour(226, 232, 240)))
            dc.DrawRectangle(px - 8, py - 8, 16, 16)
            dc.SetTextForeground(wx.WHITE if idx == 1 else wx.Colour(15, 23, 42))
            tw, th = dc.GetTextExtent(str(idx))
            dc.DrawText(str(idx), px - tw // 2, py - th // 2)

        total_w = (self._cols - 1) * self._pitch_x_mm
        total_h = (self._rows - 1) * self._pitch_y_mm
        dc.SetTextForeground(wx.Colour(71, 85, 105))
        dc.DrawText(
            f"{self._rows}x{self._cols} | {total_w:.1f} x {total_h:.1f} mm | drag to adjust pitch",
            8,
            4,
        )


class MatrixPanel(scrolledpanel.ScrolledPanel):
    """Arrange selected footprints into a configurable Rows x Cols matrix."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._updating_drag = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Matrix Parameters")
        grid = wx.FlexGridSizer(rows=6, cols=2, vgap=5, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Rows / Cols:"), 0, wx.ALIGN_CENTER_VERTICAL)
        rc_row = wx.BoxSizer(wx.HORIZONTAL)
        self.rows_spin = wx.SpinCtrl(self, min=1, max=64, initial=3, size=(58, -1))
        self.cols_spin = wx.SpinCtrl(self, min=1, max=64, initial=4, size=(58, -1))
        btn_auto = wx.Button(self, label="Auto", size=(48, -1))
        rc_row.Add(self.rows_spin, 1, wx.RIGHT, 4)
        rc_row.Add(self.cols_spin, 1, wx.RIGHT, 4)
        rc_row.Add(btn_auto, 0)
        grid.Add(rc_row, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Pitch X / Y:"), 0, wx.ALIGN_CENTER_VERTICAL)
        p_row = wx.BoxSizer(wx.HORIZONTAL)
        self.pitch_x_input = wx.TextCtrl(self, value="5.0", size=(58, -1))
        self.pitch_y_input = wx.TextCtrl(self, value="5.0", size=(58, -1))
        self.unit_choice = wx.Choice(self, choices=["mm", "mil", "in"])
        self.unit_choice.SetSelection(0)
        p_row.Add(self.pitch_x_input, 1, wx.RIGHT, 4)
        p_row.Add(self.pitch_y_input, 1, wx.RIGHT, 4)
        p_row.Add(self.unit_choice, 0)
        grid.Add(p_row, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Order:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.order_choice = wx.Choice(
            self,
            choices=["Serpentine Rows", "Row-major", "Serpentine Cols", "Col-major"],
        )
        self.order_choice.SetSelection(0)
        grid.Add(self.order_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Start corner:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.corner_choice = wx.Choice(
            self,
            choices=["Top-Left", "Top-Right", "Bottom-Left", "Bottom-Right"],
        )
        self.corner_choice.SetSelection(0)
        grid.Add(self.corner_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Anchor:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.anchor_choice = wx.Choice(self, choices=["Center of selection", "Top-Left"])
        self.anchor_choice.SetSelection(0)
        grid.Add(self.anchor_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Rotation:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.rot_choice = wx.Choice(
            self,
            choices=["Keep current", "0°", "90°", "-90°", "180°"],
        )
        self.rot_choice.SetSelection(0)
        grid.Add(self.rot_choice, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.ALL, 8)

        self.arrows_cb = wx.CheckBox(self, label="Show data-flow / order arrows")
        self.arrows_cb.SetValue(True)
        root.Add(self.arrows_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        self.preview = _MatrixPreview(self, on_pitch_drag=self._on_pitch_drag)
        root.Add(self.preview, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_apply = wx.Button(self, label="Apply Matrix Layout to Selection")
        root.Add(btn_apply, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_auto.Bind(wx.EVT_BUTTON, self._on_auto_dims)
        self.rows_spin.Bind(wx.EVT_SPINCTRL, lambda _e: self._refresh_preview())
        self.cols_spin.Bind(wx.EVT_SPINCTRL, lambda _e: self._refresh_preview())
        self.pitch_x_input.Bind(wx.EVT_TEXT, lambda _e: self._refresh_preview())
        self.pitch_y_input.Bind(wx.EVT_TEXT, lambda _e: self._refresh_preview())
        self.unit_choice.Bind(wx.EVT_CHOICE, lambda _e: self._refresh_preview())
        self.order_choice.Bind(wx.EVT_CHOICE, lambda _e: self._refresh_preview())
        self.corner_choice.Bind(wx.EVT_CHOICE, lambda _e: self._refresh_preview())
        self.arrows_cb.Bind(wx.EVT_CHECKBOX, lambda _e: self._refresh_preview())
        btn_apply.Bind(wx.EVT_BUTTON, self._on_apply)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)
        self._refresh_preview()

    def _on_pitch_drag(self, px_mm: float, py_mm: float) -> None:
        self._updating_drag = True
        try:
            unit = [Unit.MM, Unit.MIL, Unit.IN][self.unit_choice.GetSelection()]
            factor = 1.0 if unit is Unit.MM else (1.0 / 0.0254 if unit is Unit.MIL else 1.0 / 25.4)
            self.pitch_x_input.SetValue(f"{px_mm * factor:.2f}")
            self.pitch_y_input.SetValue(f"{py_mm * factor:.2f}")
        finally:
            self._updating_drag = False
        self._refresh_preview()

    def _order_mode(self) -> MatrixOrder:
        return [
            MatrixOrder.SERPENTINE_ROWS,
            MatrixOrder.ROW_MAJOR,
            MatrixOrder.SERPENTINE_COLS,
            MatrixOrder.COL_MAJOR,
        ][self.order_choice.GetSelection()]

    def _corner_mode(self) -> StartCorner:
        return [
            StartCorner.TOP_LEFT,
            StartCorner.TOP_RIGHT,
            StartCorner.BOTTOM_LEFT,
            StartCorner.BOTTOM_RIGHT,
        ][self.corner_choice.GetSelection()]

    def _read_pitches(self) -> tuple[int, int, float, float] | None:
        try:
            px = float(self.pitch_x_input.GetValue().strip())
            py = float(self.pitch_y_input.GetValue().strip())
        except ValueError:
            return None
        unit = [Unit.MM, Unit.MIL, Unit.IN][self.unit_choice.GetSelection()]
        px_nm = to_nm(px, unit)
        py_nm = to_nm(py, unit)
        return px_nm, py_nm, px_nm / 1_000_000.0, py_nm / 1_000_000.0

    def _refresh_preview(self) -> None:
        if self._updating_drag:
            return
        parsed = self._read_pitches()
        if parsed is None:
            return
        _x, _y, px_mm, py_mm = parsed
        r = self.rows_spin.GetValue()
        c = self.cols_spin.GetValue()
        self.preview.update_params(
            r, c, r * c, px_mm, py_mm, self._order_mode(), self._corner_mode(),
            self.arrows_cb.GetValue(),
        )

    def _on_auto_dims(self, _event: wx.Event) -> None:
        try:
            items = self._get_adapter().get_selected_items()
        except Exception as exc:
            self._set_status(str(exc))
            return
        if not items:
            self._set_status("Select footprints in KiCad first.")
            return
        r, c = auto_grid_dims(len(items))
        self.rows_spin.SetValue(r)
        self.cols_spin.SetValue(c)
        self._refresh_preview()
        self._set_status(f"Auto grid for {len(items)} footprints: {r}x{c}.")

    def _on_apply(self, _event: wx.Event) -> None:
        parsed = self._read_pitches()
        if parsed is None:
            wx.MessageBox("Invalid pitch X/Y value.", "KiCad Toolkit", parent=self)
            return
        px_nm, py_nm, _xmm, _ymm = parsed
        anchor = (
            MatrixAnchor.TOP_LEFT
            if self.anchor_choice.GetSelection() == 1
            else MatrixAnchor.CENTER
        )
        rot = [None, 0.0, 90.0, -90.0, 180.0][self.rot_choice.GetSelection()]
        try:
            adapter = self._get_adapter()
            items = adapter.get_selected_items()
            if len(items) < 2:
                self._set_status("Select at least 2 footprints for matrix layout.")
                return
            transforms = compute_matrix_layout(
                items,
                rows=self.rows_spin.GetValue(),
                cols=self.cols_spin.GetValue(),
                pitch_x_nm=px_nm,
                pitch_y_nm=py_nm,
                order=self._order_mode(),
                start_corner=self._corner_mode(),
                anchor=anchor,
                rotation_deg=rot,
            )
            count = adapter.apply_transforms(
                transforms, f"KiCad Toolkit: Matrix layout ({len(items)} items)"
            )
            self._set_status(f"Arranged {count} footprint(s) into matrix.")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
