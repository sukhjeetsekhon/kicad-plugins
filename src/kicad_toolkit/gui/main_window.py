"""Main always-on-top floating palette window for KiCad Toolkit."""

from __future__ import annotations

import sys

import wx

from .. import __version__
from ..core.adapters import EditorAdapter, PcbIpcAdapter, SchematicAdapterStub
from ..core.settings import ToolkitSettings, load_settings, save_settings
from .align_panel import AlignDistributePanel
from .by_sch_panel import BySchPanel
from .case_panel import CasePanel
from .circular_panel import CircularPanel
from .finder_panel import FinderPanel
from .grid_panel import GridPanel
from .header_labels_panel import HeaderLabelsPanel
from .jlc_cost_panel import JlcCostPanel
from .matrix_panel import MatrixPanel
from .models_3d_panel import Models3DPanel
from .refdes_tidy_panel import RefDesTidyPanel
from .rotate_panel import RotateInPlacePanel
from .seq_labels_panel import SeqLabelsPanel
from .stats_panel import StatsPanel

# KiCad 9/10 reports "F.Silkscreen" / "B.Silkscreen" (include legacy "F.SilkS" / "B.SilkS" too).
_CLEAN_VIEW_LAYERS = (
    "F.Silkscreen",
    "B.Silkscreen",
    "F.SilkS",
    "B.SilkS",
    "F.Fab",
    "B.Fab",
)


