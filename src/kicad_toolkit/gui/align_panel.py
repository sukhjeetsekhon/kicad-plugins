"""UI panel for Tool 1: Align & Distribute."""

from __future__ import annotations

from collections.abc import Callable

import wx

from ..core.adapters import EditorAdapter
from ..core.models import Anchor, ItemSnapshot
from ..core.units import Unit, to_nm
from ..tools.align_distribute import (
    Axis,
    PairAnchor,
    PairMode,
    PairSide,
    ReferenceMode,
    compute_align,
    compute_align_and_distribute,
    compute_distribute,
    compute_pair_align,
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
        self._group_a: list[ItemSnapshot] = []
        self._group_b: list[ItemSnapshot] = []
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

        # Pair Align section (reuses Gap / Pitch, Unit, and Measure by above)
        pair_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Pair Align (Group A <-> Group B)")
        capture_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_set_a = wx.Button(self, label="Set Group A")
        btn_set_b = wx.Button(self, label="Set Group B")
        btn_clear_ab = wx.Button(self, label="Clear", size=(52, -1))
        capture_row.Add(btn_set_a, 1, wx.RIGHT, 4)
        capture_row.Add(btn_set_b, 1, wx.RIGHT, 4)
        capture_row.Add(btn_clear_ab, 0)
        pair_box.Add(capture_row, 0, wx.EXPAND | wx.ALL, 4)

        self.group_status = wx.StaticText(self, label="Group A: 0 | Group B: 0")
        pair_box.Add(self.group_status, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        pair_grid = wx.FlexGridSizer(rows=3, cols=2, vgap=4, hgap=8)
        pair_grid.AddGrowableCol(1, 1)
        pair_grid.Add(wx.StaticText(self, label="Pair by:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.pair_mode_choice = wx.Choice(
            self,
            choices=["Spatial order", "Reference number (D1<->R1)"],
        )
        self.pair_mode_choice.SetSelection(0)
        pair_grid.Add(self.pair_mode_choice, 1, wx.EXPAND)

        pair_grid.Add(wx.StaticText(self, label="Keep fixed:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.pair_anchor_choice = wx.Choice(
            self,
            choices=[
                "Group A fixed (B moves)",
                "Group B fixed (A moves)",
                "Meet at midpoint",
            ],
        )
        self.pair_anchor_choice.SetSelection(0)
        pair_grid.Add(self.pair_anchor_choice, 1, wx.EXPAND)

        pair_grid.Add(wx.StaticText(self, label="Gap side:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.pair_side_choice = wx.Choice(
            self,
            choices=[
                "Auto (keep current side)",
                "Before (Left / Above A)",
                "After (Right / Below A)",
            ],
        )
        self.pair_side_choice.SetSelection(0)
        pair_grid.Add(self.pair_side_choice, 1, wx.EXPAND)
        pair_box.Add(pair_grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        self.apply_gap_cb = wx.CheckBox(self, label="Apply Gap / Pitch above")
        self.apply_gap_cb.SetValue(True)
        pair_box.Add(self.apply_gap_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        pair_btn_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_pair_h = wx.Button(self, label="Pair Align Horiz")
        btn_pair_v = wx.Button(self, label="Pair Align Vert")
        pair_btn_row.Add(btn_pair_h, 1, wx.RIGHT, 6)
        pair_btn_row.Add(btn_pair_v, 1)
        pair_box.Add(pair_btn_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        root.Add(pair_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_align_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_align(Axis.HORIZONTAL))
        btn_align_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_align(Axis.VERTICAL))
        btn_space_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_distribute(Axis.HORIZONTAL))
        btn_space_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_distribute(Axis.VERTICAL))
        btn_both_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_both(Axis.HORIZONTAL))
        btn_both_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_both(Axis.VERTICAL))
        btn_set_a.Bind(wx.EVT_BUTTON, lambda _e: self._capture_group("A"))
        btn_set_b.Bind(wx.EVT_BUTTON, lambda _e: self._capture_group("B"))
        btn_clear_ab.Bind(wx.EVT_BUTTON, self._clear_groups)
        btn_pair_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_align(Axis.HORIZONTAL))
        btn_pair_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_align(Axis.VERTICAL))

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
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _update_group_label(self) -> None:
        self.group_status.SetLabel(
            f"Group A: {len(self._group_a)} | Group B: {len(self._group_b)}"
        )

    def _capture_group(self, which: str) -> None:
        try:
            items = self._get_adapter().get_selected_items()
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return
        if not items:
            self._set_status(f"Select at least 1 footprint before setting Group {which}.")
            return
        if which == "A":
            self._group_a = list(items)
        else:
            self._group_b = list(items)
        self._update_group_label()
        self._set_status(f"Captured {len(items)} footprint(s) into Group {which}.")

    def _clear_groups(self, _event: wx.Event) -> None:
        self._group_a = []
        self._group_b = []
        self._update_group_label()
        self._set_status("Cleared Group A and Group B.")

    def _run_pair_align(self, axis: Axis) -> None:
        if not self._group_a or not self._group_b:
            self._set_status("Capture both Group A and Group B first.")
            return

        gap_nm: int | None = None
        if self.apply_gap_cb.GetValue():
            gap_nm = self._selected_spacing_nm()
            if gap_nm is None:
                return

        pair_mode = (
            PairMode.REFERENCE_NUMBER
            if self.pair_mode_choice.GetSelection() == 1
            else PairMode.SPATIAL
        )
        pair_anchor = [
            PairAnchor.GROUP_A,
            PairAnchor.GROUP_B,
            PairAnchor.MIDPOINT,
        ][self.pair_anchor_choice.GetSelection()]
        pair_side = [
            PairSide.AUTO,
            PairSide.BEFORE,
            PairSide.AFTER,
        ][self.pair_side_choice.GetSelection()]
        ref_mode = self._selected_ref_mode()

        transforms = compute_pair_align(
            self._group_a,
            self._group_b,
            axis=axis,
            pair_mode=pair_mode,
            pair_anchor=pair_anchor,
            pair_side=pair_side,
            ref_mode=ref_mode,
            gap_nm=gap_nm,
        )
        pair_count = min(len(self._group_a), len(self._group_b))
        label = "horizontally" if axis is Axis.HORIZONTAL else "vertically"
        desc = f"KiCad Toolkit: Pair align {pair_count} pair(s) {label}"
        try:
            count = self._get_adapter().apply_transforms(transforms, desc)
            note = ""
            if len(self._group_a) != len(self._group_b):
                note = f" (paired {pair_count} of {len(self._group_a)}/{len(self._group_b)})"
            self._set_status(f"Pair aligned {pair_count} pair(s) ({count} moved){note}.")
        except Exception as exc:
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
