"""UI panel for Tool 1: Align & Distribute."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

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
    compute_mirror_formation,
    compute_pair_align,
    compute_pair_auto_layout,
    compute_pair_distribute,
    compute_reverse_order,
    compute_swap_positions,
)
from .icons import attach_icon


class AlignDistributePanel(scrolledpanel.ScrolledPanel):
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
        self._group_a_ids: list[str] = []
        self._group_a_refs: list[str] = []
        self._group_b_ids: list[str] = []
        self._group_b_refs: list[str] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        # Reference mode & Anchor
        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Options")
        grid = wx.FlexGridSizer(rows=5, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Target:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.target_choice = wx.Choice(
            self,
            choices=[
                "Live selection",
                "Group A",
                "Group B",
            ],
        )
        self.target_choice.SetSelection(0)
        grid.Add(self.target_choice, 1, wx.EXPAND)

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

        self.snap_grid_cb = wx.CheckBox(self, label="Snap to grid:")
        self.snap_grid_cb.SetValue(False)
        self.snap_grid_cb.SetToolTip(
            "Snap origins to grid and round spacing UP to prevent overlaps"
        )
        grid.Add(self.snap_grid_cb, 0, wx.ALIGN_CENTER_VERTICAL)
        self.snap_grid_input = wx.TextCtrl(self, value="1.0")
        grid.Add(self.snap_grid_input, 1, wx.EXPAND)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.ALL, 8)

        # Action buttons
        align_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Align Only")
        btn_align_h = wx.Button(self, label="Align Row")
        btn_align_v = wx.Button(self, label="Align Col")
        attach_icon(btn_align_h, "align_h")
        attach_icon(btn_align_v, "align_v")
        align_box.Add(btn_align_h, 1, wx.RIGHT, 6)
        align_box.Add(btn_align_v, 1)
        root.Add(align_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        space_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Space Only")
        btn_space_h = wx.Button(self, label="Space Horiz")
        btn_space_v = wx.Button(self, label="Space Vert")
        attach_icon(btn_space_h, "space_h")
        attach_icon(btn_space_v, "space_v")
        space_box.Add(btn_space_h, 1, wx.RIGHT, 6)
        space_box.Add(btn_space_v, 1)
        root.Add(space_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        both_box = wx.StaticBoxSizer(wx.HORIZONTAL, self, label="Align + Space")
        btn_both_h = wx.Button(self, label="Align & Space H")
        btn_both_v = wx.Button(self, label="Align & Space V")
        attach_icon(btn_both_h, "both_h")
        attach_icon(btn_both_v, "both_v")
        both_box.Add(btn_both_h, 1, wx.RIGHT, 6)
        both_box.Add(btn_both_v, 1)
        root.Add(both_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        order_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Swap, Reverse & Mirror")
        order_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_swap = wx.Button(self, label="Swap 2")
        btn_rev_h = wx.Button(self, label="Reverse H")
        btn_rev_v = wx.Button(self, label="Reverse V")
        attach_icon(btn_swap, "swap")
        attach_icon(btn_rev_h, "rev_h")
        attach_icon(btn_rev_v, "rev_v")
        order_row.Add(btn_swap, 1, wx.RIGHT, 4)
        order_row.Add(btn_rev_h, 1, wx.RIGHT, 4)
        order_row.Add(btn_rev_v, 1)
        order_box.Add(order_row, 0, wx.EXPAND | wx.ALL, 4)

        mirror_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_mir_x = wx.Button(self, label="Mirror X")
        btn_mir_y = wx.Button(self, label="Mirror Y")
        attach_icon(btn_mir_x, "mirror_h")
        attach_icon(btn_mir_y, "mirror_v")
        mirror_row.Add(btn_mir_x, 1, wx.RIGHT, 6)
        mirror_row.Add(btn_mir_y, 1)
        order_box.Add(mirror_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        root.Add(order_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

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

        group_align_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_a_h = wx.Button(self, label="A Row")
        btn_a_v = wx.Button(self, label="A Col")
        btn_b_h = wx.Button(self, label="B Row")
        btn_b_v = wx.Button(self, label="B Col")
        attach_icon(btn_a_h, "align_h")
        attach_icon(btn_a_v, "align_v")
        attach_icon(btn_b_h, "align_h")
        attach_icon(btn_b_v, "align_v")
        group_align_row.Add(btn_a_h, 1, wx.RIGHT, 4)
        group_align_row.Add(btn_a_v, 1, wx.RIGHT, 6)
        group_align_row.Add(btn_b_h, 1, wx.RIGHT, 4)
        group_align_row.Add(btn_b_v, 1)
        pair_box.Add(group_align_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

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
        btn_pair_h = wx.Button(self, label="Pair Align H")
        btn_pair_v = wx.Button(self, label="Pair Align V")
        attach_icon(btn_pair_h, "pair_align_h")
        attach_icon(btn_pair_v, "pair_align_v")
        pair_btn_row.Add(btn_pair_h, 1, wx.RIGHT, 6)
        pair_btn_row.Add(btn_pair_v, 1)
        pair_box.Add(pair_btn_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        pair_space_grid = wx.FlexGridSizer(rows=1, cols=2, vgap=4, hgap=8)
        pair_space_grid.AddGrowableCol(1, 1)
        pair_space_grid.Add(
            wx.StaticText(self, label="Row / Col gap:"),
            0,
            wx.ALIGN_CENTER_VERTICAL,
        )
        self.pair_spacing_input = wx.TextCtrl(self, value="2.0")
        pair_space_grid.Add(self.pair_spacing_input, 1, wx.EXPAND)
        pair_box.Add(pair_space_grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        pair_space_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_pair_space_h = wx.Button(self, label="Space Pairs H")
        btn_pair_space_v = wx.Button(self, label="Space Pairs V")
        attach_icon(btn_pair_space_h, "pair_space_h")
        attach_icon(btn_pair_space_v, "pair_space_v")
        pair_space_row.Add(btn_pair_space_h, 1, wx.RIGHT, 6)
        pair_space_row.Add(btn_pair_space_v, 1)
        pair_box.Add(pair_space_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        auto_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_auto_cols = wx.Button(self, label="Auto Columns")
        btn_auto_rows = wx.Button(self, label="Auto Rows")
        attach_icon(btn_auto_cols, "auto_cols")
        attach_icon(btn_auto_rows, "auto_rows")
        btn_auto_cols.SetToolTip(
            "Align A & B columns, pair-align horizontally, and space pairs vertically"
        )
        btn_auto_rows.SetToolTip(
            "Align A & B rows, pair-align vertically, and space pairs horizontally"
        )
        auto_row.Add(btn_auto_cols, 1, wx.RIGHT, 6)
        auto_row.Add(btn_auto_rows, 1)
        pair_box.Add(auto_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        root.Add(pair_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_align_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_align(Axis.HORIZONTAL))
        btn_align_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_align(Axis.VERTICAL))
        btn_space_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_distribute(Axis.HORIZONTAL))
        btn_space_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_distribute(Axis.VERTICAL))
        btn_both_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_both(Axis.HORIZONTAL))
        btn_both_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_both(Axis.VERTICAL))
        btn_swap.Bind(wx.EVT_BUTTON, self._run_swap)
        btn_rev_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_reverse(Axis.HORIZONTAL))
        btn_rev_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_reverse(Axis.VERTICAL))
        btn_mir_x.Bind(wx.EVT_BUTTON, lambda _e: self._run_mirror(Axis.HORIZONTAL))
        btn_mir_y.Bind(wx.EVT_BUTTON, lambda _e: self._run_mirror(Axis.VERTICAL))
        btn_set_a.Bind(wx.EVT_BUTTON, lambda _e: self._capture_group("A"))
        btn_set_b.Bind(wx.EVT_BUTTON, lambda _e: self._capture_group("B"))
        btn_clear_ab.Bind(wx.EVT_BUTTON, self._clear_groups)
        btn_a_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_align_group("A", Axis.HORIZONTAL))
        btn_a_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_align_group("A", Axis.VERTICAL))
        btn_b_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_align_group("B", Axis.HORIZONTAL))
        btn_b_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_align_group("B", Axis.VERTICAL))
        btn_pair_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_align(Axis.HORIZONTAL))
        btn_pair_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_align(Axis.VERTICAL))
        btn_pair_space_h.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_distribute(Axis.HORIZONTAL))
        btn_pair_space_v.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_distribute(Axis.VERTICAL))
        btn_auto_cols.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_auto_layout(Axis.VERTICAL))
        btn_auto_rows.Bind(wx.EVT_BUTTON, lambda _e: self._run_pair_auto_layout(Axis.HORIZONTAL))

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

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
        return self._read_length_nm(self.spacing_input, "gap/pitch")

    def _selected_pair_spacing_nm(self) -> int | None:
        return self._read_length_nm(self.pair_spacing_input, "row/col gap")

    def _selected_grid_nm(self) -> int | None:
        if not self.snap_grid_cb.GetValue():
            return None
        val = self._read_length_nm(self.snap_grid_input, "grid size")
        if val is not None and val <= 0:
            wx.MessageBox("Grid size must be greater than 0.", "KiCad Toolkit", parent=self)
            return None
        return val

    def _read_length_nm(self, ctrl: wx.TextCtrl, label: str) -> int | None:
        raw = ctrl.GetValue().strip()
        try:
            value = float(raw)
        except ValueError:
            wx.MessageBox(f"Invalid {label} value: '{raw}'", "KiCad Toolkit", parent=self)
            return None
        unit = [Unit.MM, Unit.MIL, Unit.IN][self.unit_choice.GetSelection()]
        return to_nm(value, unit)

    def _get_target_items(self, adapter: EditorAdapter) -> tuple[list[ItemSnapshot], str]:
        idx = self.target_choice.GetSelection()
        if idx == 1:
            if not self._group_a_ids:
                return [], "Group A is empty. Set Group A first."
            return adapter.get_items_by_ids(self._group_a_ids), "Group A"
        if idx == 2:
            if not self._group_b_ids:
                return [], "Group B is empty. Set Group B first."
            return adapter.get_items_by_ids(self._group_b_ids), "Group B"
        return adapter.get_selected_items(), "selection"

    def _execute(self, fn: Callable, description: str) -> None:
        try:
            adapter = self._get_adapter()
            items, label = self._get_target_items(adapter)
            if len(items) < 2:
                if label.endswith("first."):
                    self._set_status(label)
                else:
                    self._set_status(f"Need at least 2 footprints in {label}.")
                return
            transforms = fn(items)
            count = adapter.apply_transforms(transforms, description)
            self._set_status(f"{description}: updated {count} footprint(s).")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    @staticmethod
    def _format_group(name: str, refs: list[str]) -> str:
        if not refs:
            return f"Group {name}: 0"
        shown = ", ".join(refs[:4])
        if len(refs) > 4:
            shown += ", ..."
        return f"Group {name}: {len(refs)} ({shown})"

    def _update_group_label(self) -> None:
        a = self._format_group("A", self._group_a_refs)
        b = self._format_group("B", self._group_b_refs)
        self.group_status.SetLabel(f"{a} | {b}")

    def _capture_group(self, which: str) -> None:
        try:
            items = self._get_adapter().get_selected_items()
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return
        if not items:
            self._set_status(
                f"Select at least 1 footprint (or PCB group) before setting Group {which}."
            )
            return
        ids = [i.item_id for i in items]
        refs = [i.reference for i in items]
        if which == "A":
            self._group_a_ids = ids
            self._group_a_refs = refs
        else:
            self._group_b_ids = ids
            self._group_b_refs = refs
        self._update_group_label()
        self._set_status(f"Captured {len(items)} footprint(s) into Group {which}.")

    def _clear_groups(self, _event: wx.Event) -> None:
        self._group_a_ids = []
        self._group_a_refs = []
        self._group_b_ids = []
        self._group_b_refs = []
        self._update_group_label()
        self._set_status("Cleared Group A and Group B.")

    def _run_align_group(self, which: str, axis: Axis) -> None:
        ids = self._group_a_ids if which == "A" else self._group_b_ids
        if not ids:
            self._set_status(f"Group {which} is empty. Set Group {which} first.")
            return
        anchor = self._selected_anchor()
        ref_mode = self._selected_ref_mode()
        grid_nm = self._selected_grid_nm()
        if self.snap_grid_cb.GetValue() and grid_nm is None:
            return
        label = "horizontally" if axis is Axis.HORIZONTAL else "vertically"
        desc = f"KiCad Toolkit: Align Group {which} {label}"
        try:
            adapter = self._get_adapter()
            items = adapter.get_items_by_ids(ids)
            if len(items) < 2:
                self._set_status(f"Need at least 2 footprints in Group {which}.")
                return
            transforms = compute_align(
                items, axis=axis, anchor=anchor, ref_mode=ref_mode, grid_nm=grid_nm
            )
            count = adapter.apply_transforms(transforms, desc)
            self._set_status(f"Aligned Group {which} {label} ({count} updated).")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _run_pair_align(self, axis: Axis) -> None:
        if not self._group_a_ids or not self._group_b_ids:
            self._set_status("Capture both Group A and Group B first.")
            return

        gap_nm: int | None = None
        if self.apply_gap_cb.GetValue():
            gap_nm = self._selected_spacing_nm()
            if gap_nm is None:
                return
        grid_nm = self._selected_grid_nm()
        if self.snap_grid_cb.GetValue() and grid_nm is None:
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

        try:
            adapter = self._get_adapter()
            group_a = adapter.get_items_by_ids(self._group_a_ids)
            group_b = adapter.get_items_by_ids(self._group_b_ids)
            if not group_a or not group_b:
                self._set_status("Could not find stored Group A or Group B footprints on board.")
                return

            transforms = compute_pair_align(
                group_a,
                group_b,
                axis=axis,
                pair_mode=pair_mode,
                pair_anchor=pair_anchor,
                pair_side=pair_side,
                ref_mode=ref_mode,
                gap_nm=gap_nm,
                grid_nm=grid_nm,
            )
            pair_count = min(len(group_a), len(group_b))
            label = "horizontally" if axis is Axis.HORIZONTAL else "vertically"
            desc = f"KiCad Toolkit: Pair align {pair_count} pair(s) {label}"
            count = adapter.apply_transforms(transforms, desc)
            note = ""
            if len(group_a) != len(group_b):
                note = f" (paired {pair_count} of {len(group_a)}/{len(group_b)})"
            self._set_status(f"Pair aligned {pair_count} pair(s) ({count} moved){note}.")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _run_pair_distribute(self, axis: Axis) -> None:
        if not self._group_a_ids or not self._group_b_ids:
            self._set_status("Capture both Group A and Group B first.")
            return

        spacing_nm = self._selected_pair_spacing_nm()
        if spacing_nm is None:
            return
        grid_nm = self._selected_grid_nm()
        if self.snap_grid_cb.GetValue() and grid_nm is None:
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
        anchor = self._selected_anchor()
        ref_mode = self._selected_ref_mode()

        try:
            adapter = self._get_adapter()
            group_a = adapter.get_items_by_ids(self._group_a_ids)
            group_b = adapter.get_items_by_ids(self._group_b_ids)
            pair_count = min(len(group_a), len(group_b))
            if pair_count < 2:
                self._set_status("Need at least 2 pairs in Group A and Group B to space pairs.")
                return

            transforms = compute_pair_distribute(
                group_a,
                group_b,
                axis=axis,
                spacing_nm=spacing_nm,
                pair_mode=pair_mode,
                pair_anchor=pair_anchor,
                anchor=anchor,
                ref_mode=ref_mode,
                grid_nm=grid_nm,
            )
            label = "horizontally" if axis is Axis.HORIZONTAL else "vertically"
            desc = f"KiCad Toolkit: Space {pair_count} pair(s) {label}"
            count = adapter.apply_transforms(transforms, desc)
            note = ""
            if len(group_a) != len(group_b):
                note = f" (paired {pair_count} of {len(group_a)}/{len(group_b)})"
            self._set_status(f"Spaced {pair_count} pair(s) {label} ({count} moved){note}.")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _run_pair_auto_layout(self, axis: Axis) -> None:
        if not self._group_a_ids or not self._group_b_ids:
            self._set_status("Capture both Group A and Group B first.")
            return

        pair_gap_nm: int | None = None
        if self.apply_gap_cb.GetValue():
            pair_gap_nm = self._selected_spacing_nm()
            if pair_gap_nm is None:
                return

        row_col_gap_nm = self._selected_pair_spacing_nm()
        if row_col_gap_nm is None:
            return
        grid_nm = self._selected_grid_nm()
        if self.snap_grid_cb.GetValue() and grid_nm is None:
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
        anchor = self._selected_anchor()
        ref_mode = self._selected_ref_mode()

        mode_label = "Auto Columns" if axis is Axis.VERTICAL else "Auto Rows"
        desc = f"KiCad Toolkit: {mode_label} (Group A & B)"
        try:
            adapter = self._get_adapter()
            group_a = adapter.get_items_by_ids(self._group_a_ids)
            group_b = adapter.get_items_by_ids(self._group_b_ids)
            if not group_a or not group_b:
                self._set_status("Could not find stored Group A or Group B footprints on board.")
                return

            transforms = compute_pair_auto_layout(
                group_a,
                group_b,
                axis=axis,
                pair_mode=pair_mode,
                pair_anchor=pair_anchor,
                pair_side=pair_side,
                anchor=anchor,
                ref_mode=ref_mode,
                pair_gap_nm=pair_gap_nm,
                row_col_gap_nm=row_col_gap_nm,
                grid_nm=grid_nm,
            )
            count = adapter.apply_transforms(transforms, desc)
            pair_count = min(len(group_a), len(group_b))
            self._set_status(
                f"{mode_label}: laid out {pair_count} pair(s) ({count} footprint(s) updated)."
            )
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _run_align(self, axis: Axis) -> None:
        anchor = self._selected_anchor()
        ref_mode = self._selected_ref_mode()
        grid_nm = self._selected_grid_nm()
        if self.snap_grid_cb.GetValue() and grid_nm is None:
            return
        label = "Align horizontally" if axis is Axis.HORIZONTAL else "Align vertically"
        self._execute(
            lambda items: compute_align(
                items, axis=axis, anchor=anchor, ref_mode=ref_mode, grid_nm=grid_nm
            ),
            f"KiCad Toolkit: {label}",
        )

    def _run_distribute(self, axis: Axis) -> None:
        spacing_nm = self._selected_spacing_nm()
        if spacing_nm is None:
            return
        grid_nm = self._selected_grid_nm()
        if self.snap_grid_cb.GetValue() and grid_nm is None:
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
                grid_nm=grid_nm,
            ),
            f"KiCad Toolkit: {label}",
        )

    def _run_both(self, axis: Axis) -> None:
        spacing_nm = self._selected_spacing_nm()
        if spacing_nm is None:
            return
        grid_nm = self._selected_grid_nm()
        if self.snap_grid_cb.GetValue() and grid_nm is None:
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
                grid_nm=grid_nm,
            ),
            f"KiCad Toolkit: {label}",
        )

    def _run_swap(self, _event: wx.Event) -> None:
        try:
            adapter = self._get_adapter()
            items, label = self._get_target_items(adapter)
            if len(items) != 2:
                self._set_status(f"Select exactly 2 footprints in {label} to swap.")
                return
            transforms = compute_swap_positions(items)
            count = adapter.apply_transforms(transforms, "KiCad Toolkit: Swap 2 footprints")
            self._set_status(f"Swapped positions of {count} footprint(s).")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _run_reverse(self, axis: Axis) -> None:
        ref_mode = self._selected_ref_mode()
        label = "horizontally" if axis is Axis.HORIZONTAL else "vertically"
        self._execute(
            lambda items: compute_reverse_order(items, axis=axis, ref_mode=ref_mode),
            f"KiCad Toolkit: Reverse order {label}",
        )

    def _run_mirror(self, axis: Axis) -> None:
        ref_mode = self._selected_ref_mode()
        label = "across X center" if axis is Axis.HORIZONTAL else "across Y center"
        self._execute(
            lambda items: compute_mirror_formation(items, axis=axis, ref_mode=ref_mode),
            f"KiCad Toolkit: Mirror formation {label}",
        )
