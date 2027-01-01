"""Guarded Unicode input. Only an explicit Copy Last changes the clipboard."""

from __future__ import annotations

import ctypes
import os
import threading
import time
from dataclasses import dataclass, field
from functools import cache
from typing import Callable

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
# Shift, Ctrl, Alt, both Windows keys, Space and F5 (including toggle-stop).
_GUARD_KEYS = (0x10, 0x11, 0x12, 0x5B, 0x5C, 0x20, 0x74)
_NATIVE_EDITS = {"edit", "richedit20w", "richedit50w", "richeditd2dpt"}


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint32), ("flags", ctypes.c_uint32),
        ("active", ctypes.c_void_p), ("focus", ctypes.c_void_p),
        ("capture", ctypes.c_void_p), ("menu", ctypes.c_void_p),
        ("move", ctypes.c_void_p), ("caret", ctypes.c_void_p),
        ("rect", ctypes.c_int32 * 4),
    ]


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

    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(_GUITHREADINFO)]
    user32.GetGUIThreadInfo.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(ctypes.c_uint32)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wintypes.LONG
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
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


def _window_process(user32, hwnd: int) -> int:
    pid = ctypes.c_uint32()
    if not hwnd or not user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)):
        return 0
    return pid.value


def set_clipboard_text(text: str, owner: int) -> bool:
    """Explicit replacement only. Prepare first and never retry over a newer copy."""
    if not owner or not text or "\0" in text:
        return False
    try:
        user32, kernel32 = _setup_win32()
        sequence = user32.GetClipboardSequenceNumber()
        if not sequence or _window_process(user32, owner) != os.getpid():
            return False
        raw = (text + "\0").encode("utf-16-le")
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
        if not handle:
            return False
        try:
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return False
            try:
                ctypes.memmove(ptr, raw, len(raw))
            finally:
                kernel32.GlobalUnlock(handle)
            if not user32.OpenClipboard(owner):
                return False
            try:
                if user32.GetClipboardSequenceNumber() != sequence or not user32.EmptyClipboard():
                    return False
                if not user32.SetClipboardData(CF_UNICODETEXT, handle):
                    return False
                handle = None  # Ownership transferred to Windows.
                return True
            finally:
                user32.CloseClipboard()
        finally:
            if handle:
                kernel32.GlobalFree(handle)
    except Exception:
        return False


@dataclass(frozen=True)
class _Focus:
    window: int
    pid: int
    control: int
    control_pid: int
    class_name: str
    clipboard_sequence: int


def _focus(user32) -> _Focus | None:
    info = _GUITHREADINFO(cbSize=ctypes.sizeof(_GUITHREADINFO))
    if not user32.GetGUIThreadInfo(0, ctypes.byref(info)):
        return None
    if not info.active or not info.focus or info.menu or info.move or info.flags & 0x1E:
        return None
    pid = _window_process(user32, info.active)
    control_pid = _window_process(user32, info.focus)
    if not pid or not control_pid or os.getpid() in (pid, control_pid):
        return None
    name = ctypes.create_unicode_buffer(256)
    if not user32.GetClassNameW(info.focus, name, len(name)):
        return None
    class_name = name.value.lower()
    if class_name in _NATIVE_EDITS:
        style = user32.GetWindowLongW(info.focus, -16)  # GWL_STYLE
        if not style or style & (0x20 | 0x800 | 0x08000000):  # password, read-only, disabled
            return None
    sequence = user32.GetClipboardSequenceNumber()
    if not sequence or user32.GetForegroundWindow() != info.active:
        return None
    return _Focus(info.active, pid, info.focus, control_pid, class_name, sequence)


@cache
def prepare_automation():
    """Load the system type library before the first shortcut, including when frozen."""
    import comtypes.client

    comtypes.client.gen_dir = None
    return comtypes.client.GetModule(os.path.join(os.environ["SystemRoot"], "System32", "UIAutomationCore.dll"))


def check_api() -> None:
    """CI and frozen smoke test. No focus lookup, input or clipboard operations."""
    from concurrent.futures import ThreadPoolExecutor

    _setup_win32()
    prepare_automation()
    assert ctypes.sizeof(_INPUT) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)

    def check_desktop(client):
        desktop = client.GetRootElement()
        assert tuple(desktop.GetRuntimeId()) and client.CompareElements(desktop, desktop)
        assert desktop.GetCurrentPropertyValueEx(30019, False) is False
        assert callable(client.GetFocusedElement)

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(_with_automation, check_desktop).result()


