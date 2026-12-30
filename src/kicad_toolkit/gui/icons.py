"""Programmatic 16x16 high-contrast button icons for KiCad Toolkit.

Uses an explicit crisp white badge background (avoiding the wxMSW black-box bug
when clearing 32-bit bitmaps with wx.BRUSHSTYLE_TRANSPARENT) with dark slate
shapes and bright blue alignment/spacing guides so every icon reads clearly on
both light and dark themes.
"""

from __future__ import annotations

import wx

_BG = wx.Colour(255, 255, 255)
_BORDER = wx.Colour(203, 213, 225)
_FG = wx.Colour(30, 41, 59)  # dark slate
_ACCENT = wx.Colour(29, 78, 216)  # crisp blue


def _new_canvas(size: int = 16) -> tuple[wx.Bitmap, wx.MemoryDC]:
    bmp = wx.Bitmap(size, size, 24)
    dc = wx.MemoryDC(bmp)
    dc.SetBackground(wx.Brush(_BG))
    dc.Clear()
    # Subtle light border so the white badge separates cleanly on light buttons too.
    dc.SetPen(wx.Pen(_BORDER, 1))
    dc.SetBrush(wx.TRANSPARENT_BRUSH)
    dc.DrawRectangle(0, 0, size, size)
    return bmp, dc


