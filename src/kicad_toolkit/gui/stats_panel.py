"""UI panel for Tool 8: Pre-Fab Checklist & Board Stats."""

from __future__ import annotations

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..tools.board_stats import BoardStatsReport, analyze_board_stats


class StatsPanel(scrolledpanel.ScrolledPanel):
    """Compact board stats, JLCPCB size-tier badge, and pre-fab checklist."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._last_report: BoardStatsReport | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        btn_scan = wx.Button(self, label="Refresh Board Stats")
        root.Add(btn_scan, 0, wx.EXPAND | wx.ALL, 8)

        geom_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Board Geometry")
        self.size_label = wx.StaticText(self, label="Size: —")
        self.tier_label = wx.StaticText(self, label="JLCPCB tier: —")
        self.layers_label = wx.StaticText(self, label="Copper layers: —")
        geom_box.Add(self.size_label, 0, wx.ALL, 4)
        geom_box.Add(self.tier_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        geom_box.Add(self.layers_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        root.Add(geom_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        fp_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Footprints & Assembly")
        self.total_label = wx.StaticText(self, label="Total footprints: —")
        self.mount_label = wx.StaticText(self, label="SMD / THT / Other: —")
        self.side_label = wx.StaticText(self, label="Top / Bottom: —")
        self.assy_label = wx.StaticText(self, label="Assembly mode: —")
        fp_box.Add(self.total_label, 0, wx.ALL, 4)
        fp_box.Add(self.mount_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        fp_box.Add(self.side_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        fp_box.Add(self.assy_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        root.Add(fp_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        check_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Pre-Fab Checklist")
        self.missing_label = wx.StaticText(self, label="Missing LCSC: —")
        btn_sel_missing = wx.Button(self, label="Select Missing-LCSC Parts on PCB")
        check_box.Add(self.missing_label, 0, wx.ALL, 4)
        check_box.Add(btn_sel_missing, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        root.Add(check_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_scan.Bind(wx.EVT_BUTTON, self._on_scan)
        btn_sel_missing.Bind(wx.EVT_BUTTON, self._on_select_missing)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _on_scan(self, _event: wx.Event) -> None:
        try:
            snap = self._get_adapter().get_board_stats_snapshot()
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return

        r = analyze_board_stats(snap)
        self._last_report = r
        if r.has_outline:
            self.size_label.SetLabel(
                f"Size: {r.width_mm:.2f} × {r.height_mm:.2f} mm ({r.area_cm2:.1f} cm²)"
            )
            tier = "Large (>100×100 mm)" if r.jlc_large_board else "Promo OK (≤100×100 mm)"
            self.tier_label.SetLabel(f"JLCPCB size tier: {tier}")
        else:
            self.size_label.SetLabel("Size: No Edge.Cuts outline found")
            self.tier_label.SetLabel("JLCPCB size tier: Unknown")
        self.layers_label.SetLabel(f"Copper layers: {r.copper_layers}")
        self.total_label.SetLabel(f"Total footprints: {r.total_footprints}")
        self.mount_label.SetLabel(
            f"SMD: {r.smd_count} | THT: {r.tht_count} | Other: {r.other_count}"
        )
        self.side_label.SetLabel(f"Top: {r.top_count} | Bottom: {r.bottom_count}")
        self.assy_label.SetLabel(f"Assembly mode: {r.assembly_hint}")
        if r.missing_lcsc_refs:
            shown = ", ".join(r.missing_lcsc_refs[:6])
            extra = ", ..." if len(r.missing_lcsc_refs) > 6 else ""
            self.missing_label.SetLabel(
                f"Missing LCSC: {len(r.missing_lcsc_refs)} ({shown}{extra})"
            )
        else:
            self.missing_label.SetLabel("Missing LCSC: 0 (all good!)")
        self._set_status(f"Scanned board: {r.total_footprints} footprint(s).")

    def _on_select_missing(self, _event: wx.Event) -> None:
        if not self._last_report or not self._last_report.missing_lcsc_ids:
            self._set_status("No missing-LCSC parts to select.")
            return
        try:
            count = self._get_adapter().select_items_by_ids(self._last_report.missing_lcsc_ids)
            self._set_status(f"Selected {count} missing-LCSC footprint(s).")
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
