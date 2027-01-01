"""UI panel for Tool 12: Sequential Footprint Silkscreen Labels."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.units import Unit, to_nm
from ..tools.header_labels import LabelLayerMode
from ..tools.seq_labels import (
    SeqOrder,
    SeqSide,
    compute_seq_labels,
    generate_sequence_texts,
    parse_custom_list,
    seq_label_group_name,
)


class SeqLabelsPanel(scrolledpanel.ScrolledPanel):
    """Create sequential silkscreen labels (1 2 3 4 5, A B C, etc.) next to footprints."""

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

        mode_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Sequence Mode")
        self.mode_choice = wx.Choice(
            self,
            choices=["Numeric sequence (1, 2, 3...)", "Custom list (A B C or 1,2,3)"],
        )
        self.mode_choice.SetSelection(0)
        mode_box.Add(self.mode_choice, 0, wx.EXPAND | wx.ALL, 6)

        num_grid = wx.FlexGridSizer(rows=3, cols=2, vgap=5, hgap=8)
        num_grid.AddGrowableCol(1, 1)

        num_grid.Add(wx.StaticText(self, label="Start / Step / Pad:"), 0, wx.ALIGN_CENTER_VERTICAL)
        ssp_row = wx.BoxSizer(wx.HORIZONTAL)
        self.start_input = wx.TextCtrl(self, value="1", size=(48, -1))
        self.step_input = wx.TextCtrl(self, value="1", size=(48, -1))
        self.pad_input = wx.TextCtrl(self, value="0", size=(48, -1))
        ssp_row.Add(self.start_input, 1, wx.RIGHT, 4)
        ssp_row.Add(self.step_input, 1, wx.RIGHT, 4)
        ssp_row.Add(self.pad_input, 1)
        num_grid.Add(ssp_row, 1, wx.EXPAND)

        num_grid.Add(wx.StaticText(self, label="Prefix / Suffix:"), 0, wx.ALIGN_CENTER_VERTICAL)
        ps_row = wx.BoxSizer(wx.HORIZONTAL)
        self.prefix_input = wx.TextCtrl(self, value="", size=(60, -1))
        self.suffix_input = wx.TextCtrl(self, value="", size=(60, -1))
        self.prefix_input.SetHint("e.g. LED")
        self.suffix_input.SetHint("optional")
        ps_row.Add(self.prefix_input, 1, wx.RIGHT, 4)
        ps_row.Add(self.suffix_input, 1)
        num_grid.Add(ps_row, 1, wx.EXPAND)

        num_grid.Add(wx.StaticText(self, label="Custom list:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.custom_input = wx.TextCtrl(self, value="1 2 3 4 5")
        num_grid.Add(self.custom_input, 1, wx.EXPAND)

        mode_box.Add(num_grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        self.preview_label = wx.StaticText(self, label="Preview: 1, 2, 3, 4, 5")
        mode_box.Add(self.preview_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        root.Add(mode_box, 0, wx.EXPAND | wx.ALL, 8)

        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Placement & Style")
        opt_grid = wx.FlexGridSizer(rows=5, cols=2, vgap=5, hgap=8)
        opt_grid.AddGrowableCol(1, 1)

        opt_grid.Add(wx.StaticText(self, label="Order:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.order_choice = wx.Choice(
            self,
            choices=[
                "Left -> Right",
                "Right -> Left",
                "Top -> Bottom",
                "Bottom -> Top",
                "Reference number",
            ],
        )
        self.order_choice.SetSelection(0)
        opt_grid.Add(self.order_choice, 1, wx.EXPAND)

        opt_grid.Add(wx.StaticText(self, label="Side:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.side_choice = wx.Choice(
            self,
            choices=["Above", "Below", "Left", "Right", "Center"],
        )
        self.side_choice.SetSelection(0)
        opt_grid.Add(self.side_choice, 1, wx.EXPAND)

        opt_grid.Add(wx.StaticText(self, label="Layer:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.layer_choice = wx.Choice(
            self,
            choices=[
                "Auto (match side)",
                "Front (F.Silkscreen)",
                "Back (B.Silkscreen)",
                "Both sides",
            ],
        )
        self.layer_choice.SetSelection(0)
        opt_grid.Add(self.layer_choice, 1, wx.EXPAND)

        opt_grid.Add(wx.StaticText(self, label="Orientation:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.orient_choice = wx.Choice(self, choices=["0°", "90°", "-90°", "180°"])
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

        self.replace_cb = wx.CheckBox(self, label="Replace existing labels for this selection")
        self.replace_cb.SetValue(True)
        root.Add(self.replace_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        btn_gen = wx.Button(self, label="Generate Sequential Labels")
        root.Add(btn_gen, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        for ctrl in (
            self.start_input,
            self.step_input,
            self.pad_input,
            self.prefix_input,
            self.suffix_input,
            self.custom_input,
        ):
            ctrl.Bind(wx.EVT_TEXT, lambda _e: self._update_preview())
        self.mode_choice.Bind(wx.EVT_CHOICE, lambda _e: self._update_preview())
        btn_gen.Bind(wx.EVT_BUTTON, self._on_generate)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)
        self._update_preview()

    def _build_labels(self, count: int) -> list[str] | None:
        if self.mode_choice.GetSelection() == 1:
            return parse_custom_list(self.custom_input.GetValue())
        try:
            start = int(self.start_input.GetValue().strip())
            step = int(self.step_input.GetValue().strip())
            pad = max(0, int(self.pad_input.GetValue().strip()))
        except ValueError:
            return None
        return generate_sequence_texts(
            count,
            start=start,
            step=step,
            prefix=self.prefix_input.GetValue(),
            suffix=self.suffix_input.GetValue(),
            zero_pad=pad,
        )

    def _update_preview(self) -> None:
        labels = self._build_labels(5)
        if not labels:
            self.preview_label.SetLabel("Preview: (invalid sequence)")
            return
        shown = ", ".join(labels[:6])
        if len(labels) > 6:
            shown += ", ..."
        self.preview_label.SetLabel(f"Preview: {shown}")

    def _read_mm(self, ctrl: wx.TextCtrl, name: str) -> int | None:
        try:
            return to_nm(float(ctrl.GetValue().strip()), Unit.MM)
        except ValueError:
            wx.MessageBox(f"Invalid {name} value.", "KiCad Toolkit", parent=self)
            return None

    def _on_generate(self, _event: wx.Event) -> None:
        offset_nm = self._read_mm(self.offset_input, "Offset")
        height_nm = self._read_mm(self.height_input, "Text height")
        thick_nm = self._read_mm(self.thick_input, "Thickness")
        if offset_nm is None or height_nm is None or thick_nm is None:
            return

        order = [
            SeqOrder.LEFT_TO_RIGHT,
            SeqOrder.RIGHT_TO_LEFT,
            SeqOrder.TOP_TO_BOTTOM,
            SeqOrder.BOTTOM_TO_TOP,
            SeqOrder.REFERENCE_NUMBER,
        ][self.order_choice.GetSelection()]
        side = [
            SeqSide.ABOVE,
            SeqSide.BELOW,
            SeqSide.LEFT,
            SeqSide.RIGHT,
            SeqSide.CENTER,
        ][self.side_choice.GetSelection()]
        layer_mode = [
            LabelLayerMode.AUTO,
            LabelLayerMode.FRONT,
            LabelLayerMode.BACK,
            LabelLayerMode.BOTH,
        ][self.layer_choice.GetSelection()]
        angle = [0.0, 90.0, -90.0, 180.0][self.orient_choice.GetSelection()]

        try:
            adapter = self._get_adapter()
            items = adapter.get_selected_items()
            if not items:
                self._set_status("Select footprints in KiCad first.")
                return
            labels = self._build_labels(len(items))
            if not labels:
                self._set_status("Enter a valid numeric sequence or custom list.")
                return

            bottom_map: dict[str, bool] = {}
            try:
                snap = adapter.get_board_stats_snapshot()
                bottom_map = {fp.item_id: (fp.side == "B") for fp in snap.footprints}
            except Exception:
                bottom_map = {}

            specs = compute_seq_labels(
                items,
                labels,
                order=order,
                side=side,
                offset_nm=offset_nm,
                layer_mode=layer_mode,
                orientation_deg=angle,
                height_nm=height_nm,
                thickness_nm=thick_nm,
                is_bottom_map=bottom_map,
            )
            if not specs:
                self._set_status("No non-empty labels to generate.")
                return

            group_name = (
                seq_label_group_name([i.item_id for i in items])
                if self.replace_cb.GetValue()
                else None
            )
            count = adapter.create_board_texts(
                specs,
                description="KiCad Toolkit: Sequential silkscreen labels",
                replace_group_name=group_name,
            )
            self._set_status(f"Created {count} sequential label(s).")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
