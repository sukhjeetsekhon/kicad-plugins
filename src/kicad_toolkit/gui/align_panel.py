"""UI panel for Tool 1: Align & Distribute."""

from __future__ import annotations

from collections.abc import Callable

import wx

from ..core.adapters import AdapterError, EditorAdapter
from ..core.models import Anchor
from ..core.units import Unit, to_nm
from ..tools.align_distribute import (
    Axis,
    ReferenceMode,
    compute_align,
    compute_align_and_distribute,
    compute_distribute,
)


class AlignDistributePanel(wx.Panel):
    """Compact panel for aligning and spacing selected footprints."""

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

        # Reference mode & Anchor
        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Options")
        grid = wx.FlexGridSizer(rows=3, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Anchor:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.anchor_choice = wx.Choice(
            self,
            choices=[
                "Center of selection",
                "Start (Leftmost / Topmost)",
                "End (Rightmost / Bottommost)",
            ],
        )
        self.anchor_choice.SetSelection(0)
        grid.Add(self.anchor_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Measure by:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.ref_choice = wx.Choice(
            self,
            choices=[
                "Bounding box (edge-to-edge)",
                "Footprint origin (center-to-center)",
            ],
        )
        self.ref_choice.SetSelection(0)
        grid.Add(self.ref_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Gap / Pitch:"), 0, wx.ALIGN_CENTER_VERTICAL)
        spacing_row = wx.BoxSizer(wx.HORIZONTAL)
        self.spacing_input = wx.TextCtrl(self, value="2.0")
        self.unit_choice = wx.Choice(self, choices=["mm", "mil", "in"])
        self.unit_choice.SetSelection(0)
        spacing_row.Add(self.spacing_input, 1, wx.EXPAND | wx.RIGHT, 6)
        spacing_row.Add(self.unit_choice, 0)
        grid.Add(spacing_row, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.ALL, 8)

        # Action buttons
        align_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Align Only")
        btn_align_h = wx.Button(self, label="Align Row (Horiz)")
        btn_align_v = wx.Button(self, label="Align Col (Vert)")
        align_box.Add(btn_align_h, 1, wx.RIGHT, 6)
        align_box.Add(btn_align_v, 1)
        root.Add(align_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        space_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Space Only")
        btn_space_h = wx.Button(self, label="Space Horiz")
        btn_space_v = wx.Button(self, label="Space Vert")
        space_box.Add(btn_space_h, 1, wx.RIGHT, 6)
        space_box.Add(btn_space_v, 1)
        root.Add(space_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        both_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Align + Space")
        btn_both_h = wx.Button(self, label="Align & Space Horiz")
        btn_both_v = wx.Button(self, label="Align & Space Vert")
        both_box.Add(btn_both_h, 1, wx.RIGHT, 6)
        both_box.Add(btn_both_v, 1)
        root.Add(both_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_align_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_align(Axis.HORIZONTAL))
        btn_align_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_align(Axis.VERTICAL))
        btn_space_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_distribute(Axis.HORIZONTAL))
        btn_space_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_distribute(Axis.VERTICAL))
        btn_both_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_both(Axis.HORIZONTAL))
        btn_both_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_both(Axis.VERTICAL))

        self.SetSizer(root)

    def _selected_anchor(self) -> Anchor:
        idx = self.anchor_choice.GetSelection()
        if idx == 1:
            return Anchor.START
        if idx == 2:
            return Anchor.END
        return Anchor.CENTER

    def _selected_ref_mode(self) -> ReferenceMode:
        return ReferenceMode.ORIGIN if self.ref_choice.GetSelection() == 1 else ReferenceMode.BBOX

    def _selected_spacing_nm(self) -> int | None:
        raw = self.spacing_input.GetValue().strip()
        try:
            value = float(raw)
        except ValueError:
            wx.MessageBox(f"Invalid gap/pitch value: '{raw}'", "KiCad Toolkit", parent=self)
            return None
        unit = [Unit.MM, Unit.MIL, Unit.IN][self.unit_choice.GetSelection()]
        return to_nm(value, unit)

    def _execute(self, fn: Callable, description: str) -> None:
        try:
            adapter = self._get_adapter()
            items = adapter.get_selected_items()
            if len(items) < 2:
                self._set_status("Select at least 2 footprints first.")
                return
            transforms = fn(items)
            count = adapter.apply_transforms(transforms, description)
            self._set_status(f"{description}: updated {count} footprint(s).")
        except AdapterError as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _run_align(self, axis: Axis) -> None:
        anchor = self._selected_anchor()
        ref_mode = self._selected_ref_mode()
        label = "Align horizontally" if axis is Axis.HORIZONTAL else "Align vertically"
        self._execute(
            lambda items: compute_align(items, axis=axis, anchor=anchor, ref_mode=ref_mode),
            f"KiCad Toolkit: {label}",
        )

    def _run_distribute(self, axis: Axis) -> None:
        spacing_nm = self._selected_spacing_nm()
        if spacing_nm is None:
            return
        anchor = self._selected_anchor()
        ref_mode = self._selected_ref_mode()
        label = "Space horizontally" if axis is Axis.HORIZONTAL else "Space vertically"
        self._execute(
            lambda items: compute_distribute(
                items,
                axis=axis,
                spacing_nm=spacing_nm,
                anchor=anchor,
                ref_mode=ref_mode,
            ),
            f"KiCad Toolkit: {label}",
        )

    def _run_both(self, axis: Axis) -> None:
        spacing_nm = self._selected_spacing_nm()
        if spacing_nm is None:
            return
        anchor = self._selected_anchor()
        ref_mode = self._selected_ref_mode()
        label = (
            "Align & space horizontally"
            if axis is Axis.HORIZONTAL
            else "Align & space vertically"
        )
        self._execute(
            lambda items: compute_align_and_distribute(
                items,
                axis=axis,
                spacing_nm=spacing_nm,
                anchor=anchor,
                ref_mode=ref_mode,
            ),
            f"KiCad Toolkit: {label}",
        )
