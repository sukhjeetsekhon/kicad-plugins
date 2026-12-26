"""UI panel for Tool 3: Header Pin Silkscreen Labeler."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.grid

from ..core.adapters import AdapterError, EditorAdapter
from ..core.models import HeaderSnapshot
from ..core.units import Unit, to_nm
from ..tools.header_labels import (
    LabelLayerMode,
    LabelOrientationMode,
    LabelSide,
    compute_header_labels,
    default_labels_for_header,
    label_group_name,
)


class HeaderLabelsPanel(wx.Panel):
    """Compact panel for creating silkscreen labels aligned with header pads."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._current_header: HeaderSnapshot | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        # Header loader row
        top_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_load = wx.Button(self, label="Load Selected Header")
        self.header_label = wx.StaticText(self, label="No header loaded")
        top_row.Add(btn_load, 0, wx.RIGHT, 8)
        top_row.Add(self.header_label, 1, wx.ALIGN_CENTER_VERTICAL)
        root.Add(top_row, 0, wx.EXPAND | wx.ALL, 8)

        # Cleanup / replace checkboxes
        flags_row = wx.BoxSizer(wx.HORIZONTAL)
        self.strip_prefix_cb = wx.CheckBox(self, label='Strip "/" prefix')
        self.strip_prefix_cb.SetValue(True)
        self.skip_nc_cb = wx.CheckBox(self, label="Skip unconnected")
        self.skip_nc_cb.SetValue(True)
        flags_row.Add(self.strip_prefix_cb, 0, wx.RIGHT, 12)
        flags_row.Add(self.skip_nc_cb, 0)
        root.Add(flags_row, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Editable pin grid
        self.grid = wx.grid.Grid(self)
        self.grid.CreateGrid(0, 3)
        self.grid.SetColLabelValue(0, "Pin")
        self.grid.SetColLabelValue(1, "Net")
        self.grid.SetColLabelValue(2, "Label (editable)")
        self.grid.HideRowLabels()
        self.grid.SetColSize(0, 48)
        self.grid.SetColSize(1, 130)
        self.grid.SetColSize(2, 145)
        root.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Placement options
        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Placement & Style")
        opt_grid = wx.FlexGridSizer(rows=4, cols=2, vgap=5, hgap=8)
        opt_grid.AddGrowableCol(1, 1)

        opt_grid.Add(wx.StaticText(self, label="Layer:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.layer_choice = wx.Choice(
            self,
            choices=[
                "Auto (match side)",
                "Front (F.SilkS)",
                "Back (B.SilkS)",
                "Both sides",
            ],
        )
        self.layer_choice.SetSelection(0)
        opt_grid.Add(self.layer_choice, 1, wx.EXPAND)

        opt_grid.Add(wx.StaticText(self, label="Side (1-row):"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.side_choice = wx.Choice(self, choices=["Auto", "Right", "Left", "Top", "Bottom"])
        self.side_choice.SetSelection(0)
        opt_grid.Add(self.side_choice, 1, wx.EXPAND)

        opt_grid.Add(wx.StaticText(self, label="Orientation:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.orient_choice = wx.Choice(
            self,
            choices=["Auto (perpendicular)", "0°", "90°", "-90°", "180°"],
        )
        self.orient_choice.SetSelection(0)
        opt_grid.Add(self.orient_choice, 1, wx.EXPAND)

        opt_grid.Add(wx.StaticText(self, label="Offset / H / T (mm):"), 0, wx.ALIGN_CENTER_VERTICAL)
        dims_row = wx.BoxSizer(wx.HORIZONTAL)
        self.offset_input = wx.TextCtrl(self, value="1.0", size=(52, -1))
        self.height_input = wx.TextCtrl(self, value="1.0", size=(52, -1))
        self.thick_input = wx.TextCtrl(self, value="0.15", size=(52, -1))
        dims_row.Add(self.offset_input, 1, wx.RIGHT, 4)
        dims_row.Add(self.height_input, 1, wx.RIGHT, 4)
        dims_row.Add(self.thick_input, 1)
        opt_grid.Add(dims_row, 1, wx.EXPAND)

        opts_box.Add(opt_grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Replace checkbox + Generate button
        self.replace_cb = wx.CheckBox(self, label="Replace existing labels for this header")
        self.replace_cb.SetValue(True)
        root.Add(self.replace_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        btn_generate = wx.Button(self, label="Generate Silkscreen Labels")
        root.Add(btn_generate, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_load.Bind(wx.EVT_BUTTON, self._on_load_header)
        btn_generate.Bind(wx.EVT_BUTTON, self._on_generate)
        self.strip_prefix_cb.Bind(wx.EVT_CHECKBOX, self._refresh_default_labels)
        self.skip_nc_cb.Bind(wx.EVT_CHECKBOX, self._refresh_default_labels)

        self.SetSizer(root)

    def _populate_grid(self, header: HeaderSnapshot) -> None:
        rows = self.grid.GetNumberRows()
        if rows > 0:
            self.grid.DeleteRows(0, rows)

        defaults = default_labels_for_header(
            header,
            strip_prefix=self.strip_prefix_cb.GetValue(),
            skip_unconnected=self.skip_nc_cb.GetValue(),
        )
        self.grid.AppendRows(len(header.pads))
        for row_idx, pad in enumerate(header.pads):
            self.grid.SetCellValue(row_idx, 0, pad.number)
            self.grid.SetCellValue(row_idx, 1, pad.net_name)
            self.grid.SetCellValue(row_idx, 2, defaults.get(pad.number, ""))
            self.grid.SetReadOnly(row_idx, 0, True)
            self.grid.SetReadOnly(row_idx, 1, True)

    def _refresh_default_labels(self, _event: wx.Event) -> None:
        if self._current_header is not None:
            self._populate_grid(self._current_header)

    def _on_load_header(self, _event: wx.Event) -> None:
        try:
            adapter = self._get_adapter()
            header = adapter.get_selected_header()
        except AdapterError as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return

        if header is None:
            self._set_status("Select a header footprint in KiCad first.")
            return
        if not header.pads:
            self._set_status(f"{header.reference} has no readable pads.")
            return

        self._current_header = header
        side_str = "Bottom" if header.is_bottom_side else "Top"
        self.header_label.SetLabel(f"{header.reference} ({len(header.pads)} pins, {side_str})")
        self._populate_grid(header)
        self._set_status(f"Loaded {header.reference} with {len(header.pads)} pad(s).")

    def _read_mm(self, ctrl: wx.TextCtrl, name: str) -> int | None:
        raw = ctrl.GetValue().strip()
        try:
            value = float(raw)
        except ValueError:
            wx.MessageBox(f"Invalid {name} value: '{raw}'", "KiCad Toolkit", parent=self)
            return None
        return to_nm(value, Unit.MM)

    def _on_generate(self, _event: wx.Event) -> None:
        if self._current_header is None:
            self._set_status("Click 'Load Selected Header' first.")
            return

        # Commit any active inline cell edit before reading values.
        self.grid.SaveEditControlValue()

        offset_nm = self._read_mm(self.offset_input, "Offset")
        height_nm = self._read_mm(self.height_input, "Text height")
        thick_nm = self._read_mm(self.thick_input, "Thickness")
        if offset_nm is None or height_nm is None or thick_nm is None:
            return

        label_map: dict[str, str] = {}
        for row_idx in range(self.grid.GetNumberRows()):
            pin = self.grid.GetCellValue(row_idx, 0)
            text = self.grid.GetCellValue(row_idx, 2)
            label_map[pin] = text

        layer_mode = [
            LabelLayerMode.AUTO,
            LabelLayerMode.FRONT,
            LabelLayerMode.BACK,
            LabelLayerMode.BOTH,
        ][self.layer_choice.GetSelection()]
        side_override = [
            LabelSide.AUTO,
            LabelSide.RIGHT,
            LabelSide.LEFT,
            LabelSide.TOP,
            LabelSide.BOTTOM,
        ][self.side_choice.GetSelection()]
        orient_mode = [
            LabelOrientationMode.AUTO,
            LabelOrientationMode.DEG_0,
            LabelOrientationMode.DEG_90,
            LabelOrientationMode.DEG_NEG_90,
            LabelOrientationMode.DEG_180,
        ][self.orient_choice.GetSelection()]

        specs = compute_header_labels(
            self._current_header,
            label_map,
            layer_mode=layer_mode,
            side_override=side_override,
            orientation_mode=orient_mode,
            offset_nm=offset_nm,
            height_nm=height_nm,
            thickness_nm=thick_nm,
        )
        if not specs:
            self._set_status("No non-empty labels to generate.")
            return

        group_name = (
            label_group_name(self._current_header.reference)
            if self.replace_cb.GetValue()
            else None
        )
        desc = f"KiCad Toolkit: Label pins for {self._current_header.reference}"
        try:
            self._set_status(f"Creating {len(specs)} label(s)...")
            wx.SafeYield()
            count = self._get_adapter().create_board_texts(
                specs,
                description=desc,
                replace_group_name=group_name,
            )
            self._set_status(
                f"Created {count} label(s) for {self._current_header.reference}."
            )
        except Exception as exc:
            self._set_status(f"Error: {exc}")
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