def _field_id(automation, focus: _Focus) -> tuple[int, ...] | None:
    # Browsers and Electron share one HWND across many fields. Query only metadata,
    # never the field value. Ignore UIA's default false for unsupported properties.
    element = automation.GetFocusedElement()
    if not element or element.CurrentProcessId != focus.control_pid:
        return None
    if not element.CurrentHasKeyboardFocus or not element.CurrentIsEnabled or element.CurrentIsPassword:
        return None
    if focus.class_name not in _NATIVE_EDITS:
        if element.CurrentControlType != 50004:  # UIA_EditControlTypeId
            return None
        if element.GetCurrentPropertyValueEx(30019, True) is not False:  # IsPassword
            return None
        if element.GetCurrentPropertyValueEx(30046, True) is not False:  # ValueIsReadOnly
            return None
    runtime_id = tuple(element.GetRuntimeId())
    if not runtime_id or not automation.CompareElements(element, automation.GetFocusedElement()):
        return None
    return runtime_id


def _with_automation(action: Callable):
    # COM providers can block. Keep both lookups off Tk and the keyboard hook.
    import comtypes.client

    comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    try:
        module = prepare_automation()
        client = comtypes.client.CreateObject(module.CUIAutomation, interface=module.IUIAutomation)
        try:
            return action(client)
        finally:
            del client
    finally:
        comtypes.CoUninitialize()


def _inspect_field(focus: _Focus) -> tuple[int, ...] | None:
    return _with_automation(lambda client: _field_id(client, focus))


@dataclass
class Destination:
    focus: _Focus
    field_id: tuple[int, ...] | None = None
    cancelled: threading.Event = field(default_factory=threading.Event)


def capture_destination() -> Destination | None:
    """Bind to the current foreground control before microphone setup or HUD display."""
    try:
        user32, _ = _setup_win32()
        focus = _focus(user32)
        if not focus:
            return None
        target = Destination(focus)
        deadline = time.monotonic() + 0.25

        def inspect() -> None:
            try:
                identity = _inspect_field(focus)
                if identity and _focus(user32) == focus and time.monotonic() < deadline:
                    target.field_id = identity
            except Exception:
                pass  # Unknown, removed or protected field. Leave automatic input disabled.

        threading.Thread(target=inspect, daemon=True).start()
        return target
    except Exception:
        return None


def _unicode_events(text: str):
    # Never synthesize Enter, Tab, Escape or other control characters. Send one
    # batch of UTF-16 units, including ZWNJ and both halves of surrogate pairs.
    if not text or any(ord(c) < 32 or 127 <= ord(c) <= 159 or c in "\u2028\u2029" for c in text):
        return None
    raw = text.encode("utf-16-le")
    events = (_INPUT * len(raw))()
    for i in range(0, len(raw), 2):
        unit = raw[i] | raw[i + 1] << 8
        for index, flags in ((i, 0), (i + 1, KEYEVENTF_KEYUP)):
            events[index].type = INPUT_KEYBOARD
            events[index].union.ki = _KEYBDINPUT(wScan=unit, dwFlags=KEYEVENTF_UNICODE | flags)
    return events


def _keys_down(user32) -> bool:
    return any(user32.GetAsyncKeyState(key) & 0x8000 for key in _GUARD_KEYS)


def _dispatch(text: str, target: Destination | None, deadline: float) -> str | None:
    """None means Windows accepted all events. Insertion remains unconfirmed."""
    if not target or not target.field_id:
        return "Field unavailable"
    events = _unicode_events(text)
    if not events:
        return "Manual paste needed"
    user32, _ = _setup_win32()
    # A toggle stops on key-down. Wait briefly for release, never force a key-up.
    while _keys_down(user32):
        if time.monotonic() >= deadline or target.cancelled.wait(0.015):
            return "Shortcut still held"
    if _focus(user32) != target.focus or _inspect_field(target.focus) != target.field_id:
        return "Destination or clipboard changed"
    if _keys_down(user32) or _focus(user32) != target.focus:
        return "Destination or clipboard changed"
    if target.cancelled.is_set() or time.monotonic() >= deadline:
        return "Input cancelled"
    sent = user32.SendInput(len(events), events, ctypes.sizeof(_INPUT))
    if sent != len(events):
        return "Check for partial text" if sent else "Input blocked"
    return None


def insert_text(text: str, target: Destination | None, completed: Callable[[str | None], None]) -> None:
    deadline = time.monotonic() + 1.0

    def send() -> None:
        try:
            error = _dispatch(text, target, deadline)
        except Exception:
            error = "Input unavailable"
        completed(error)

    try:
        threading.Thread(target=send, daemon=True).start()
    except RuntimeError:
        completed("Input unavailable")
