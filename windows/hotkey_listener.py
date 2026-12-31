"""Global low-level keyboard hook for Windows (WH_KEYBOARD_LL)."""

from __future__ import annotations

import ctypes
import sys
import threading
from typing import Callable

from paths import log

TRIGGER_MODES = (
    ("right_ctrl", "Right Ctrl (Tap or Hold)"),
    ("right_alt", "Right Alt (Tap or Hold)"),
    ("alt_space", "Alt + Space (Tap or Hold)"),
    ("f5", "F5 (Tap or Hold)"),
)


def trigger_label(mode: str) -> str:
    for code, label in TRIGGER_MODES:
        if code == mode:
            return label
    return "Right Ctrl (Tap or Hold)"


def trigger_short_name(mode: str) -> str:
    return {
        "right_ctrl": "Right Ctrl",
        "right_alt": "Right Alt",
        "alt_space": "Alt+Space",
        "f5": "F5",
    }.get(mode, "Right Ctrl")


# Pure state decision helper (unit-testable on macOS/Linux without Win32)
class TriggerMatcher:
    """Decides press/release/suppress for a given Windows trigger mode."""

    VK_SPACE = 0x20
    VK_F5 = 0x74
    VK_LCONTROL = 0xA2
    VK_RCONTROL = 0xA3
    VK_LMENU = 0xA4
    VK_RMENU = 0xA5
    VK_MENU = 0x12
    VK_CONTROL = 0x11

    def __init__(self, mode: str = "right_ctrl") -> None:
        self.mode = mode
        self.is_pressed = False
        self._alt_down = False

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.is_pressed = False

    def feed(self, vk_code: int, is_down: bool, is_injected: bool = False) -> tuple[str | None, bool]:
        """Return (action, suppress) where action is 'press', 'release', or None."""
        if is_injected:
            return None, False

        if vk_code in (self.VK_LMENU, self.VK_RMENU, self.VK_MENU):
            self._alt_down = is_down

        if self.mode == "right_ctrl":
            if vk_code == self.VK_RCONTROL:
                if is_down and not self.is_pressed:
                    self.is_pressed = True
                    return "press", False
                if not is_down and self.is_pressed:
                    self.is_pressed = False
                    return "release", False
            return None, False

        if self.mode == "right_alt":
            if vk_code == self.VK_RMENU:
                if is_down and not self.is_pressed:
                    self.is_pressed = True
                    return "press", False
                if not is_down and self.is_pressed:
                    self.is_pressed = False
                    return "release", False
            return None, False

        if self.mode == "f5":
            if vk_code == self.VK_F5:
                if is_down and not self.is_pressed:
                    self.is_pressed = True
                    return "press", True
                if is_down and self.is_pressed:
                    return None, True  # swallow key repeat
                if not is_down and self.is_pressed:
                    self.is_pressed = False
                    return "release", True
            return None, False

        if self.mode == "alt_space":
            if vk_code == self.VK_SPACE:
                if is_down and self._alt_down:
                    if not self.is_pressed:
                        self.is_pressed = True
                        return "press", True
                    return None, True  # swallow repeat
                if not is_down and self.is_pressed:
                    self.is_pressed = False
                    return "release", True
            elif vk_code in (self.VK_LMENU, self.VK_RMENU, self.VK_MENU) and not is_down and self.is_pressed:
                self.is_pressed = False
                return "release", False
            return None, False

        return None, False


class HotkeyListener:
    """Runs a dedicated Win32 message-pump thread for WH_KEYBOARD_LL."""

    def __init__(
        self,
        mode: str,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
    ) -> None:
        self._matcher = TriggerMatcher(mode)
        self._on_press = on_press
        self._on_release = on_release
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._hook_handle = None
        self._hook_proc_ref = None  # keep GC reference alive
        self._running = False
        self._ready_event = threading.Event()
        self.active = False

    @property
    def mode(self) -> str:
        return self._matcher.mode

    @mode.setter
    def mode(self, value: str) -> None:
        self._matcher.set_mode(value)
        log(f"trigger mode set to {value}", tag="keys")

    def start(self) -> None:
        self.stop()
        if sys.platform != "win32":
            log("WH_KEYBOARD_LL skipped (non-Windows platform)", tag="keys")
            return
        self._running = True
        self._ready_event.clear()
        self._thread = threading.Thread(target=self._hook_loop, daemon=True)
        self._thread.start()
        self._ready_event.wait(timeout=1.5)

    def stop(self) -> None:
        self._running = False
        self.active = False
        if sys.platform != "win32":
            return
        tid = self._thread_id
        if tid:
            try:
                from ctypes import wintypes

                user32 = ctypes.WinDLL("user32", use_last_error=True)
                user32.PostThreadMessageW.argtypes = [
                    wintypes.DWORD,
                    wintypes.UINT,
                    wintypes.WPARAM,
                    wintypes.LPARAM,
                ]
                user32.PostThreadMessageW.restype = wintypes.BOOL
                WM_QUIT = 0x0012
                user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        self._thread_id = None
        self._hook_handle = None
        self._hook_proc_ref = None

    def _hook_loop(self) -> None:
        from ctypes import wintypes

        WH_KEYBOARD_LL = 13
        WM_KEYDOWN = 0x0100
        WM_KEYUP = 0x0101
        WM_SYSKEYDOWN = 0x0104
        WM_SYSKEYUP = 0x0105
        LLKHF_INJECTED = 0x00000010

        LRESULT = ctypes.c_ssize_t

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [
                ("vkCode", wintypes.DWORD),
                ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HANDLE
        user32.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
        user32.UnhookWindowsHookEx.restype = wintypes.BOOL
        user32.GetMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
        ]
        user32.GetMessageW.restype = wintypes.BOOL
        user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.TranslateMessage.restype = wintypes.BOOL
        user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.DispatchMessageW.restype = LRESULT
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        self._thread_id = int(kernel32.GetCurrentThreadId())

        def low_level_handler(nCode: int, wParam: int, lParam: int) -> int:
            if nCode >= 0 and lParam:
                kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                is_down = wParam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = wParam in (WM_KEYUP, WM_SYSKEYUP)
                if is_down or is_up:
                    injected = bool(kb.flags & LLKHF_INJECTED)
                    action, suppress = self._matcher.feed(int(kb.vkCode), is_down, injected)
                    # Never do blocking disk I/O inside WH_KEYBOARD_LL (Windows drops slow hooks).
                    if action == "press":
                        self._on_press()
                    elif action == "release":
                        self._on_release()
                    if suppress:
                        return 1
            return user32.CallNextHookEx(self._hook_handle, nCode, wParam, lParam)

        self._hook_proc_ref = HOOKPROC(low_level_handler)
        hmod = kernel32.GetModuleHandleW(None)
        hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc_ref, hmod, 0)
        if not hook:
            err = ctypes.get_last_error()
            log(f"SetWindowsHookExW failed (err={err})", tag="keys")
            self.active = False
            self._ready_event.set()
            return

        self._hook_handle = hook
        self.active = True
        self._ready_event.set()
        log(f"WH_KEYBOARD_LL active (mode={self._matcher.mode})", tag="keys")

        msg = wintypes.MSG()
        while self._running:
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret <= 0:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        user32.UnhookWindowsHookEx(hook)
        self._hook_handle = None
        self.active = False
        log("WH_KEYBOARD_LL stopped", tag="keys")
