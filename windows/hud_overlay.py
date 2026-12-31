"""Minimal floating non-activating pill HUD for Windows (bottom center of active monitor)."""

from __future__ import annotations

import ctypes
import random
import sys
import tkinter as tk
import tkinter.font as tkfont

from paths import is_rtl_text

_CHROMA = "#010203"
_PILL_BG = "#14181F"
_PILL_BORDER = "#333C49"
_BADGE_BG = "#28313E"
_BADGE_FG = "#E5EBF3"
_TEXT_FG = "#FFFFFF"
_TEXT_MUTED = "#D5DCE6"

_DOT_COLORS = {
    "red": "#EF4444",
    "orange": "#F59E0B",
    "green": "#22C55E",
    "blue": "#3B82F6",
}


if sys.platform == "win32":
    from ctypes import wintypes

    class _POINT(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

    class _RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG),
            ("top", wintypes.LONG),
            ("right", wintypes.LONG),
            ("bottom", wintypes.LONG),
        ]

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", _RECT),
            ("rcWork", _RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    _USER32 = ctypes.WinDLL("user32", use_last_error=True)
    _USER32.GetCursorPos.argtypes = [ctypes.POINTER(_POINT)]
    _USER32.GetCursorPos.restype = wintypes.BOOL
    _USER32.MonitorFromPoint.argtypes = [_POINT, wintypes.DWORD]
    _USER32.MonitorFromPoint.restype = wintypes.HANDLE
    _USER32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MONITORINFO)]
    _USER32.GetMonitorInfoW.restype = wintypes.BOOL
    _USER32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    _USER32.GetAncestor.restype = wintypes.HWND
    _USER32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    _USER32.SetWindowPos.restype = wintypes.BOOL
    _GET_WINDOW_LONG = getattr(_USER32, "GetWindowLongPtrW", _USER32.GetWindowLongW)
    _SET_WINDOW_LONG = getattr(_USER32, "SetWindowLongPtrW", _USER32.SetWindowLongW)
    _GET_WINDOW_LONG.argtypes = [wintypes.HWND, ctypes.c_int]
    _GET_WINDOW_LONG.restype = ctypes.c_ssize_t
    _SET_WINDOW_LONG.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _SET_WINDOW_LONG.restype = ctypes.c_ssize_t
    _HWND_TOPMOST = wintypes.HWND(-1)
else:
    _USER32 = None


def _active_monitor_work_area() -> tuple[int, int, int, int] | None:
    """Return (left, top, right, bottom) work area of the monitor containing the mouse."""
    if sys.platform != "win32" or _USER32 is None:
        return None
    pt = _POINT()
    if not _USER32.GetCursorPos(ctypes.byref(pt)):
        return None
    MONITOR_DEFAULTTONEAREST = 2
    hmon = _USER32.MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST)
    if not hmon:
        return None
    mi = _MONITORINFO()
    mi.cbSize = ctypes.sizeof(_MONITORINFO)
    if not _USER32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        return None
    r = mi.rcWork
    return int(r.left), int(r.top), int(r.right), int(r.bottom)


def _apply_noactivate_clickthrough(win: tk.Toplevel) -> None:
    """Make the Tk HUD window non-activating, click-through, topmost, and hidden from Alt+Tab."""
    if sys.platform != "win32" or _USER32 is None:
        return
    try:
        win.update_idletasks()
        GA_ROOT = 2
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_TOPMOST = 0x00000008
        WS_EX_NOACTIVATE = 0x08000000
        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_NOACTIVATE = 0x0010
        SWP_FRAMECHANGED = 0x0020

        raw_hwnd = win.winfo_id()
        hwnd = _USER32.GetAncestor(raw_hwnd, GA_ROOT) or raw_hwnd
        style = _GET_WINDOW_LONG(hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_NOACTIVATE
        _SET_WINDOW_LONG(hwnd, GWL_EXSTYLE, style)
        _USER32.SetWindowPos(
            hwnd,
            _HWND_TOPMOST,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )
    except Exception:
        pass


def _rounded_rect(canvas: tk.Canvas, x1, y1, x2, y2, r, **kwargs) -> int:
    pts = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kwargs)