def make_icon(kind: str, size: int = 16) -> wx.Bitmap:
    """Create a 16x16 high-contrast `wx.Bitmap` for the requested action `kind`."""
    bmp, dc = _new_canvas(size)
    fg_pen = wx.Pen(_FG, 1)
    fg_brush = wx.Brush(_FG)
    accent_pen = wx.Pen(_ACCENT, 1)
    accent_brush = wx.Brush(_ACCENT)
    accent_thick = wx.Pen(_ACCENT, 2)
    no_brush = wx.TRANSPARENT_BRUSH

    if kind == "align_h":
        # Horizontal centerline + 2 boxes centered on it
        dc.SetPen(accent_thick)
        dc.DrawLine(1, 8, 14, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(3, 3, 4, 10)
        dc.DrawRectangle(9, 5, 4, 6)
    elif kind == "align_v":
        # Vertical centerline + 2 boxes centered on it
        dc.SetPen(accent_thick)
        dc.DrawLine(8, 1, 8, 14)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(3, 3, 10, 4)
        dc.DrawRectangle(5, 9, 6, 4)
    elif kind == "space_h":
        # 3 vertical bars evenly spaced with blue gap line
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 3, 2, 10)
        dc.DrawRectangle(7, 3, 2, 10)
        dc.DrawRectangle(12, 3, 2, 10)
        dc.SetPen(accent_pen)
        dc.DrawLine(4, 8, 7, 8)
        dc.DrawLine(9, 8, 12, 8)
    elif kind == "space_v":
        # 3 horizontal bars evenly spaced with blue gap line
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(3, 2, 10, 2)
        dc.DrawRectangle(3, 7, 10, 2)
        dc.DrawRectangle(3, 12, 10, 2)
        dc.SetPen(accent_pen)
        dc.DrawLine(8, 4, 8, 7)
        dc.DrawLine(8, 9, 8, 12)
    elif kind == "both_h":
        # Align row + evenly spaced boxes
        dc.SetPen(accent_thick)
        dc.DrawLine(1, 8, 14, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 4, 3, 8)
        dc.DrawRectangle(7, 6, 2, 4)
        dc.DrawRectangle(11, 4, 3, 8)
    elif kind == "both_v":
        # Align col + evenly spaced boxes
        dc.SetPen(accent_thick)
        dc.DrawLine(8, 1, 8, 14)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(4, 2, 8, 3)
        dc.DrawRectangle(6, 7, 4, 2)
        dc.DrawRectangle(4, 11, 8, 3)
    elif kind == "pair_align_h":
        # Two columns aligned horizontally in pairs
        dc.SetPen(accent_pen)
        dc.DrawLine(1, 4, 14, 4)
        dc.DrawLine(1, 11, 14, 11)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 2, 4, 4)
        dc.DrawRectangle(2, 9, 4, 4)
        dc.SetBrush(accent_brush)
        dc.SetPen(accent_pen)
        dc.DrawRectangle(10, 2, 4, 4)
        dc.DrawRectangle(10, 9, 4, 4)
    elif kind == "pair_align_v":
        # Two rows aligned vertically in pairs
        dc.SetPen(accent_pen)
        dc.DrawLine(4, 1, 4, 14)
        dc.DrawLine(11, 1, 11, 14)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 2, 4, 4)
        dc.DrawRectangle(9, 2, 4, 4)
        dc.SetBrush(accent_brush)
        dc.SetPen(accent_pen)
        dc.DrawRectangle(2, 10, 4, 4)
        dc.DrawRectangle(9, 10, 4, 4)
    elif kind == "pair_space_h":
        # Two rows spaced horizontally as rigid pairs
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 2, 3, 4)
        dc.DrawRectangle(11, 2, 3, 4)
        dc.SetBrush(accent_brush)
        dc.SetPen(accent_pen)
        dc.DrawRectangle(2, 10, 3, 4)
        dc.DrawRectangle(11, 10, 3, 4)
        dc.DrawLine(5, 8, 10, 8)
        dc.DrawLine(6, 6, 6, 10)
        dc.DrawLine(10, 6, 10, 10)
    elif kind == "pair_space_v":
        # Two columns spaced vertically as rigid pairs
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 2, 4, 3)
        dc.DrawRectangle(2, 11, 4, 3)
        dc.SetBrush(accent_brush)
        dc.SetPen(accent_pen)
        dc.DrawRectangle(10, 2, 4, 3)
        dc.DrawRectangle(10, 11, 4, 3)
        dc.DrawLine(8, 5, 8, 10)
        dc.DrawLine(6, 6, 10, 6)
        dc.DrawLine(6, 10, 10, 10)
    elif kind == "auto_cols":
        # Two neat aligned columns evenly spaced vertically with horizontal pairing lines
        dc.SetPen(accent_pen)
        dc.DrawLine(2, 4, 13, 4)
        dc.DrawLine(2, 8, 13, 8)
        dc.DrawLine(2, 12, 13, 12)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(3, 3, 3, 2)
        dc.DrawRectangle(3, 7, 3, 2)
        dc.DrawRectangle(3, 11, 3, 2)
        dc.SetPen(accent_pen)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(10, 3, 3, 2)
        dc.DrawRectangle(10, 7, 3, 2)
        dc.DrawRectangle(10, 11, 3, 2)
    elif kind == "auto_rows":
        # Two neat aligned rows evenly spaced horizontally with vertical pairing lines
        dc.SetPen(accent_pen)
        dc.DrawLine(4, 2, 4, 13)
        dc.DrawLine(8, 2, 8, 13)
        dc.DrawLine(12, 2, 12, 13)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(3, 3, 2, 3)
        dc.DrawRectangle(7, 3, 2, 3)
        dc.DrawRectangle(11, 3, 2, 3)
        dc.SetPen(accent_pen)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(3, 10, 2, 3)
        dc.DrawRectangle(7, 10, 2, 3)
        dc.DrawRectangle(11, 10, 2, 3)
    elif kind == "swap":
        # Two opposing horizontal swap arrows
        dc.SetPen(accent_thick)
        dc.DrawLine(3, 5, 13, 5)
        dc.DrawLine(3, 11, 13, 11)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawPolygon([wx.Point(14, 5), wx.Point(10, 2), wx.Point(10, 8)])
        dc.DrawPolygon([wx.Point(2, 11), wx.Point(6, 8), wx.Point(6, 14)])
    elif kind == "rev_h":
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(2, 5, 3, 6)
        dc.SetPen(accent_pen)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(11, 5, 3, 6)
        dc.SetPen(accent_thick)
        dc.DrawLine(5, 8, 11, 8)
    elif kind == "rev_v":
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(5, 2, 6, 3)
        dc.SetPen(accent_pen)
        dc.SetBrush(accent_brush)
        dc.DrawRectangle(5, 11, 6, 3)
        dc.SetPen(accent_thick)
        dc.DrawLine(8, 5, 8, 11)
    elif kind == "mirror_h":
        dc.SetPen(accent_thick)
        dc.DrawLine(8, 1, 8, 14)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawPolygon([wx.Point(6, 3), wx.Point(2, 12), wx.Point(6, 12)])
        dc.SetPen(accent_pen)
        dc.SetBrush(accent_brush)
        dc.DrawPolygon([wx.Point(10, 3), wx.Point(14, 12), wx.Point(10, 12)])
    elif kind == "mirror_v":
        dc.SetPen(accent_thick)
        dc.DrawLine(1, 8, 14, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawPolygon([wx.Point(3, 6), wx.Point(12, 2), wx.Point(12, 6)])
        dc.SetPen(accent_pen)
        dc.SetBrush(accent_brush)
        dc.DrawPolygon([wx.Point(3, 10), wx.Point(12, 14), wx.Point(12, 10)])
    elif kind == "rot_cw":
        dc.SetPen(accent_thick)
        dc.SetBrush(no_brush)
        dc.DrawArc(12, 9, 7, 3, 8, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawPolygon([wx.Point(13, 11), wx.Point(9, 8), wx.Point(14, 7)])
    elif kind == "rot_ccw":
        dc.SetPen(accent_thick)
        dc.SetBrush(no_brush)
        dc.DrawArc(9, 3, 4, 9, 8, 8)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawPolygon([wx.Point(3, 11), wx.Point(7, 8), wx.Point(2, 7)])
    elif kind == "rot_180":
        dc.SetPen(accent_thick)
        dc.SetBrush(no_brush)
        dc.DrawEllipse(3, 3, 10, 10)
        dc.SetPen(fg_pen)
        dc.SetBrush(fg_brush)
        dc.DrawRectangle(6, 6, 4, 4)

    dc.SelectObject(wx.NullBitmap)
    return bmp


def attach_icon(button: wx.Button, kind: str) -> None:
    """Attach a crisp 16x16 icon to a `wx.Button`."""
    bmp = make_icon(kind)
    button.SetBitmap(bmp)
    button.SetBitmapMargins(4, 0)
