"""UI panel for Tool 9: Component / Net Quick Finder."""

from __future__ import annotations

from collections.abc import Callable

import wx

from ..core.adapters import EditorAdapter
from ..core.models import BoardFootprintInfo
from ..tools.quick_finder import FindField, filter_footprints


class FinderPanel(wx.Panel):
    """Live search footprints by RefDes, Value, LCSC code, or Net."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._all_fps: list[BoardFootprintInfo] = []
        self._matches: list[BoardFootprintInfo] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        top_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_load = wx.Button(self, label="Load Board")
        self.field_choice = wx.Choice(
            self,
            choices=["All fields", "RefDes", "Value", "LCSC", "Net"],
        )
        self.field_choice.SetSelection(0)
        top_row.Add(btn_load, 0, wx.RIGHT, 6)
        top_row.Add(self.field_choice, 1)
        root.Add(top_row, 0, wx.EXPAND | wx.ALL, 8)

        self.search_input = wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER)
        self.search_input.SetHint("Search RefDes, Value, LCSC, or Net...")
        root.Add(self.search_input, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.results_list = wx.ListCtrl(
            self,
            style=wx.LC_REPORT | wx.LC_HRULES | wx.BORDER_SUNKEN,
        )
        self.results_list.InsertColumn(0, "Ref", width=62)
        self.results_list.InsertColumn(1, "Value", width=88)
        self.results_list.InsertColumn(2, "LCSC", width=72)
        self.results_list.InsertColumn(3, "Side", width=40)
        self.results_list.InsertColumn(4, "Nets", width=160)
        root.Add(self.results_list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_sel = wx.Button(self, label="Select Highlighted")
        btn_sel_all = wx.Button(self, label="Select All Matches")
        btn_row.Add(btn_sel, 1, wx.RIGHT, 6)
        btn_row.Add(btn_sel_all, 1)
        root.Add(btn_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_load.Bind(wx.EVT_BUTTON, self._on_load)
        self.field_choice.Bind(wx.EVT_CHOICE, lambda _e: self._apply_filter())
        self.search_input.Bind(wx.EVT_TEXT, lambda _e: self._apply_filter())
        self.search_input.Bind(wx.EVT_TEXT_ENTER, self._on_select_all)
        btn_sel.Bind(wx.EVT_BUTTON, self._on_select_highlighted)
        btn_sel_all.Bind(wx.EVT_BUTTON, self._on_select_all)
        self.results_list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self._on_select_highlighted)

        self.SetSizer(root)

    def _selected_field(self) -> FindField:
        return [
            FindField.ALL,
            FindField.REFERENCE,
            FindField.VALUE,
            FindField.LCSC,
            FindField.NET,
        ][self.field_choice.GetSelection()]

    def _on_load(self, _event: wx.Event) -> None:
        try:
            snap = self._get_adapter().get_board_stats_snapshot()
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return
        self._all_fps = list(snap.footprints)
        self._apply_filter()
        self._set_status(f"Loaded {len(self._all_fps)} footprint(s) for quick search.")

    def _apply_filter(self) -> None:
        self._matches = filter_footprints(
            self._all_fps,
            self.search_input.GetValue(),
            self._selected_field(),
        )
        self.results_list.DeleteAllItems()
        for idx, fp in enumerate(self._matches):
            row = self.results_list.InsertItem(idx, fp.reference)
            self.results_list.SetItem(row, 1, fp.value)
            self.results_list.SetItem(row, 2, fp.lcsc)
            self.results_list.SetItem(row, 3, fp.side)
            self.results_list.SetItem(row, 4, ", ".join(fp.nets[:4]))

    def _select_ids(self, ids: list[str]) -> None:
        if not ids:
            self._set_status("No matching footprints to select.")
            return
        try:
            count = self._get_adapter().select_items_by_ids(ids)
            self._set_status(f"Selected {count} footprint(s) on PCB.")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _on_select_highlighted(self, _event: wx.Event) -> None:
        ids: list[str] = []
        idx = self.results_list.GetFirstSelected()
        while idx != -1:
            if 0 <= idx < len(self._matches):
                ids.append(self._matches[idx].item_id)
            idx = self.results_list.GetNextSelected(idx)
        self._select_ids(ids)

    def _on_select_all(self, _event: wx.Event) -> None:
        self._select_ids([fp.item_id for fp in self._matches])