class HUDOverlay:
    """Floating non-activating pill HUD mirroring macOS HUDPanel.swift."""

    MIN_WIDTH = 220
    MAX_WIDTH = 560
    BASE_HEIGHT = 46

    def __init__(self, root: tk.Tk) -> None:
        self._root = root
        self._hide_after_id: str | None = None
        self._visible = False
        self._show_bars = False
        self._show_badge = True
        self._dot_color = _DOT_COLORS["red"]
        self._badge = "AUTO"
        self._text = ""
        self._text_color = _TEXT_FG
        self._level = 0.0

        self._win = tk.Toplevel(root)
        self._win.overrideredirect(True)
        self._win.attributes("-topmost", True)
        self._win.attributes("-alpha", 0.94)
        self._win.configure(bg=_CHROMA)
        if sys.platform == "win32":
            try:
                self._win.wm_attributes("-transparentcolor", _CHROMA)
            except Exception:
                pass

        self._canvas = tk.Canvas(
            self._win,
            width=self.MIN_WIDTH,
            height=self.BASE_HEIGHT,
            bg=_CHROMA,
            highlightthickness=0,
            bd=0,
        )
        self._canvas.pack(fill="both", expand=True)

        self._font = tkfont.Font(family="Segoe UI", size=10, weight="bold")
        self._badge_font = tkfont.Font(family="Consolas", size=8, weight="bold")
        self._win.withdraw()
        self._win.after(50, lambda: _apply_noactivate_clickthrough(self._win))

    def show_listening(self, lang_badge: str, toggled: bool = False, trigger_name: str = "Right Ctrl") -> None:
        self._cancel_hide()
        self._dot_color = _DOT_COLORS["red"]
        self._show_bars = True
        self._show_badge = True
        self._badge = lang_badge or "AUTO"
        self._text = f"Listening (tap {trigger_name} to stop)…" if toggled else "Listening…"
        self._text_color = _TEXT_MUTED
        self._render_and_show()

    def update_partial(self, text: str, lang_badge: str) -> None:
        if not self._visible:
            return
        self._badge = lang_badge or self._badge
        clean = (text or "").strip()
        if clean:
            self._text = clean
            self._text_color = _TEXT_FG
        self._render_and_show()

    def update_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, float(level)))
        if self._visible and self._show_bars:
            self._render_and_show()

    def show_processing(self, lang_badge: str) -> None:
        self._cancel_hide()
        self._dot_color = _DOT_COLORS["orange"]
        self._show_bars = False
        self._show_badge = True
        self._badge = lang_badge or "AUTO"
        self._text = "Finishing…"
        self._text_color = _TEXT_MUTED
        self._render_and_show()

    def show_done(self, message: str, lang_badge: str, duration_ms: int = 950) -> None:
        self._cancel_hide()
        self._dot_color = _DOT_COLORS["green"]
        self._show_bars = False
        self._show_badge = bool(lang_badge)
        self._badge = lang_badge
        self._text = message
        self._text_color = _TEXT_FG
        self._render_and_show()
        self._schedule_hide(duration_ms)

    def show_notice(self, message: str, is_error: bool = False, duration_ms: int = 2000) -> None:
        self._cancel_hide()
        self._dot_color = _DOT_COLORS["red" if is_error else "blue"]
        self._show_bars = False
        self._show_badge = False
        self._text = message
        self._text_color = _TEXT_FG
        self._render_and_show()
        self._schedule_hide(duration_ms)

    def hide(self) -> None:
        self._cancel_hide()
        self._visible = False
        self._win.withdraw()

    def _cancel_hide(self) -> None:
        if self._hide_after_id is not None:
            try:
                self._root.after_cancel(self._hide_after_id)
            except Exception:
                pass
            self._hide_after_id = None

    def _schedule_hide(self, delay_ms: int) -> None:
        self._hide_after_id = self._root.after(delay_ms, self.hide)

    def _render_and_show(self) -> None:
        measured = self._font.measure(self._text)
        extra = 128 if self._show_bars else (92 if self._show_badge else 48)
        width = min(self.MAX_WIDTH, max(self.MIN_WIDTH, measured + extra))
        height = self.BASE_HEIGHT + (14 if measured > (self.MAX_WIDTH - extra) else 0)
        mid_y = height / 2

        self._canvas.configure(width=width, height=height)
        self._canvas.delete("all")

        # Outer pill background + hairline border
        radius = (height - 2) / 2
        _rounded_rect(
            self._canvas,
            1, 1, width - 1, height - 1,
            radius,
            fill=_PILL_BG,
            outline=_PILL_BORDER,
            width=1,
        )

        # Status dot
        x = 18
        self._canvas.create_oval(x - 4.5, mid_y - 4.5, x + 4.5, mid_y + 4.5, fill=self._dot_color, outline="")
        x += 14

        # Live 5-bar waveform meter
        if self._show_bars:
            weights = (0.45, 0.78, 1.0, 0.72, 0.42)
            for w in weights:
                jitter = random.uniform(0.75, 1.15)
                bar_h = 4 + min(1.0, self._level * w * jitter) * 16
                self._canvas.create_rectangle(
                    x, mid_y - bar_h / 2, x + 3, mid_y + bar_h / 2,
                    fill="#E5EBF3", outline="",
                )
                x += 6
            x += 8

        # Optional language badge on the right
        right_limit = width - 16
        if self._show_badge:
            bw = 42
            bx1 = width - 14 - bw
            bx2 = width - 14
            _rounded_rect(self._canvas, bx1, mid_y - 10, bx2, mid_y + 10, 5, fill=_BADGE_BG, outline="")
            self._canvas.create_text((bx1 + bx2) / 2, mid_y, text=self._badge, fill=_BADGE_FG, font=self._badge_font)
            right_limit = bx1 - 10

        # Truncate head cleanly when transcript exceeds pill width
        text_avail = max(60, right_limit - x)
        display_text = self._text
        if self._font.measure(display_text) > text_avail and len(display_text) > 12:
            while len(display_text) > 6 and self._font.measure("…" + display_text) > text_avail:
                display_text = display_text[1:]
            display_text = "…" + display_text.lstrip()

        if is_rtl_text(display_text):
            self._canvas.create_text(
                right_limit, mid_y,
                text=display_text,
                fill=self._text_color,
                font=self._font,
                anchor="e",
                justify="right",
            )
        else:
            self._canvas.create_text(
                x, mid_y,
                text=display_text,
                fill=self._text_color,
                font=self._font,
                anchor="w",
                justify="left",
            )

        # Position bottom-center of active monitor (above Windows taskbar)
        work = _active_monitor_work_area()
        if work is not None:
            left, top, right, bottom = work
            px = int((left + right) / 2 - width / 2)
            py = int(bottom - height - 28)
        else:
            sw = self._root.winfo_screenwidth()
            sh = self._root.winfo_screenheight()
            px = int(sw / 2 - width / 2)
            py = int(sh - height - 72)

        self._win.geometry(f"{int(width)}x{int(height)}+{px}+{py}")
        if not self._visible:
            self._win.deiconify()
            self._visible = True
            _apply_noactivate_clickthrough(self._win)
