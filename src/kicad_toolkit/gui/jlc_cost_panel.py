"""UI panel for Tool 4: JLCPCB BOM Cost Estimator."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

import wx
import wx.grid
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.jlc_client import JlcClient, JlcPartInfo
from ..tools.jlc_cost import (
    BomCostEstimate,
    BomGroup,
    ManualOverride,
    compute_bom_cost_estimate,
    export_estimate_csv,
    group_bom_footprints,
)

_EXTENDED_BG = wx.Colour(254, 243, 199)  # soft amber
_OOS_BG = wx.Colour(254, 226, 226)  # soft red
_BASIC_BG = wx.Colour(220, 252, 231)  # soft green


class JlcCostPanel(scrolledpanel.ScrolledPanel):
    """Scrollable panel for estimating JLCPCB BOM component and feeder costs."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._client = JlcClient()
        self._groups: list[BomGroup] = []
        self._missing_refs: list[str] = []
        self._part_info: dict[str, JlcPartInfo] = {}
        self._overrides: dict[str, ManualOverride] = {}
        self._estimate: BomCostEstimate | None = None
        self._lookup_running = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        # Top actions
        top_row = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_scan = wx.Button(self, label="Scan Board BOM")
        self.btn_refresh = wx.Button(self, label="Refresh Prices")
        top_row.Add(self.btn_scan, 1, wx.RIGHT, 6)
        top_row.Add(self.btn_refresh, 1)
        root.Add(top_row, 0, wx.EXPAND | wx.ALL, 8)

        # Settings box
        opts_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Cost Options")
        grid = wx.FlexGridSizer(rows=3, cols=2, vgap=5, hgap=8)
        grid.AddGrowableCol(1, 1)

        grid.Add(wx.StaticText(self, label="Boards:"), 0, wx.ALIGN_CENTER_VERTICAL)
        qty_row = wx.BoxSizer(wx.HORIZONTAL)
        self.boards_input = wx.TextCtrl(self, value="5", size=(52, -1))
        qty_row.Add(self.boards_input, 0, wx.RIGHT, 6)
        for preset in (5, 10, 20, 50):
            b = wx.Button(self, label=str(preset), size=(36, -1))
            b.Bind(wx.EVT_BUTTON, lambda _e, val=preset: self._set_boards(val))
            qty_row.Add(b, 0, wx.RIGHT, 3)
        grid.Add(qty_row, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Extended fee ($):"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.ext_fee_input = wx.TextCtrl(self, value="3.00")
        grid.Add(self.ext_fee_input, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Solder-joint fee:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.joint_fee_cb = wx.CheckBox(self, label="Include ($0.0017 / pad)")
        self.joint_fee_cb.SetValue(False)
        grid.Add(self.joint_fee_cb, 1, wx.ALIGN_CENTER_VERTICAL)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Summary card
        sum_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Estimate Summary")
        self.summary_label = wx.StaticText(self, label="Click 'Scan Board BOM' to estimate costs.")
        self.missing_label = wx.StaticText(self, label="Missing LCSC: 0")
        sum_box.Add(self.summary_label, 0, wx.ALL, 4)
        sum_box.Add(self.missing_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        root.Add(sum_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Table (Type & Unit $ editable for offline overrides)
        self.grid = wx.grid.Grid(self)
        self.grid.CreateGrid(0, 7)
        headers = [
            ("LCSC", 68),
            ("Qty", 36),
            ("Type", 68),
            ("Stock", 58),
            ("Unit ($)", 62),
            ("Fee ($)", 54),
            ("Total ($)", 64),
        ]
        for col, (title, width) in enumerate(headers):
            self.grid.SetColLabelValue(col, title)
            self.grid.SetColSize(col, width)
        self.grid.HideRowLabels()
        self.grid.SetMinSize((-1, 180))
        root.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Bottom action buttons
        bottom_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_select = wx.Button(self, label="Select on PCB")
        btn_export = wx.Button(self, label="Export CSV")
        bottom_row.Add(btn_select, 1, wx.RIGHT, 6)
        bottom_row.Add(btn_export, 1)
        root.Add(bottom_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.btn_scan.Bind(wx.EVT_BUTTON, lambda _e: self._scan_board(force_refresh=False))
        self.btn_refresh.Bind(wx.EVT_BUTTON, lambda _e: self._scan_board(force_refresh=True))
        self.boards_input.Bind(wx.EVT_TEXT, lambda _e: self._recalculate())
        self.ext_fee_input.Bind(wx.EVT_TEXT, lambda _e: self._recalculate())
        self.joint_fee_cb.Bind(wx.EVT_CHECKBOX, lambda _e: self._recalculate())
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self._on_cell_edited)
        btn_select.Bind(wx.EVT_BUTTON, self._on_select_on_pcb)
        btn_export.Bind(wx.EVT_BUTTON, self._on_export_csv)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _set_boards(self, value: int) -> None:
        self.boards_input.SetValue(str(value))
        self._recalculate()

    def _parse_settings(self) -> tuple[int, float]:
        try:
            boards = max(1, int(self.boards_input.GetValue().strip()))
        except ValueError:
            boards = 5
        try:
            ext_fee = max(0.0, float(self.ext_fee_input.GetValue().strip()))
        except ValueError:
            ext_fee = 3.00
        return boards, ext_fee

    def _scan_board(self, *, force_refresh: bool) -> None:
        if self._lookup_running:
            self._set_status("Price lookup already running...")
            return
        try:
            footprints = self._get_adapter().get_bom_footprints()
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return

        self._groups, self._missing_refs = group_bom_footprints(footprints)
        if not self._groups:
            self._recalculate()
            self._set_status("No footprints with LCSC part numbers found.")
            return

        # Pre-populate any cached entries immediately for instant feedback.
        for grp in self._groups:
            cached = self._client.get_cached(grp.lcsc)
            if cached is not None:
                self._part_info[grp.lcsc] = cached
        self._recalculate()

        codes_to_fetch = [
            grp.lcsc
            for grp in self._groups
            if force_refresh or grp.lcsc not in self._part_info
        ]
        if not codes_to_fetch:
            self._set_status(f"Loaded {len(self._groups)} unique LCSC part(s) from cache.")
            return

        self._lookup_running = True
        self.btn_scan.Enable(False)
        self.btn_refresh.Enable(False)
        self._set_status(f"Looking up {len(codes_to_fetch)} LCSC part(s) on JLCPCB...")

        def worker() -> None:
            fetched: dict[str, JlcPartInfo] = {}
            failed = 0
            for idx, code in enumerate(codes_to_fetch, start=1):
                info = self._client.fetch_part(code, force_refresh=force_refresh)
                if info is not None:
                    fetched[code] = info
                else:
                    failed += 1
                wx.CallAfter(
                    self._set_status,
                    f"Looking up JLCPCB parts... {idx}/{len(codes_to_fetch)}",
                )
            wx.CallAfter(self._on_lookup_complete, fetched, failed)

        threading.Thread(target=worker, daemon=True).start()

    def _on_lookup_complete(self, fetched: dict[str, JlcPartInfo], failed: int) -> None:
        self._lookup_running = False
        self.btn_scan.Enable(True)
        self.btn_refresh.Enable(True)
        self._part_info.update(fetched)
        self._recalculate()
        note = f" ({failed} unavailable offline)" if failed else ""
        self._set_status(f"Updated {len(fetched)} JLCPCB part(s){note}.")

    def _recalculate(self) -> None:
        boards, ext_fee = self._parse_settings()
        est = compute_bom_cost_estimate(
            self._groups,
            self._missing_refs,
            self._part_info,
            boards=boards,
            extended_fee=ext_fee,
            include_joint_fee=self.joint_fee_cb.GetValue(),
            overrides=self._overrides,
        )
        self._estimate = est
        self._update_summary(est)
        self._populate_grid(est)

    def _update_summary(self, est: BomCostEstimate) -> None:
        self.summary_label.SetLabel(
            f"Parts: ${est.parts_subtotal:.2f} | "
            f"Extended ({est.extended_part_count}): ${est.feeder_fee_total:.2f} | "
            f"Total ({est.boards} bds): ${est.grand_total:.2f} (${est.per_board_cost:.2f}/bd)"
        )
        if est.missing_lcsc_refs:
            shown = ", ".join(est.missing_lcsc_refs[:6])
            extra = ", ..." if len(est.missing_lcsc_refs) > 6 else ""
            self.missing_label.SetLabel(
                f"Missing LCSC: {len(est.missing_lcsc_refs)} ({shown}{extra})"
            )
        else:
            self.missing_label.SetLabel("Missing LCSC: 0")

    def _populate_grid(self, est: BomCostEstimate) -> None:
        rows = self.grid.GetNumberRows()
        if rows > 0:
            self.grid.DeleteRows(0, rows)
        if not est.lines:
            return
        self.grid.AppendRows(len(est.lines))
        for r, ln in enumerate(est.lines):
            self.grid.SetCellValue(r, 0, ln.group.lcsc)
            self.grid.SetCellValue(r, 1, str(ln.total_qty))
            self.grid.SetCellValue(r, 2, ln.part_type)
            self.grid.SetCellValue(r, 3, str(ln.stock))
            self.grid.SetCellValue(r, 4, f"{ln.unit_price:.4f}")
            self.grid.SetCellValue(r, 5, f"{ln.feeder_fee:.2f}")
            self.grid.SetCellValue(r, 6, f"{ln.line_total:.2f}")

            for c in (0, 1, 3, 5, 6):
                self.grid.SetReadOnly(r, c, True)

            bg = None
            if ln.out_of_stock or ln.low_stock:
                bg = _OOS_BG
            elif ln.part_type == "Extended":
                bg = _EXTENDED_BG
            elif ln.part_type in ("Basic", "Preferred"):
                bg = _BASIC_BG
            if bg is not None:
                for c in range(7):
                    self.grid.SetCellBackgroundColour(r, c, bg)

    def _on_cell_edited(self, event: wx.grid.GridEvent) -> None:
        row = event.GetRow()
        col = event.GetCol()
        if self._estimate is None or row < 0 or row >= len(self._estimate.lines):
            return
        lcsc = self.grid.GetCellValue(row, 0).strip().upper()
        prev = self._overrides.get(lcsc, ManualOverride())

        if col == 2:
            raw_type = self.grid.GetCellValue(row, 2).strip().title()
            if raw_type in ("Basic", "Preferred", "Extended"):
                self._overrides[lcsc] = ManualOverride(
                    unit_price=prev.unit_price,
                    part_type=raw_type,
                )
        elif col == 4:
            raw_price = self.grid.GetCellValue(row, 4).strip().lstrip("$")
            try:
                price = max(0.0, float(raw_price))
            except ValueError:
                return
            self._overrides[lcsc] = ManualOverride(
                unit_price=price,
                part_type=prev.part_type,
            )
        wx.CallAfter(self._recalculate)

    def _on_select_on_pcb(self, _event: wx.Event) -> None:
        if self._estimate is None or not self._estimate.lines:
            self._set_status("Scan Board BOM first.")
            return
        row = self.grid.GetGridCursorRow()
        if row < 0 or row >= len(self._estimate.lines):
            self._set_status("Click a row in the table first.")
            return
        line = self._estimate.lines[row]
        try:
            count = self._get_adapter().select_items_by_ids(line.group.item_ids)
            self._set_status(f"Selected {count} footprint(s) for {line.group.lcsc}.")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)

    def _on_export_csv(self, _event: wx.Event) -> None:
        if self._estimate is None or not self._estimate.lines:
            self._set_status("Nothing to export. Scan Board BOM first.")
            return
        with wx.FileDialog(
            self,
            "Export JLCPCB Cost Estimate CSV",
            wildcard="CSV files (*.csv)|*.csv",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
            defaultFile="jlcpcb_bom_estimate.csv",
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            out_path = Path(dlg.GetPath())
            try:
                export_estimate_csv(self._estimate, out_path)
                self._set_status(f"Exported CSV to {out_path.name}.")
            except Exception as exc:
                wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
