"""Programmatic 16x16 theme-aware button icons for KiCad Toolkit.

Drawn directly with wx.MemoryDC so there are zero external asset files to bundle,
and colors automatically adapt to light and dark OS themes.
"""

from __future__ import annotations

import wx


def _accent_colour(fg: wx.Colour) -> wx.Colour:
    """Return a high-contrast blue accent suitable for light or dark themes."""
    lum = 0.299 * fg.Red() + 0.587 * fg.Green() + 0.114 * fg.Blue()
    if lum > 140:
        # Dark theme (bright foreground text)
        return wx.Colour(96, 165, 250)
    # Light theme (dark foreground text)
    return wx.Colour(26, 115, 232)


def _new_canvas(size: int = 16) -> tuple[wx.Bitmap, wx.MemoryDC, wx.Colour, wx.Colour]:
    bmp = wx.Bitmap(size, size, 32)
    dc = wx.MemoryDC(bmp)
    dc.SetBackground(wx.Brush(wx.Colour(0, 0, 0, 0), wx.BRUSHSTYLE_TRANSPARENT))
    dc.Clear()
    fg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNTEXT)
    accent = _accent_colour(fg)
    return bmp, dc, fg, accent


def make_icon(kind: str, size: int = 16) -> wx.Bitmap:
    """Create a 16x16 `wx.Bitmap` for the requested tool action `kind`."""
    bmp, dc, fg, accent = _new_canvas(size)
    fg_pen = wx.Pen(fg, 1)
    fg_brush = wx.Brush(fg)
    accent_pen = wx.Pen(accent, 1)
    accent_brush = wx.Brush(accent)
    no_brush = wx.TRANSPARENT_BRUSH

    if kind == "align_h":
        # Horizontal centerline + 2 boxes sitting on it
        dc.SetPen(accent_pen)
        dc.DrawLine(1, 8, 15, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(3, 4, 4, 8)
        dc.DrawRectangle(9, 6, 4, 4)
    elif kind == "align_v":
        # Vertical centerline + 2 boxes sitting on it
        dc.SetPen(accent_pen)
        dc.DrawLine(8, 1, 8, 15)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(4, 3, 8, 4)
        dc.DrawRectangle(6, 9, 4, 4)
    elif kind == "space_h":
        # 3 vertical bars evenly spaced with horizontal arrows/ticks
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 4, 2, 8)
        dc.DrawRectangle(7, 4, 2, 8)
        dc.DrawRectangle(12, 4, 2, 8)
        dc.SetPen(accent_pen)
        dc.DrawLine(4, 8, 7, 8)
        dc.DrawLine(9, 8, 12, 8)
    elif kind == "space_v":
        # 3 horizontal bars evenly spaced with vertical connectors
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(4, 2, 8, 2)
        dc.DrawRectangle(4, 7, 8, 2)
        dc.DrawRectangle(4, 12, 8, 2)
        dc.SetPen(accent_pen)
        dc.DrawLine(8, 4, 8, 7)
        dc.DrawLine(8, 9, 8, 12)
    elif kind == "both_h":
        # Align row + even horizontal spacing
        dc.SetPen(accent_pen)
        dc.DrawLine(1, 8, 15, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 5, 3, 6)
        dc.DrawRectangle(7, 6, 2, 4)
        dc.DrawRectangle(11, 5, 3, 6)
    elif kind == "both_v":
        # Align col + even vertical spacing
        dc.SetPen(accent_pen)
        dc.DrawLine(8, 1, 8, 15)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(5, 2, 6, 3)
        dc.DrawRectangle(6, 7, 4, 2)
        dc.DrawRectangle(5, 11, 6, 3)
    elif kind == "pair_align_h":
        # Two columns aligned horizontally in pairs
        dc.SetPen(accent_pen)
        dc.DrawLine(1, 4, 15, 4)
        dc.DrawLine(1, 12, 15, 12)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 2, 4, 4)
        dc.DrawRectangle(2, 10, 4, 4)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(10, 3, 4, 2)
        dc.DrawRectangle(10, 11, 4, 2)
    elif kind == "pair_align_v":
        # Two rows aligned vertically in pairs
        dc.SetPen(accent_pen)
        dc.DrawLine(4, 1, 4, 15)
        dc.DrawLine(12, 1, 12, 15)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 2, 4, 4)
        dc.DrawRectangle(10, 2, 4, 4)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(3, 10, 2, 4)
        dc.DrawRectangle(11, 10, 2, 4)
    elif kind == "pair_space_h":
        # Two rows spaced horizontally as rigid pairs
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 3, 3, 3)
        dc.DrawRectangle(11, 3, 3, 3)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(2, 10, 3, 3)
        dc.DrawRectangle(11, 10, 3, 3)
        dc.SetPen(accent_pen)
        dc.DrawLine(6, 8, 10, 8)
        dc.DrawLine(6, 6, 6, 10)
        dc.DrawLine(10, 6, 10, 10)
    elif kind == "pair_space_v":
        # Two columns spaced vertically as rigid pairs
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(3, 2, 3, 3)
        dc.DrawRectangle(3, 11, 3, 3)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(10, 2, 3, 3)
        dc.DrawRectangle(10, 11, 3, 3)
        dc.SetPen(accent_pen)
        dc.DrawLine(8, 6, 8, 10)
        dc.DrawLine(6, 6, 10, 6)
        dc.DrawLine(6, 10, 10, 10)
    elif kind == "rot_cw":
        dc.SetPen(wx.Pen(accent, 2))
        dc.SetBrush(no_brush)
        dc.DrawArc(12, 8, 8, 3, 8, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawPolygon([wx.Point(14, 9), wx.Point(10, 7), wx.Point(11, 12)])
    elif kind == "rot_ccw":
        dc.SetPen(wx.Pen(accent, 2))
        dc.SetBrush(no_brush)
        dc.DrawArc(8, 3, 4, 8, 8, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawPolygon([wx.Point(2, 9), wx.Point(6, 7), wx.Point(5, 12)])
    elif kind == "rot_180":
        dc.SetPen(wx.Pen(accent, 2))
        dc.SetBrush(no_brush)
        dc.DrawEllipse(3, 3, 10, 10)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(6, 6, 4, 4)

    dc.SelectObject(wx.NullBitmap)
    return bmp


def attach_icon(button: wx.Button, kind: str) -> None:
    """Attach a programmatic icon to a `wx.Button` safely."""
    bmp = make_icon(kind)
    button.SetBitmap(bmp)
    button.SetBitmapMargins(4, 0)