class KiCadToolkitFrame(wx.Frame):
    """Extensible tabbed floating tool palette."""

    def __init__(self, parent: wx.Window | None = None) -> None:
        super().__init__(
            parent,
            title=f"KiCad Toolkit v{__version__}",
            style=wx.DEFAULT_FRAME_STYLE | wx.STAY_ON_TOP,
            size=(460, 620),
        )
        self.SetMinSize((380, 320))
        self._adapters: list[EditorAdapter] = [
            PcbIpcAdapter(),
            SchematicAdapterStub(),
        ]
        # Tracks which Clean View layers were originally visible before hiding.
        self._hidden_layers_backup: list[str] | None = None
        self._clean_view_adapter: EditorAdapter | None = None
        self._settings = load_settings()
        self._build_ui()
        self._apply_settings(self._settings)
        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.CentreOnScreen()

    def _get_active_adapter(self) -> EditorAdapter:
        idx = self.editor_choice.GetSelection()
        if idx < 0 or idx >= len(self._adapters):
            return self._adapters[0]
        return self._adapters[idx]

    def _set_status(self, message: str) -> None:
        self.SetStatusText(message)

    def _build_ui(self) -> None:
        panel = wx.Panel(self)
        root = wx.BoxSizer(wx.VERTICAL)

        # Header row: Editor selector + Stay on top toggle
        header = wx.BoxSizer(wx.HORIZONTAL)
        header.Add(wx.StaticText(panel, label="Target:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.editor_choice = wx.Choice(panel, choices=[a.name for a in self._adapters])
        self.editor_choice.SetSelection(0)
        header.Add(self.editor_choice, 1, wx.RIGHT, 8)

        self.pin_checkbox = wx.CheckBox(panel, label="On top")
        self.pin_checkbox.SetValue(True)
        self.pin_checkbox.Bind(wx.EVT_CHECKBOX, self._on_toggle_on_top)
        header.Add(self.pin_checkbox, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.clean_view_cb = wx.CheckBox(panel, label="Clean View")
        self.clean_view_cb.SetToolTip(
            "Temporarily hide F/B.SilkS and F/B.Fab while aligning (restores on uncheck or close)"
        )
        self.clean_view_cb.Bind(wx.EVT_CHECKBOX, self._on_toggle_clean_view)
        header.Add(self.clean_view_cb, 0, wx.ALIGN_CENTER_VERTICAL)

        root.Add(header, 0, wx.EXPAND | wx.ALL, 8)

        # Notebook tabs — add new tools as additional tabs here!
        self.notebook = wx.Notebook(panel)
        self.align_panel = AlignDistributePanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.rotate_panel = RotateInPlacePanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.labels_panel = HeaderLabelsPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.seq_labels_panel = SeqLabelsPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.jlc_cost_panel = JlcCostPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.refdes_panel = RefDesTidyPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.circular_panel = CircularPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.matrix_panel = MatrixPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.stats_panel = StatsPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.finder_panel = FinderPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.grid_panel = GridPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.by_sch_panel = BySchPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.models_3d_panel = Models3DPanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.case_panel = CasePanel(
            self.notebook,
            get_adapter=self._get_active_adapter,
            set_status=self._set_status,
        )
        self.notebook.AddPage(self.align_panel, "Align && Space")
        self.notebook.AddPage(self.rotate_panel, "Rotate In-Place")
        self.notebook.AddPage(self.labels_panel, "Pin Labels")
        self.notebook.AddPage(self.seq_labels_panel, "Seq Labels")
        self.notebook.AddPage(self.jlc_cost_panel, "JLC Cost")
        self.notebook.AddPage(self.refdes_panel, "RefDes Tidy")
        self.notebook.AddPage(self.circular_panel, "Circular")
        self.notebook.AddPage(self.matrix_panel, "Matrix")
        self.notebook.AddPage(self.stats_panel, "Stats")
        self.notebook.AddPage(self.finder_panel, "Finder")
        self.notebook.AddPage(self.grid_panel, "Grid")
        self.notebook.AddPage(self.by_sch_panel, "By Sch")
        self.notebook.AddPage(self.models_3d_panel, "3D Models")
        self.notebook.AddPage(self.case_panel, "Case")

        root.Add(self.notebook, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        panel.SetSizer(root)

        self.CreateStatusBar()
        self.SetStatusText("Ready. Select footprints in KiCad PCB Editor.")

    def _on_toggle_on_top(self, _event: wx.Event) -> None:
        style = self.GetWindowStyleFlag()
        if self.pin_checkbox.GetValue():
            style |= wx.STAY_ON_TOP
        else:
            style &= ~wx.STAY_ON_TOP
        self.SetWindowStyleFlag(style)
        self.Refresh()

    def _restore_clean_view(self, *, silent: bool = False) -> None:
        if self._hidden_layers_backup is None or self._clean_view_adapter is None:
            return
        adapter = self._clean_view_adapter
        to_restore = list(self._hidden_layers_backup)
        try:
            current = adapter.get_visible_layers()
            merged = list(dict.fromkeys([*current, *to_restore]))
            adapter.set_visible_layers(merged)
            if not silent:
                self._set_status(
                    f"Clean View off: restored {len(to_restore)} layer(s)."
                )
        except Exception as exc:
            if not silent:
                self._set_status(f"Could not restore layers: {exc}")
                wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
        finally:
            self._hidden_layers_backup = None
            self._clean_view_adapter = None

    def _on_toggle_clean_view(self, _event: wx.Event) -> None:
        if self.clean_view_cb.GetValue():
            adapter = self._get_active_adapter()
            try:
                visible = adapter.get_visible_layers()
                hidden = [name for name in _CLEAN_VIEW_LAYERS if name in visible]
                remaining = [name for name in visible if name not in _CLEAN_VIEW_LAYERS]
                adapter.set_visible_layers(remaining)
                self._hidden_layers_backup = hidden
                self._clean_view_adapter = adapter
                self._set_status(
                    f"Clean View on: hid {len(hidden)} layer(s) (Silkscreen / Fab)."
                )
            except Exception as exc:
                self.clean_view_cb.SetValue(False)
                self._set_status(str(exc))
                wx.MessageBox(str(exc), "KiCad Toolkit", style=wx.ICON_WARNING, parent=self)
        else:
            self._restore_clean_view()

    def _apply_settings(self, s: ToolkitSettings) -> None:
        self.pin_checkbox.SetValue(s.on_top)
        style = self.GetWindowStyleFlag()
        style = (style | wx.STAY_ON_TOP) if s.on_top else (style & ~wx.STAY_ON_TOP)
        self.SetWindowStyleFlag(style)
        self.align_panel.spacing_input.SetValue(s.align_gap)
        self.align_panel.pair_spacing_input.SetValue(s.align_pair_gap)
        self.align_panel.unit_choice.SetSelection(max(0, min(2, s.align_unit_idx)))
        self.labels_panel.offset_input.SetValue(s.label_offset)
        self.labels_panel.height_input.SetValue(s.label_height)
        self.labels_panel.thick_input.SetValue(s.label_thickness)
        self.jlc_cost_panel.boards_input.SetValue(s.jlc_boards)
        self.jlc_cost_panel.ext_fee_input.SetValue(s.jlc_ext_fee)
        self.jlc_cost_panel.setup_fee_input.SetValue(s.jlc_setup_fee)
        self.jlc_cost_panel.stencil_fee_input.SetValue(s.jlc_stencil_fee)
        self.jlc_cost_panel.nitrogen_fee_input.SetValue(s.jlc_nitrogen_fee)
        self.refdes_panel.offset_input.SetValue(s.refdes_offset)
        self.refdes_panel.height_input.SetValue(s.refdes_height)
        self.refdes_panel.thick_input.SetValue(s.refdes_thickness)
        self.stats_panel.inset_x_input.SetValue(s.hole_inset_x)
        self.stats_panel.inset_y_input.SetValue(s.hole_inset_y)
        self.grid_panel.grid_input.SetValue(s.grid_size)
        self.grid_panel.unit_choice.SetSelection(max(0, min(2, s.grid_unit_idx)))
        self.align_panel.snap_grid_input.SetValue(s.grid_size)
        self.align_panel.snap_grid_cb.SetValue(s.align_snap_grid)
        self.by_sch_panel.scale_input.SetValue(s.sch_scale)

    def _collect_settings(self) -> ToolkitSettings:
        return ToolkitSettings(
            on_top=self.pin_checkbox.GetValue(),
            align_gap=self.align_panel.spacing_input.GetValue(),
            align_pair_gap=self.align_panel.pair_spacing_input.GetValue(),
            align_unit_idx=self.align_panel.unit_choice.GetSelection(),
            label_offset=self.labels_panel.offset_input.GetValue(),
            label_height=self.labels_panel.height_input.GetValue(),
            label_thickness=self.labels_panel.thick_input.GetValue(),
            jlc_boards=self.jlc_cost_panel.boards_input.GetValue(),
            jlc_ext_fee=self.jlc_cost_panel.ext_fee_input.GetValue(),
            jlc_setup_fee=self.jlc_cost_panel.setup_fee_input.GetValue(),
            jlc_stencil_fee=self.jlc_cost_panel.stencil_fee_input.GetValue(),
            jlc_nitrogen_fee=self.jlc_cost_panel.nitrogen_fee_input.GetValue(),
            refdes_offset=self.refdes_panel.offset_input.GetValue(),
            refdes_height=self.refdes_panel.height_input.GetValue(),
            refdes_thickness=self.refdes_panel.thick_input.GetValue(),
            hole_inset_x=self.stats_panel.inset_x_input.GetValue(),
            hole_inset_y=self.stats_panel.inset_y_input.GetValue(),
            grid_size=self.grid_panel.grid_input.GetValue(),
            grid_unit_idx=self.grid_panel.unit_choice.GetSelection(),
            align_snap_grid=self.align_panel.snap_grid_cb.GetValue(),
            sch_scale=self.by_sch_panel.scale_input.GetValue(),
        )

    def _on_close(self, event: wx.CloseEvent) -> None:
        save_settings(self._collect_settings())
        self._restore_clean_view(silent=True)
        event.Skip()


_SW_RESTORE = 9
_SW_SHOW = 5
_TITLE_PREFIX = "KiCad Toolkit v"


def _bring_existing_to_front() -> bool:
    """If a KiCad Toolkit window is already open on Windows, show and focus it."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        u32 = ctypes.windll.user32
        found: list[int] = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def _enum_cb(hwnd: int, _lparam: int) -> bool:
            length = u32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            u32.GetWindowTextW(hwnd, buf, length + 1)
            if buf.value.startswith(_TITLE_PREFIX):
                # Skip hung/unresponsive windows so we don't block on them.
                res = wintypes.DWORD()
                alive = u32.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 300, ctypes.byref(res))
                if alive:
                    found.append(hwnd)
                    return False
            return True

        u32.EnumWindows(_enum_cb, 0)
        if not found:
            return False
        hwnd = found[0]
        if u32.IsIconic(hwnd):
            u32.ShowWindowAsync(hwnd, _SW_RESTORE)
        else:
            u32.ShowWindowAsync(hwnd, _SW_SHOW)
        u32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def _force_show_window(frame: wx.Frame) -> None:
    """Ensure the frame becomes visible even when launched with Win32 SW_HIDE."""
    frame.Show(True)
    if sys.platform == "win32":
        try:
            import ctypes

            u32 = ctypes.windll.user32
            hwnd = frame.GetHandle()
            # Win32 ignores nCmdShow on the very first ShowWindow call when started
            # with STARTUPINFO.wShowWindow = SW_HIDE (which KiCad sets for pythonw.exe).
            # Calling ShowWindow a second time overrides SW_HIDE reliably.
            u32.ShowWindow(hwnd, _SW_SHOW)
            u32.SetForegroundWindow(hwnd)
        except Exception:
            pass
    frame.Raise()
    frame.SetFocus()


def run_gui() -> None:
    """Start the wxPython event loop for KiCad Toolkit."""
    if _bring_existing_to_front():
        return
    app = wx.App(False)
    # Suppress wxWidgets stderr warnings (e.g. wxStaticBoxSizer parent notices).
    # KiCad spawns pythonw.exe with an unread 4 KB stderr pipe; exceeding it deadlocks
    # the plugin UI thread before frame.Show() is ever reached.
    wx.Log.EnableLogging(False)
    _log_null = wx.LogNull()  # noqa: F841
    frame = KiCadToolkitFrame()
    _force_show_window(frame)
    app.MainLoop()
