"""Modal popup dialog showing Basic & Preferred JLCPCB swap suggestions."""

from __future__ import annotations

import threading
import webbrowser

import wx
import wx.grid

from ..core.jlc_client import JlcClient, JlcPartInfo
from ..tools.jlc_cost import BomCostLine, SwapCandidate, rank_swap_candidates

_SAVINGS_BG = wx.Colour(220, 252, 231)  # soft green


class BasicSwapDialog(wx.Dialog):
    """Searches JLCPCB for Basic / Preferred replacements to cut Extended feeder fees."""

    def __init__(
        self,
        parent: wx.Window,
        client: JlcClient,
        current_line: BomCostLine,
        initial_query: str,
    ) -> None:
        super().__init__(
            parent,
            title=f"Find Basic Swap for {current_line.group.lcsc}",
            size=(640, 420),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self._client = client
        self._current_line = current_line
        self._candidates: list[SwapCandidate] = []
        self.selected_info: JlcPartInfo | None = None
        self._build_ui(initial_query)
        self.CentreOnParent()
        wx.CallAfter(self._run_search)

    def _build_ui(self, initial_query: str) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        info_text = (
            f"Current: {self._current_line.group.lcsc} ({self._current_line.part_type}) | "
            f"Qty: {self._current_line.total_qty} | "
            f"Parts: ${self._current_line.parts_cost:.2f} | "
            f"Feeder fee: ${self._current_line.feeder_fee:.2f}"
        )
        root.Add(wx.StaticText(self, label=info_text), 0, wx.ALL, 8)

        search_row = wx.BoxSizer(wx.HORIZONTAL)
        self.query_input = wx.TextCtrl(
            self,
            value=initial_query,
            style=wx.TE_PROCESS_ENTER,
        )
        self.btn_search = wx.Button(self, label="Search")
        search_row.Add(self.query_input, 1, wx.RIGHT, 6)
        search_row.Add(self.btn_search, 0)
        root.Add(search_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.status_label = wx.StaticText(self, label="Searching JLCPCB...")
        root.Add(self.status_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        self.grid = wx.grid.Grid(self)
        self.grid.CreateGrid(0, 7)
        headers = [
            ("LCSC", 72),
            ("Type", 68),
            ("Model", 145),
            ("Package", 80),
            ("Stock", 70),
            ("Unit ($)", 68),
            ("Save ($)", 72),
        ]
        for col, (title, width) in enumerate(headers):
            self.grid.SetColLabelValue(col, title)
            self.grid.SetColSize(col, width)
        self.grid.HideRowLabels()
        self.grid.EnableEditing(False)
        root.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_apply = wx.Button(self, label="Apply to Estimate")
        btn_copy = wx.Button(self, label="Copy LCSC")
        btn_open = wx.Button(self, label="Open on LCSC")
        btn_close = wx.Button(self, id=wx.ID_CANCEL, label="Close")
        btn_row.Add(btn_apply, 0, wx.RIGHT, 6)
        btn_row.Add(btn_copy, 0, wx.RIGHT, 6)
        btn_row.Add(btn_open, 0, wx.RIGHT, 6)
        btn_row.AddStretchSpacer()
        btn_row.Add(btn_close, 0)
        root.Add(btn_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.btn_search.Bind(wx.EVT_BUTTON, lambda _e: self._run_search())
        self.query_input.Bind(wx.EVT_TEXT_ENTER, lambda _e: self._run_search())
        btn_apply.Bind(wx.EVT_BUTTON, self._on_apply)
        btn_copy.Bind(wx.EVT_BUTTON, self._on_copy)
        btn_open.Bind(wx.EVT_BUTTON, self._on_open)

        self.SetSizer(root)

    def _run_search(self) -> None:
        query = self.query_input.GetValue().strip()
        if not query:
            self.status_label.SetLabel("Enter a search keyword (e.g. '10k 0603').")
            return
        self.btn_search.Enable(False)
        self.status_label.SetLabel(f"Searching JLCPCB for '{query}'...")

        def worker() -> None:
            raw_candidates = self._client.search_basic_alternatives(query)
            ranked = rank_swap_candidates(self._current_line, raw_candidates)
            wx.CallAfter(self._on_results, ranked)

        threading.Thread(target=worker, daemon=True).start()

    def _on_results(self, ranked: list[SwapCandidate]) -> None:
        if not self:
            return
        self.btn_search.Enable(True)
        self._candidates = ranked
        rows = self.grid.GetNumberRows()
        if rows > 0:
            self.grid.DeleteRows(0, rows)
        if not ranked:
            self.status_label.SetLabel(
                "No in-stock Basic/Preferred matches found. Try a shorter keyword."
            )
            return

        self.grid.AppendRows(len(ranked))
        for r, cand in enumerate(ranked):
            self.grid.SetCellValue(r, 0, cand.info.lcsc)
            self.grid.SetCellValue(r, 1, cand.info.part_type)
            self.grid.SetCellValue(r, 2, cand.info.model)
            self.grid.SetCellValue(r, 3, cand.info.package)
            self.grid.SetCellValue(r, 4, str(cand.info.stock))
            self.grid.SetCellValue(r, 5, f"{cand.unit_price:.4f}")
            self.grid.SetCellValue(r, 6, f"{cand.savings:+.2f}")
            if cand.savings > 0:
                for c in range(7):
                    self.grid.SetCellBackgroundColour(r, c, _SAVINGS_BG)
        self.status_label.SetLabel(
            f"Found {len(ranked)} in-stock Basic/Preferred alternative(s)."
        )

    def _selected_candidate(self) -> SwapCandidate | None:
        row = self.grid.GetGridCursorRow()
        if 0 <= row < len(self._candidates):
            return self._candidates[row]
        return None

    def _on_apply(self, _event: wx.Event) -> None:
        cand = self._selected_candidate()
        if cand is None:
            wx.MessageBox("Select an alternative row first.", "KiCad Toolkit", parent=self)
            return
        self.selected_info = cand.info
        self.EndModal(wx.ID_OK)

    def _on_copy(self, _event: wx.Event) -> None:
        cand = self._selected_candidate()
        if cand is None:
            return
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(cand.info.lcsc))
                self.status_label.SetLabel(f"Copied {cand.info.lcsc} to clipboard.")
            finally:
                wx.TheClipboard.Close()

    def _on_open(self, _event: wx.Event) -> None:
        cand = self._selected_candidate()
        if cand is None:
            return
        url = cand.info.url or f"https://www.lcsc.com/product-detail/{cand.info.lcsc}.html"
        webbrowser.open(url)
