"""Main always-on-top floating palette window for KiCad Toolkit."""

from __future__ import annotations

import wx

from .. import __version__
from ..core.adapters import EditorAdapter, PcbIpcAdapter, SchematicAdapterStub
from .align_panel import AlignDistributePanel
from .header_labels_panel import HeaderLabelsPanel
from .rotate_panel import RotateInPlacePanel


class KiCadToolkitFrame(wx.Frame):
    """Extensible tabbed floating tool palette."""

    def __init__(self, parent: wx.Window | None = None) -> None:
        super().__init__(
            parent,
            title=f"KiCad Toolkit v{__version__}",
            style=wx.DEFAULT_FRAME_STYLE | wx.STAY_ON_TOP,
            size=(400, 520),
        )
        self.SetMinSize((360, 440))
        self._adapters: list[EditorAdapter] = [
            PcbIpcAdapter(),
            SchematicAdapterStub(),
        ]
        self._build_ui()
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
        header.Add(self.pin_checkbox, 0, wx.ALIGN_CENTER_VERTICAL)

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
        self.notebook.AddPage(self.align_panel, "Align && Space")
        self.notebook.AddPage(self.rotate_panel, "Rotate In-Place")
        self.notebook.AddPage(self.labels_panel, "Pin Labels")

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


def run_gui() -> None:
    """Start the wxPython event loop for KiCad Toolkit."""
    app = wx.App(False)
    frame = KiCadToolkitFrame()
    frame.Show()
    app.MainLoop()
