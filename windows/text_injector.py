"""Clipboard-preserving Ctrl+V auto-paste for Windows using Win32 SendInput."""

from __future__ import annotations

import ctypes
import sys
import threading
import time

from paths import log

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002

VK_CONTROL = 0x11
VK_V = 0x56
VK_RMENU = 0xA5
VK_LMENU = 0xA4
VK_RCONTROL = 0xA3
VK_LCONTROL = 0xA2

_ULONG_PTR = ctypes.c_size_t


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_int32),
        ("dy", ctypes.c_int32),
        ("mouseData", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_uint16),
        ("wScan", ctypes.c_uint16),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.c_uint32),
        ("wParamL", ctypes.c_uint16),
        ("wParamH", ctypes.c_uint16),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("union", _INPUT_UNION),
    ]


_WIN32_HANDLES: tuple[object, object] | None = None


def _setup_win32():
    global _WIN32_HANDLES
    if _WIN32_HANDLES is not None:
        return _WIN32_HANDLES

    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user32.GetClipboardSequenceNumber.argtypes = []
    user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(_INPUT), ctypes.c_int]
    user32.SendInput.restype = ctypes.c_uint

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL

    _WIN32_HANDLES = (user32, kernel32)
    return _WIN32_HANDLES


def _open_clipboard_retry(user32, retries: int = 8, delay: float = 0.015) -> bool:
    for _ in range(retries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(delay)
    return False


def get_clipboard_text() -> tuple[bool, str]:
    """Read CF_UNICODETEXT from Windows clipboard. Returns (has_text, value)."""
    if sys.platform != "win32":
        return False, ""
    user32, kernel32 = _setup_win32()
    if not _open_clipboard_retry(user32):
        return False, ""
    try:
        if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
            return False, ""
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return False, ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return False, ""
        try:
            text = ctypes.wstring_at(ptr)
            return True, text
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def set_clipboard_text(text: str) -> bool:
    """Write Unicode text (preserving Persian ZWNJ U+200C) to Windows clipboard."""
    if sys.platform != "win32":
        return False
    user32, kernel32 = _setup_win32()
    if not _open_clipboard_retry(user32):
        return False
    try:
        if not user32.EmptyClipboard():
            return False
        raw = (text + "\0").encode("utf-16-le")
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
        if not hmem:
            return False
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            kernel32.GlobalFree(hmem)
            return False
        try:
            ctypes.memmove(ptr, raw, len(raw))
        finally:
            kernel32.GlobalUnlock(hmem)
        if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
            kernel32.GlobalFree(hmem)
            return False
        return True
    finally:
        user32.CloseClipboard()


def _build_input_structs():
    return _INPUT, _KEYBDINPUT


def _send_ctrl_v() -> bool:
    user32, _ = _setup_win32()
    events: list[_INPUT] = []

    # Release any modifier that might still be held down from the trigger shortcut
    # (e.g., Right Alt / Right Ctrl) so the target app sees a clean Ctrl+V.
    for mod_vk in (VK_RMENU, VK_LMENU, VK_RCONTROL, VK_LCONTROL):
        if user32.GetAsyncKeyState(mod_vk) & 0x8000:
            flags = KEYEVENTF_KEYUP
            if mod_vk in (VK_RMENU, VK_RCONTROL):
                flags |= KEYEVENTF_EXTENDEDKEY
            ev = _INPUT(type=INPUT_KEYBOARD)
            ev.union.ki = _KEYBDINPUT(wVk=mod_vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0)
            events.append(ev)

    for vk, flags in (
        (VK_CONTROL, 0),
        (VK_V, 0),
        (VK_V, KEYEVENTF_KEYUP),
        (VK_CONTROL, KEYEVENTF_KEYUP),
    ):
        ev = _INPUT(type=INPUT_KEYBOARD)
        ev.union.ki = _KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0)
        events.append(ev)

    arr = (_INPUT * len(events))(*events)
    sent = user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT))
    return sent == len(events)


def insert_text(text: str) -> bool:
    """Snapshot clipboard text, set transcript, send Ctrl+V, then restore if unchanged."""
    if sys.platform != "win32":
        return False

    user32, _ = _setup_win32()
    had_prev, prev_text = get_clipboard_text()
    if not set_clipboard_text(text):
        log("failed to write transcript to clipboard", tag="inject")
        return False
    seq_after_set = int(user32.GetClipboardSequenceNumber())

    def paste_and_restore() -> None:
        time.sleep(0.03)
        ok = _send_ctrl_v()
        if not ok:
            log("SendInput Ctrl+V failed (target app may be elevated)", tag="inject")
        time.sleep(0.28)
        # Restore previous clipboard text only if user didn't copy something new.
        if had_prev and int(user32.GetClipboardSequenceNumber()) == seq_after_set:
            set_clipboard_text(prev_text)

    threading.Thread(target=paste_and_restore, daemon=True).start()
    return True
