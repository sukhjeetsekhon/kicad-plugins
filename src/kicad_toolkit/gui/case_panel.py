"""UI panel for Tool 14: Parametric 3D-Printable PCB Case Generator."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import wx
import wx.lib.scrolledpanel as scrolledpanel

from ..core.adapters import EditorAdapter
from ..core.freecad_case_export import export_case_via_freecad
from ..core.mesh_export import detect_step_backend, export_3mf, export_binary_stl, export_obj
from ..tools.case_generator import (
    CaseCutout,
    CaseParams,
    CutoutKind,
    LidStyle,
    Standoff,
    VentPattern,
    auto_detect_case_features,
    build_case_meshes,
    generate_openscad_script,
    generate_vent_holes,
)


class _CasePreviewCanvas(wx.Panel):
    """Lightweight 2D top-view preview of the PCB outline, standoffs, cutouts & vents."""

    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent, size=(-1, 140), style=wx.BORDER_SIMPLE)
        self.SetBackgroundColour(wx.Colour(248, 250, 252))
        self._params = CaseParams()
        self._standoffs: list[Standoff] = []
        self._cutouts: list[CaseCutout] = []
        self.Bind(wx.EVT_PAINT, self._on_paint)

    def update_scene(
        self,
        params: CaseParams,
        standoffs: list[Standoff],
        cutouts: list[CaseCutout],
    ) -> None:
        self._params = params
        self._standoffs = list(standoffs)
        self._cutouts = list(cutouts)
        self.Refresh()

    def _on_paint(self, _event: wx.Event) -> None:
        dc = wx.PaintDC(self)
        cw, ch = self.GetClientSize()
        if cw < 20 or ch < 20:
            return
        p = self._params
        inner_w = p.board_w_mm + 2.0 * p.clearance_mm
        inner_h = p.board_h_mm + 2.0 * p.clearance_mm
        outer_w = inner_w + 2.0 * p.wall_mm
        outer_h = inner_h + 2.0 * p.wall_mm
        scale = min((cw - 24) / max(1.0, outer_w), (ch - 24) / max(1.0, outer_h))
        cx, cy = cw / 2.0, ch / 2.0

        def _rect(x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int]:
            px0 = int(round(cx + x0 * scale))
            py0 = int(round(cy - y1 * scale))
            px1 = int(round(cx + x1 * scale))
            py1 = int(round(cy - y0 * scale))
            return px0, py0, max(1, px1 - px0), max(1, py1 - py0)

        # Outer case shell
        dc.SetPen(wx.Pen(wx.Colour(51, 65, 85), 2))
        dc.SetBrush(wx.Brush(wx.Colour(226, 232, 240)))
        dc.DrawRectangle(*_rect(-outer_w / 2, -outer_h / 2, outer_w / 2, outer_h / 2))

        # PCB outline
        dc.SetPen(wx.Pen(wx.Colour(22, 101, 52), 1))
        dc.SetBrush(wx.Brush(wx.Colour(220, 252, 231)))
        hw, hh = p.board_w_mm / 2, p.board_h_mm / 2
        dc.DrawRectangle(*_rect(-hw, -hh, hw, hh))

        # Vents
        top_blocked = [
            (
                c.x_mm - c.width_mm / 2,
                c.y_mm - c.height_mm / 2,
                c.x_mm + c.width_mm / 2,
                c.y_mm + c.height_mm / 2,
            )
            for c in self._cutouts
            if c.enabled and c.side == "top"
        ]
        dc.SetPen(wx.Pen(wx.Colour(148, 163, 184), 1))
        dc.SetBrush(wx.Brush(wx.Colour(203, 213, 225)))
        for vx0, vy0, vx1, vy1 in generate_vent_holes(
            p.vent_pattern, inner_w, inner_h, top_blocked
        ):
            dc.DrawRectangle(*_rect(vx0, vy0, vx1, vy1))

        # Cutouts
        for c in self._cutouts:
            if not c.enabled:
                continue
            if c.kind is CutoutKind.HEADER:
                dc.SetPen(wx.Pen(wx.Colour(29, 78, 216), 1))
                dc.SetBrush(wx.Brush(wx.Colour(191, 219, 254)))
            elif c.kind in (CutoutKind.PORT, CutoutKind.TERMINAL):
                dc.SetPen(wx.Pen(wx.Colour(194, 65, 12), 1))
                dc.SetBrush(wx.Brush(wx.Colour(254, 215, 170)))
            else:
                dc.SetPen(wx.Pen(wx.Colour(21, 128, 61), 1))
                dc.SetBrush(wx.Brush(wx.Colour(187, 247, 208)))

            if c.side == "top":
                dc.DrawRectangle(
                    *_rect(
                        c.x_mm - c.width_mm / 2,
                        c.y_mm - c.height_mm / 2,
                        c.x_mm + c.width_mm / 2,
                        c.y_mm + c.height_mm / 2,
                    )
                )
            elif c.side == "front":
                dc.DrawRectangle(
                    *_rect(
                        c.x_mm - c.width_mm / 2, -outer_h / 2, c.x_mm + c.width_mm / 2, -inner_h / 2
                    )
                )
            elif c.side == "back":
                dc.DrawRectangle(
                    *_rect(
                        c.x_mm - c.width_mm / 2, inner_h / 2, c.x_mm + c.width_mm / 2, outer_h / 2
                    )
                )
            elif c.side == "left":
                dc.DrawRectangle(
                    *_rect(
                        -outer_w / 2, c.x_mm - c.width_mm / 2, -inner_w / 2, c.x_mm + c.width_mm / 2
                    )
                )
            elif c.side == "right":
                dc.DrawRectangle(
                    *_rect(
                        inner_w / 2, c.x_mm - c.width_mm / 2, outer_w / 2, c.x_mm + c.width_mm / 2
                    )
                )

        # Standoffs
        dc.SetPen(wx.Pen(wx.Colour(15, 23, 42), 1))
        dc.SetBrush(wx.Brush(wx.Colour(100, 116, 139)))
        for st in self._standoffs:
            if not st.enabled:
                continue
            px = int(round(cx + st.x_mm * scale))
            py = int(round(cy - st.y_mm * scale))
            r_out = max(2, int(round((st.outer_dia_mm / 2.0) * scale)))
            dc.DrawCircle(px, py, r_out)


class CasePanel(scrolledpanel.ScrolledPanel):
    """Parametric 2-piece PCB enclosure generator and exporter."""

    def __init__(
        self,
        parent: wx.Window,
        get_adapter: Callable[[], EditorAdapter],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._get_adapter = get_adapter
        self._set_status = set_status
        self._standoffs: list[Standoff] = []
        self._cutouts: list[CaseCutout] = []
        self._step_backend = detect_step_backend()
        self._build_ui()
        self._refresh_preview()

    def _build_ui(self) -> None:
        root = wx.BoxSizer(wx.VERTICAL)

        self.scan_btn = wx.Button(self, label="Scan PCB Outline, Holes & Ports")
        self.scan_btn.Bind(wx.EVT_BUTTON, self._on_scan)
        root.Add(self.scan_btn, 0, wx.EXPAND | wx.ALL, 6)

        self.preview = _CasePreviewCanvas(self)
        root.Add(self.preview, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        dim_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Dimensions (mm)")
        grid = wx.FlexGridSizer(rows=4, cols=4, vgap=4, hgap=6)
        self.bw_in = wx.TextCtrl(self, value="50.0", size=(58, -1))
        self.bh_in = wx.TextCtrl(self, value="40.0", size=(58, -1))
        self.wall_in = wx.TextCtrl(self, value="2.0", size=(58, -1))
        self.clear_in = wx.TextCtrl(self, value="0.5", size=(58, -1))
        self.floor_in = wx.TextCtrl(self, value="2.0", size=(58, -1))
        self.lid_t_in = wx.TextCtrl(self, value="2.0", size=(58, -1))
        self.standoff_in = wx.TextCtrl(self, value="4.0", size=(58, -1))
        self.inner_h_in = wx.TextCtrl(self, value="10.0", size=(58, -1))
        for label, ctrl in (
            ("PCB W:", self.bw_in), ("PCB H:", self.bh_in),
            ("Wall:", self.wall_in), ("Clear:", self.clear_in),
            ("Floor:", self.floor_in), ("Lid T:", self.lid_t_in),
            ("Standoff:", self.standoff_in), ("Inner H:", self.inner_h_in),
        ):
            grid.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            grid.Add(ctrl, 0, wx.EXPAND)
            ctrl.Bind(wx.EVT_TEXT, lambda _e: self._refresh_preview())
        dim_box.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
        root.Add(dim_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        opt_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Lid & Ventilation")
        opt_row = wx.BoxSizer(wx.HORIZONTAL)
        self.lid_choice = wx.Choice(self, choices=["Snap-fit lip", "Screw-together"])
        self.lid_choice.SetSelection(0)
        self.lid_choice.Bind(wx.EVT_CHOICE, lambda _e: self._refresh_preview())
        self.vent_choice = wx.Choice(
            self, choices=["Slots", "Round grid", "Hex / Honeycomb", "None"]
        )
        self.vent_choice.SetSelection(0)
        self.vent_choice.Bind(wx.EVT_CHOICE, lambda _e: self._refresh_preview())
        opt_row.Add(self.lid_choice, 1, wx.RIGHT, 6)
        opt_row.Add(self.vent_choice, 1)
        opt_box.Add(opt_row, 0, wx.EXPAND | wx.ALL, 6)
        self.side_vents_cb = wx.CheckBox(self, label="Add side ventilation slots")
        self.side_vents_cb.Bind(wx.EVT_CHECKBOX, lambda _e: self._refresh_preview())
        opt_box.Add(self.side_vents_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        fc_avail = self._step_backend == "freecad"
        self.use_freecad_cb = wx.CheckBox(
            self,
            label=(
                "Use FreeCAD B-Rep (rounded corners, chamfers, snap-fit grooves)"
                if fc_avail
                else "Use FreeCAD B-Rep (not installed)"
            ),
        )
        self.use_freecad_cb.SetValue(fc_avail)
        self.use_freecad_cb.Enable(fc_avail)
        opt_box.Add(self.use_freecad_cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        root.Add(opt_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        feat_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Detected Features (toggle on/off)")
        self.feat_list = wx.CheckListBox(self, size=(-1, 110))
        self.feat_list.Bind(wx.EVT_CHECKLISTBOX, self._on_toggle_feature)
        feat_box.Add(self.feat_list, 1, wx.EXPAND | wx.ALL, 4)
        root.Add(feat_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        fmt_box = wx.StaticBoxSizer(wx.VERTICAL, self, label="Export Formats")
        fmt_row = wx.BoxSizer(wx.HORIZONTAL)
        self.fmt_3mf = wx.CheckBox(self, label=".3mf")
        self.fmt_3mf.SetValue(True)
        self.fmt_stl = wx.CheckBox(self, label=".stl")
        self.fmt_stl.SetValue(True)
        self.fmt_obj = wx.CheckBox(self, label=".obj")
        self.fmt_scad = wx.CheckBox(self, label=".scad")
        self.fmt_scad.SetValue(True)
        step_label = f".step ({self._step_backend})" if self._step_backend else ".step (N/A)"
        self.fmt_step = wx.CheckBox(self, label=step_label)
        self.fmt_step.Enable(self._step_backend is not None)
        self.fmt_step.SetValue(self._step_backend == "freecad")
        for cb in (self.fmt_3mf, self.fmt_stl, self.fmt_obj, self.fmt_scad, self.fmt_step):
            fmt_row.Add(cb, 0, wx.RIGHT, 8)
        fmt_box.Add(fmt_row, 0, wx.ALL, 6)
        root.Add(fmt_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        self.export_btn = wx.Button(self, label="Export Case Files...")
        self.export_btn.Bind(wx.EVT_BUTTON, self._on_export)
        root.Add(self.export_btn, 0, wx.EXPAND | wx.ALL, 6)

        self.SetSizer(root)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _read_params(self) -> CaseParams:
        def _f(ctrl: wx.TextCtrl, default: float) -> float:
            try:
                return max(0.0, float(ctrl.GetValue()))
            except ValueError:
                return default

        lid_map = {0: LidStyle.SNAP_FIT, 1: LidStyle.SCREW_TOGETHER}
        vent_map = {
            0: VentPattern.SLOTS,
            1: VentPattern.ROUND_GRID,
            2: VentPattern.HEX_GRID,
            3: VentPattern.NONE,
        }
        return CaseParams(
            board_w_mm=max(10.0, _f(self.bw_in, 50.0)),
            board_h_mm=max(10.0, _f(self.bh_in, 40.0)),
            wall_mm=max(1.0, _f(self.wall_in, 2.0)),
            clearance_mm=_f(self.clear_in, 0.5),
            floor_mm=max(1.0, _f(self.floor_in, 2.0)),
            lid_thickness_mm=max(1.0, _f(self.lid_t_in, 2.0)),
            standoff_height_mm=_f(self.standoff_in, 4.0),
            inner_height_mm=max(3.0, _f(self.inner_h_in, 10.0)),
            lid_style=lid_map.get(self.lid_choice.GetSelection(), LidStyle.SNAP_FIT),
            vent_pattern=vent_map.get(self.vent_choice.GetSelection(), VentPattern.SLOTS),
            side_vents=self.side_vents_cb.GetValue(),
        )

    def _populate_features(self) -> None:
        self.feat_list.Clear()
        for st in self._standoffs:
            label = (
                f"[Standoff] {st.reference} "
                f"({st.hole_dia_mm:.1f}mm bore @ {st.x_mm:.1f},{st.y_mm:.1f})"
            )
            idx = self.feat_list.Append(label)
            self.feat_list.Check(idx, st.enabled)
        for c in self._cutouts:
            idx = self.feat_list.Append(f"[{c.kind.value}/{c.side}] {c.label}")
            self.feat_list.Check(idx, c.enabled)

    def _on_toggle_feature(self, _event: wx.Event) -> None:
        n_st = len(self._standoffs)
        self._standoffs = [
            Standoff(**{**st.__dict__, "enabled": self.feat_list.IsChecked(i)})
            for i, st in enumerate(self._standoffs)
        ]
        self._cutouts = [
            CaseCutout(**{**c.__dict__, "enabled": self.feat_list.IsChecked(n_st + i)})
            for i, c in enumerate(self._cutouts)
        ]
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        self.preview.update_scene(self._read_params(), self._standoffs, self._cutouts)

    def _on_scan(self, _event: wx.Event) -> None:
        adapter = self._get_adapter()
        try:
            fps = adapter.get_footprints_3d_info(selected_only=False)
            edge_bbox, silk_items = adapter.get_board_edge_and_silkscreen()
        except Exception as exc:
            self._set_status(str(exc))
            wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
            return

        bw, bh, standoffs, cutouts = auto_detect_case_features(fps, edge_bbox, silk_items)
        self.bw_in.ChangeValue(f"{bw:.2f}")
        self.bh_in.ChangeValue(f"{bh:.2f}")
        self._standoffs = standoffs
        self._cutouts = cutouts
        self._populate_features()
        self._refresh_preview()
        self._set_status(
            f"Scanned PCB ({bw:.1f}×{bh:.1f} mm): {len(standoffs)} standoff(s), "
            f"{len(cutouts)} cutout/window candidate(s)."
        )

    def _on_export(self, _event: wx.Event) -> None:
        if not any(
            (
                self.fmt_3mf.GetValue(),
                self.fmt_stl.GetValue(),
                self.fmt_obj.GetValue(),
                self.fmt_scad.GetValue(),
                self.fmt_step.GetValue(),
            )
        ):
            self._set_status("Select at least one export format.")
            return

        with wx.DirDialog(self, "Choose folder for exported PCB case files") as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            out_dir = Path(dlg.GetPath())

        params = self._read_params()
        written: list[str] = []
        used_freecad_stl = False

        if self.use_freecad_cb.GetValue() and (
            self.fmt_step.GetValue() or self.fmt_stl.GetValue()
        ):
            self._set_status("Generating filleted B-Rep case via FreeCAD...")
            try:
                fc_files = export_case_via_freecad(
                    params,
                    self._standoffs,
                    self._cutouts,
                    out_dir,
                    export_step=self.fmt_step.GetValue(),
                    export_stl=self.fmt_stl.GetValue(),
                )
                written.extend(fc_files)
                used_freecad_stl = self.fmt_stl.GetValue()
            except Exception as exc:
                wx.MessageBox(
                    f"FreeCAD export failed; falling back to built-in mesh.\n\n{exc}",
                    "KiCad Toolkit",
                    style=wx.ICON_WARNING,
                    parent=self,
                )

        bottom_part, lid_part = build_case_meshes(params, self._standoffs, self._cutouts)

        if self.fmt_3mf.GetValue():
            p = export_3mf(out_dir / "pcb_case_assembly.3mf", [bottom_part, lid_part])
            written.append(p.name)
        if self.fmt_stl.GetValue() and not used_freecad_stl:
            p1 = export_binary_stl(out_dir / "pcb_case_bottom.stl", bottom_part[1], bottom_part[2])
            p2 = export_binary_stl(out_dir / "pcb_case_lid.stl", lid_part[1], lid_part[2])
            written.extend((p1.name, p2.name))
        if self.fmt_obj.GetValue():
            p = export_obj(out_dir / "pcb_case_assembly.obj", [bottom_part, lid_part])
            written.append(p.name)
        if self.fmt_scad.GetValue():
            scad_path = out_dir / "pcb_case.scad"
            scad_path.write_text(
                generate_openscad_script(params, self._standoffs, self._cutouts),
                encoding="utf-8",
            )
            written.append(scad_path.name)

        self._set_status(f"Exported {len(written)} file(s) to {out_dir}: {', '.join(written)}")
