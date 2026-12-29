"""UI panel for Tool 4: JLCPCB BOM Cost Estimator."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

import wx
import wx.grid

from ..core.adapters import EditorAdapter
from ..core.jlc_client import JlcClient, JlcPartInfo
from ..tools.jlc_cost import (
    AssemblyTier,
    BomCostEstimate,
    BomGroup,
    ManualOverride,
    compute_bom_cost_estimate,
    estimate_pcba_fees,
    export_estimate_csv,
    group_bom_footprints,
)
from .swap_dialog import BasicSwapDialog

_EXTENDED_BG = wx.Colour(254, 243, 199)  # soft amber
_OOS_BG = wx.Colour(254, 226, 226)  # soft red
_BASIC_BG = wx.Colour(220, 252, 231)  # soft green
_DNP_BG = wx.Colour(226, 232, 240)  # muted gray
_DNP_FG = wx.Colour(100, 116, 139)  # slate text
_NORMAL_FG = wx.Colour(15, 23, 42)


class JlcCostPanel(wx.Panel):
    """Panel for estimating JLCPCB BOM component and feeder costs."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        # Lazy-initialized on first scan so plugin launch never blocks on disk I/O.
        self._client: JlcClient | None = None
        self._groups: list[BomGroup] = []
        self._missing_refs: list[str] = []
        self._part_info: dict[str, JlcPartInfo] = {}
        self._overrides: dict[str, ManualOverride] = {}
        self._dnp_codes: set[str] = set()
        self._estimate: BomCostEstimate | None = None
        self._lookup_running = False
        self._updating_fees = False
        self._last_auto_key: tuple[AssemblyTier, int] | None = None
        self._build_ui()

    def _get_client(self) -> JlcClient:
        if self._client is None:
            self._client = JlcClient()
        return self._client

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
        grid = wx.FlexGridSizer(rows=6, cols=2, vgap=5, hgap=8)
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

        grid.Add(wx.StaticText(self, label="Assembly tier:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.tier_choice = wx.Choice(
            self,
            choices=[
                "Auto (detect 1/2-sided)",
                "Economic (1-sided)",
                "Standard (1/2-sided)",
            ],
        )
        self.tier_choice.SetSelection(0)
        grid.Add(self.tier_choice, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="PCBA fees:"), 0, wx.ALIGN_CENTER_VERTICAL)
        pcba_flags = wx.BoxSizer(wx.HORIZONTAL)
        self.pcba_fees_cb = wx.CheckBox(self, label="Include PCBA")
        self.pcba_fees_cb.SetValue(True)
        self.nitrogen_cb = wx.CheckBox(self, label="Nitrogen reflow")
        self.nitrogen_cb.SetValue(True)
        pcba_flags.Add(self.pcba_fees_cb, 0, wx.RIGHT, 10)
        pcba_flags.Add(self.nitrogen_cb, 0)
        grid.Add(pcba_flags, 1, wx.ALIGN_CENTER_VERTICAL)

        grid.Add(
            wx.StaticText(self, label="Setup / Stencil / N2 ($):"),
            0,
            wx.ALIGN_CENTER_VERTICAL,
        )
        fees_row = wx.BoxSizer(wx.HORIZONTAL)
        self.setup_fee_input = wx.TextCtrl(self, value="8.24", size=(52, -1))
        self.stencil_fee_input = wx.TextCtrl(self, value="1.55", size=(52, -1))
        self.nitrogen_fee_input = wx.TextCtrl(self, value="0.91", size=(52, -1))
        fees_row.Add(self.setup_fee_input, 1, wx.RIGHT, 4)
        fees_row.Add(self.stencil_fee_input, 1, wx.RIGHT, 4)
        fees_row.Add(self.nitrogen_fee_input, 1)
        grid.Add(fees_row, 1, wx.EXPAND)

        grid.Add(wx.StaticText(self, label="Solder-joint fee:"), 0, wx.ALIGN_CENTER_VERTICAL)
        self.joint_fee_cb = wx.CheckBox(self, label="Include ($0.0017 / pad)")
        self.joint_fee_cb.SetValue(True)
        grid.Add(self.joint_fee_cb, 1, wx.ALIGN_CENTER_VERTICAL)

        opts_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(opts_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Summary card
        sum_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Estimate Summary")
        self.summary_label = wx.StaticText(self, label="Click 'Scan Board BOM' to estimate costs.")
        self.fees_summary_label = wx.StaticText(
            self, label="Setup: $0.00 | Stencil: $0.00 | Nitrogen: $0.00"
        )
        self.total_summary_label = wx.StaticText(self, label="Est. PCBA Total: $0.00 ($0.00/bd)")
        self.missing_label = wx.StaticText(self, label="Missing LCSC: 0 | DNP: 0")
        sum_box.Add(self.summary_label, 0, wx.LEFT | wx.RIGHT | wx.TOP, 4)
        sum_box.Add(self.fees_summary_label, 0, wx.LEFT | wx.RIGHT | wx.TOP, 2)
        sum_box.Add(self.total_summary_label, 0, wx.LEFT | wx.RIGHT | wx.TOP, 2)
        sum_box.Add(self.missing_label, 0, wx.ALL, 4)
        root.Add(sum_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Table: Place checkbox + LCSC/Qty/Type/Stock/Unit/Fee/Total
        self.grid = wx.grid.Grid(self)
        self.grid.CreateGrid(0, 8)
        headers = [
            ("Place", 42),
            ("LCSC", 66),
            ("Qty", 34),
            ("Type", 66),
            ("Stock", 54),
            ("Unit ($)", 58),
            ("Fee ($)", 50),
            ("Total ($)", 58),
        ]
        for col, (title, width) in enumerate(headers):
            self.grid.SetColLabelValue(col, title)
            self.grid.SetColSize(col, width)
        self.grid.HideRowLabels()
        self.grid.SetMinSize((-1, 180))
        root.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        # Bottom action buttons
        bottom_row = wx.BoxSizer(wx.HORIZONTAL)
        btn_swap = wx.Button(self, label="Find Basic Swap")
        btn_select = wx.Button(self, label="Select on PCB")
        btn_export = wx.Button(self, label="Export CSV")
        bottom_row.Add(btn_swap, 1, wx.RIGHT, 6)
        bottom_row.Add(btn_select, 1, wx.RIGHT, 6)
        bottom_row.Add(btn_export, 1)
        root.Add(bottom_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.btn_scan.Bind(wx.EVT_BUTTON, lambda _e: self._scan_board(force_refresh=False))
        self.btn_refresh.Bind(wx.EVT_BUTTON, lambda _e: self._scan_board(force_refresh=True))
        self.boards_input.Bind(wx.EVT_TEXT, lambda _e: self._recalculate())
        self.ext_fee_input.Bind(wx.EVT_TEXT, lambda _e: self._recalculate())
        self.tier_choice.Bind(wx.EVT_CHOICE, lambda _e: self._recalculate())
        self.pcba_fees_cb.Bind(wx.EVT_CHECKBOX, lambda _e: self._recalculate())
        self.nitrogen_cb.Bind(wx.EVT_CHECKBOX, lambda _e: self._recalculate())
        self.setup_fee_input.Bind(wx.EVT_TEXT, lambda _e: self._recalculate())
        self.stencil_fee_input.Bind(wx.EVT_TEXT, lambda _e: self._recalculate())
        self.nitrogen_fee_input.Bind(wx.EVT_TEXT, lambda _e: self._recalculate())
        self.joint_fee_cb.Bind(wx.EVT_CHECKBOX, lambda _e: self._recalculate())
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self._on_cell_edited)
        self.grid.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self._on_cell_clicked)
        btn_swap.Bind(wx.EVT_BUTTON, self._on_find_swap)
        btn_select.Bind(wx.EVT_BUTTON, self._on_select_on_pcb)
        btn_export.Bind(wx.EVT_BUTTON, self._on_export_csv)

        self.SetSizer(root)

    def _set_boards(self, value: int) -> None:
        self.boards_input.SetValue(str(value))
        self._recalculate()

    @staticmethod
    def _parse_float(ctrl: wx.TextCtrl, default: float) -> float:
        try:
            return max(0.0, float(ctrl.GetValue().strip()))
        except ValueError:
            return default

    def _parse_settings(self) -> tuple[int, float, float, float, float]:
        try:
            boards = max(1, int(self.boards_input.GetValue().strip()))
        except ValueError:
            boards = 5
        ext_fee = self._parse_float(self.ext_fee_input, 3.00)
        setup_fee = self._parse_float(self.setup_fee_input, 8.24)
        stencil_fee = self._parse_float(self.stencil_fee_input, 1.55)
        nitrogen_fee = self._parse_float(self.nitrogen_fee_input, 0.91)
        return boards, ext_fee, setup_fee, stencil_fee, nitrogen_fee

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

        client = self._get_client()
        for grp in self._groups:
            cached = client.get_cached(grp.lcsc)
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
                info = client.fetch_part(code, force_refresh=force_refresh)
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

    def _selected_tier(self) -> AssemblyTier:
        return [
            AssemblyTier.AUTO,
            AssemblyTier.ECONOMIC,
            AssemblyTier.STANDARD,
        ][self.tier_choice.GetSelection()]

    def _active_side_count(self) -> int:
        sides = {
            s
            for grp in self._groups
            if grp.lcsc.upper() not in self._dnp_codes
            for s in grp.sides
        }
        return len(sides)

    def _sync_auto_fees(self) -> None:
        if not self._groups:
            return
        tier = self._selected_tier()
        sides = self._active_side_count()
        key = (tier, sides)
        if key == self._last_auto_key:
            return
        self._last_auto_key = key
        _label, setup, stencil, nitrogen = estimate_pcba_fees(tier, sides)
        self._updating_fees = True
        try:
            self.setup_fee_input.SetValue(f"{setup:.2f}")
            self.stencil_fee_input.SetValue(f"{stencil:.2f}")
            self.nitrogen_fee_input.SetValue(f"{nitrogen:.2f}")
        finally:
            self._updating_fees = False

    def _recalculate(self) -> None:
        if self._updating_fees:
            return
        self._sync_auto_fees()
        boards, ext_fee, setup_fee, stencil_fee, nitrogen_fee = self._parse_settings()
        est = compute_bom_cost_estimate(
            self._groups,
            self._missing_refs,
            self._part_info,
            boards=boards,
            extended_fee=ext_fee,
            include_joint_fee=self.joint_fee_cb.GetValue(),
            include_pcba_fees=self.pcba_fees_cb.GetValue(),
            setup_fee=setup_fee,
            stencil_fee=stencil_fee,
            include_nitrogen_fee=self.nitrogen_cb.GetValue(),
            nitrogen_fee=nitrogen_fee,
            overrides=self._overrides,
            dnp_codes=self._dnp_codes,
        )
        self._estimate = est
        self._update_summary(est)
        self._populate_grid(est)

    def _update_summary(self, est: BomCostEstimate) -> None:
        self.summary_label.SetLabel(
            f"Parts: ${est.parts_subtotal:.2f} | "
            f"Extended ({est.extended_part_count}): ${est.feeder_fee_total:.2f} | "
            f"SMT Joints: ${est.joint_fee_total:.2f}"
        )
        self.fees_summary_label.SetLabel(
            f"{est.effective_tier} ({est.active_sides}-sided) — "
            f"Setup: ${est.setup_fee:.2f} | "
            f"Stencil: ${est.stencil_fee:.2f} | "
            f"Nitrogen: ${est.nitrogen_fee:.2f}"
        )
        self.total_summary_label.SetLabel(
            f"Est. PCBA Total ({est.boards} bds): ${est.grand_total:.2f} "
            f"(${est.per_board_cost:.2f}/bd)"
        )
        if est.missing_lcsc_refs:
            shown = ", ".join(est.missing_lcsc_refs[:5])
            extra = ", ..." if len(est.missing_lcsc_refs) > 5 else ""
            missing_text = f"Missing LCSC: {len(est.missing_lcsc_refs)} ({shown}{extra})"
        else:
            missing_text = "Missing LCSC: 0"
        self.missing_label.SetLabel(f"{missing_text} | DNP: {est.dnp_count}")

    def _populate_grid(self, est: BomCostEstimate) -> None:
        rows = self.grid.GetNumberRows()
        if rows > 0:
            self.grid.DeleteRows(0, rows)
        if not est.lines:
            return
        self.grid.AppendRows(len(est.lines))
        for r, ln in enumerate(est.lines):
            # Boolean checkbox column for Place / DNP
            self.grid.SetCellRenderer(r, 0, wx.grid.GridCellBoolRenderer())
            self.grid.SetCellEditor(r, 0, wx.grid.GridCellBoolEditor())
            self.grid.SetCellAlignment(r, 0, wx.ALIGN_CENTER, wx.ALIGN_CENTER)
            self.grid.SetCellValue(r, 0, "" if ln.dnp else "1")

            self.grid.SetCellValue(r, 1, ln.group.lcsc)
            self.grid.SetCellValue(r, 2, str(ln.total_qty))
            self.grid.SetCellValue(r, 3, ln.part_type)
            self.grid.SetCellValue(r, 4, str(ln.stock))
            self.grid.SetCellValue(r, 5, f"{ln.unit_price:.4f}")
            self.grid.SetCellValue(r, 6, f"{ln.feeder_fee:.2f}")
            self.grid.SetCellValue(r, 7, f"{ln.line_total:.2f}")

            for c in (1, 2, 4, 6, 7):
                self.grid.SetReadOnly(r, c, True)

            if ln.dnp:
                bg, fg = _DNP_BG, _DNP_FG
            elif ln.out_of_stock or ln.low_stock:
                bg, fg = _OOS_BG, _NORMAL_FG
            elif ln.part_type == "Extended":
                bg, fg = _EXTENDED_BG, _NORMAL_FG
            elif ln.part_type in ("Basic", "Preferred"):
                bg, fg = _BASIC_BG, _NORMAL_FG
            else:
                bg, fg = wx.WHITE, _NORMAL_FG
            for c in range(8):
                self.grid.SetCellBackgroundColour(r, c, bg)
                self.grid.SetCellTextColour(r, c, fg)

    def _on_cell_clicked(self, event: wx.grid.GridEvent) -> None:
        if event.GetCol() == 0 and self._estimate is not None:
            row = event.GetRow()
            if 0 <= row < len(self._estimate.lines):
                lcsc = self._estimate.lines[row].group.lcsc.upper()
                if lcsc in self._dnp_codes:
                    self._dnp_codes.discard(lcsc)
                    self._set_status(f"Placed {lcsc} back in BOM estimate.")
                else:
                    self._dnp_codes.add(lcsc)
                    self._set_status(f"Marked {lcsc} as Do Not Place (excluded from cost).")
                wx.CallAfter(self._recalculate)
                return
        event.Skip()

    def _on_cell_edited(self, event: wx.grid.GridEvent) -> None:
        row = event.GetRow()
        col = event.GetCol()
        if self._estimate is None or row < 0 or row >= len(self._estimate.lines):
            return
        lcsc = self.grid.GetCellValue(row, 1).strip().upper()
        prev = self._overrides.get(lcsc, ManualOverride())

        if col == 0:
            if self.grid.GetCellValue(row, 0):
                self._dnp_codes.discard(lcsc)
            else:
                self._dnp_codes.add(lcsc)
        elif col == 3:
            raw_type = self.grid.GetCellValue(row, 3).strip().title()
            if raw_type in ("Basic", "Preferred", "Extended"):
                self._overrides[lcsc] = ManualOverride(
                    unit_price=prev.unit_price,
                    part_type=raw_type,
                )
        elif col == 5:
            raw_price = self.grid.GetCellValue(row, 5).strip().lstrip("$")
            try:
                price = max(0.0, float(raw_price))
            except ValueError:
                return
            self._overrides[lcsc] = ManualOverride(
                unit_price=price,
                part_type=prev.part_type,
            )
        wx.CallAfter(self._recalculate)

    def _on_find_swap(self, _event: wx.Event) -> None:
        if self._estimate is None or not self._estimate.lines:
            self._set_status("Scan Board BOM first.")
            return
        row = self.grid.GetGridCursorRow()
        if row < 0 or row >= len(self._estimate.lines):
            self._set_status("Select a component row first.")
            return
        line = self._estimate.lines[row]
        existing = self._part_info.get(line.group.lcsc)
        parts = [line.group.value.strip()]
        if existing and existing.package:
            parts.append(existing.package.strip())
        query = " ".join(p for p in parts if p) or line.group.lcsc

        with BasicSwapDialog(self, self._get_client(), line, query) as dlg:
            if dlg.ShowModal() == wx.ID_OK and dlg.selected_info is not None:
                chosen = dlg.selected_info
                self._overrides[line.group.lcsc] = ManualOverride(
                    unit_price=chosen.unit_price_for_qty(line.total_qty),
                    part_type=chosen.part_type,
                )
                self._part_info[chosen.lcsc] = chosen
                self._recalculate()
                self._set_status(
                    f"Simulated swap: {line.group.lcsc} -> {chosen.lcsc} ({chosen.part_type})."
                )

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
