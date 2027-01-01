"""TinyWhisper for Windows — system tray dictation app powered by TinyASR."""

from __future__ import annotations

import ctypes
import os
import queue
import sys
import time
import tkinter as tk
import traceback
import webbrowser
from pathlib import Path

# Ensure sibling modules resolve cleanly when launched from any cwd.
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import startup
import text_injector
from audio_recorder import AudioRecorder
from engine_client import LANGUAGE_MODES, EngineClient, language_badge
from hotkey_listener import TRIGGER_MODES, HotkeyListener, trigger_short_name
from hud_overlay import HUDOverlay
from paths import APP_NAME, SUPPORT_URL, config_file, load_config, log, log_file, save_config
from settings_window import SettingsWindow

HOLD_THRESHOLD_SEC = 0.35
_ACTIVE_STATES = ("recording", "finishing", "sending")


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _acquire_single_instance() -> object | None:
    """Prevent two copies of TinyWhisper from registering duplicate keyboard hooks."""
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, "Local\\TinyWhisperSingleInstance")
    if not handle:
        return True
    ERROR_ALREADY_EXISTS = 183
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        return None
    return handle


class SettingsSignal:
    """One auto-reset event per Windows login. No polling thread or network socket."""

    def __init__(self, name: str = "Local\\TinyWhisperShowSettings"):
        self.handle = None
        if sys.platform != "win32":
            return
        from ctypes import wintypes
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        api.CreateEventW.restype = wintypes.HANDLE
        api.SetEvent.argtypes = [wintypes.HANDLE]
        api.SetEvent.restype = wintypes.BOOL
        api.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        api.WaitForSingleObject.restype = wintypes.DWORD
        api.CloseHandle.argtypes = [wintypes.HANDLE]
        self.api = api
        self.handle = api.CreateEventW(None, False, False, name)
        self.existing = ctypes.get_last_error() == 183

    def request(self) -> bool:
        return bool(self.handle and self.existing and self.api.SetEvent(self.handle))

    def consume(self) -> bool:
        return bool(self.handle and self.api.WaitForSingleObject(self.handle, 0) == 0)

    def close(self) -> None:
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle = None


def _make_tray_icon(state: str):
    """Draw a crisp 64x64 waveform / recording / error tray icon with Pillow."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if state == "recording":
        d.ellipse((6, 6, 58, 58), fill=(239, 68, 68, 255))
        d.ellipse((20, 20, 44, 44), fill=(255, 255, 255, 255))
        return img

    if state in ("finishing", "sending"):
        d.ellipse((6, 6, 58, 58), fill=(245, 158, 11, 255))
        for cx in (20, 32, 44):
            d.ellipse((cx - 4, 28, cx + 4, 36), fill=(255, 255, 255, 255))
        return img

    if state == "error":
        d.polygon([(32, 8), (58, 54), (6, 54)], fill=(234, 179, 8, 255))
        d.rectangle((29, 24, 35, 40), fill=(17, 24, 39, 255))
        d.ellipse((29, 43, 35, 49), fill=(17, 24, 39, 255))
        return img

    # Loading / Ready: dark rounded badge with crisp white waveform bars
    bg = (24, 30, 39, 255) if state == "ready" else (75, 85, 99, 255)
    d.rounded_rectangle((4, 4, 60, 60), radius=16, fill=bg)
    bar_color = (52, 211, 153, 255) if state == "ready" else (229, 231, 235, 255)
    bars = ((16, 26, 21, 38), (24, 18, 29, 46), (32, 13, 37, 51), (40, 20, 45, 44), (48, 27, 53, 37))
    for rect in bars:
        d.rounded_rectangle(rect, radius=2, fill=bar_color)
    return img


class TinyWhisperApp:
    """Main-thread controller coordinating tray icon, HUD, settings, audio, hooks & TinyASR."""

    def __init__(self, signal: SettingsSignal) -> None:
        self._settings_signal = signal
        self._cfg = load_config()
        self._language_mode: str = self._cfg["languageMode"]
        self._trigger_mode: str = self._cfg["triggerMode"]
        self._state = "loading"
        self._destination: text_injector.Destination | None = None
        self._error_msg = ""
        self._current_detected_lang = "EN"
        self._last_transcript = ""
        self._last_stats = ""
        self._press_start: float | None = None
        self._recording_toggled = False
        self._suppress_next_release = False
        self._latest_level = 0.0
        self._level_dirty = False
        self._mic_ok = AudioRecorder.has_input_device()
        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._tray = None

        self._root = tk.Tk()
        self._root.withdraw()
        self._root.report_callback_exception = self._on_tk_exception
        self._hud = HUDOverlay(self._root)
        self._settings = SettingsWindow(
            self._root,
            on_language_changed=lambda m: self._post("set_lang", m),
            on_trigger_changed=lambda m: self._post("set_trigger", m),
            on_startup_toggled=lambda on: self._post("set_startup", on),
            on_open_mic_settings=lambda: self._post("open_mic", None),
            on_reload_keys=lambda: self._post("reload_keys", None),
            on_copy_last=lambda: self._post("copy_last", None),
            on_restart_engine=lambda: self._post("restart_engine", None),
            on_support=lambda: self._post("open_support", None),
            on_quit=lambda: self._post("quit", None),
        )

        self._generation = 0
        self._session = 0
        self._retries = 0
        self._deadline = 0.0
        self._last_poll = time.monotonic()
        self._recorder: AudioRecorder | None = None
        self._engine: EngineClient | None = None
        self._keys = HotkeyListener(
            mode=self._trigger_mode,
            on_press=lambda: self._post("key_press", None),
            on_release=lambda: self._post("key_release", None),
        )

    def _post(self, kind: str, payload: object) -> None:
        self._events.put((kind, payload))

    def _on_audio_level(self, level: float) -> None:
        self._latest_level = level
        self._level_dirty = True

    def _active_badge(self) -> str:
        if self._language_mode == "auto":
            return self._current_detected_lang or "AUTO"
        return language_badge(self._language_mode)

    def _status_text(self) -> str:
        if self._state == "loading":
            return "Loading TinyASR (EN + FA + LID)…"
        if self._state == "ready":
            base = "Ready" if self._keys.active else "Ready (Hook inactive — Reload Keys)"
            return f"{base} · {self._last_stats}" if self._last_stats else base
        if self._state == "recording":
            return f"Listening ({self._active_badge()})…"
        if self._state == "finishing":
            return "Transcribing…"
        if self._state == "sending":
            return "Checking destination…"
        return f"Error: {self._error_msg}"

    def _on_tk_exception(self, exc_type, exc_value, exc_tb) -> None:
        details = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        log(f"unhandled Tk callback error:\n{details}", tag="app")

    def _update_ui(self, refresh_mic: bool = False) -> None:
        if refresh_mic and self._state != "recording":
            self._mic_ok = AudioRecorder.has_input_device()
        self._settings.update(
            status=self._status_text(),
            language_mode=self._language_mode,
            trigger_mode=self._trigger_mode,
            startup_enabled=startup.is_enabled(),
            mic_ok=self._mic_ok,
            hook_ok=self._keys.active,
            last_transcript=self._last_transcript,
        )
        if self._tray is not None:
            try:
                self._tray.icon = _make_tray_icon(self._state)
                tip = f"{APP_NAME} — {self._status_text()}"
                self._tray.title = tip[:120]
                self._tray.update_menu()
            except Exception:
                pass

    def _build_tray(self) -> None:
        import pystray

        def make_lang_handler(code: str):
            def _cb(_icon, _item):
                self._post("set_lang", code)
            return _cb

        def make_lang_checked(code: str):
            return lambda _item: self._language_mode == code

        def make_trigger_handler(code: str):
            def _cb(_icon, _item):
                self._post("set_trigger", code)
            return _cb

        def make_trigger_checked(code: str):
            return lambda _item: self._trigger_mode == code

        lang_items = [
            pystray.MenuItem(label, make_lang_handler(code), checked=make_lang_checked(code), radio=True)
            for code, label, _ in LANGUAGE_MODES
        ]
        trig_items = [
            pystray.MenuItem(label, make_trigger_handler(code), checked=make_trigger_checked(code), radio=True)
            for code, label in TRIGGER_MODES
        ]

        menu = pystray.Menu(
            pystray.MenuItem("Open TinyWhisper Window…", lambda *_: self._post("show_settings", None), default=True),
            pystray.MenuItem(lambda _item: self._status_text(), None, enabled=False),
            pystray.MenuItem("Cancel Dictation", lambda *_: self._post("cancel", None),
                             enabled=lambda _: self._state in _ACTIVE_STATES),
            pystray.MenuItem("Copy Last Transcript", lambda *_: self._post("copy_last", None), enabled=lambda _item: bool(self._last_transcript)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Language", pystray.Menu(*lang_items)),
            pystray.MenuItem("Shortcut (Tap or Hold)", pystray.Menu(*trig_items)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Open Microphone Settings", lambda *_: self._post("open_mic", None)),
            pystray.MenuItem("Reload Hotkey Listener", lambda *_: self._post("reload_keys", None)),
            pystray.MenuItem(
                "Start with Windows",
                lambda *_: self._post("set_startup", not startup.is_enabled()),
                checked=lambda _item: startup.is_enabled(),
            ),
            pystray.MenuItem("Restart Engine", lambda *_: self._post("restart_engine", None)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Support TinyWhisper…", lambda *_: self._post("open_support", None)),
            pystray.MenuItem("Quit TinyWhisper", lambda *_: self._post("quit", None)),
        )

        self._tray = pystray.Icon(APP_NAME, _make_tray_icon(self._state), APP_NAME, menu)
        self._tray.run_detached()
        self._root.after(4000, self._check_tray)

    def _check_tray(self) -> None:
        if self._tray is None or not self._tray.visible:
            self._settings.tray_unavailable()
            self._settings.show()

    def _handle_trigger_press(self) -> None:
        if self._state == "recording" and self._recording_toggled:
            self._recording_toggled = False
            self._suppress_next_release = True
            self._finish_recording()
            return

        if self._state == "loading":
            self._hud.show_notice("Loading TinyASR models…", duration_ms=1200)
            return
        if self._state in _ACTIVE_STATES:
            return
        if self._state == "error":
            self._hud.show_notice(self._error_msg or "Engine error", is_error=True, duration_ms=2500)
            return

        if self._language_mode != "auto":
            self._current_detected_lang = language_badge(self._language_mode)

        self._recording_toggled = False
        self._suppress_next_release = False
        self._press_start = time.monotonic()
        self._session += 1
        sid, engine = self._session, self._engine
        self._destination = text_injector.capture_destination()
        # Each recording gets its own queue, accumulator and bound worker.
        self._recorder = AudioRecorder(
            on_chunk=lambda data: engine.push_audio(data, sid),
            on_level=self._on_audio_level,
            on_error=lambda msg: self._post("audio_error", (sid, msg)),
        )
        engine.start_session(self._language_mode, sid)
        if not self._recorder.start():
            self._clear_destination()
            engine.cancel_session(sid)
            self._press_start = None
            return
        self._state = "recording"
        self._hud.show_listening(self._active_badge(), toggled=False, trigger_name=trigger_short_name(self._trigger_mode))
        self._update_ui()

    def _handle_trigger_release(self) -> None:
        if self._suppress_next_release:
            self._suppress_next_release = False
            return
        if self._state != "recording":
            return
        held = (time.monotonic() - self._press_start) if self._press_start is not None else HOLD_THRESHOLD_SEC
        self._press_start = None
        if held < HOLD_THRESHOLD_SEC:
            self._recording_toggled = True
            self._hud.show_listening(self._active_badge(), toggled=True, trigger_name=trigger_short_name(self._trigger_mode))
            return
        self._finish_recording()

    def _finish_recording(self) -> None:
        if self._state != "recording":
            return
        self._state = "finishing"
        self._deadline = time.monotonic() + 15
        sid = self._session
        self._recorder.finish(lambda: self._post("audio_drained", sid))
        self._hud.show_processing(self._active_badge())
        self._update_ui()

    def _audio_drained(self, sid: int) -> None:
        if sid != self._session or self._state != "finishing" or self._recorder is None:
            return
        # All PCM writes are now ahead of stop on the engine's FIFO.
        self._recorder = None
        self._engine.finish_session(sid)

    def _clear_destination(self) -> None:
        if self._destination:
            self._destination.cancelled.set()
            self._destination = None

    def _cancel_recording(self) -> None:
        self._clear_destination()
        self._recording_toggled = False
        self._suppress_next_release = False
        self._press_start = None
        self._deadline = 0.0
        if self._recorder is not None:
            self._recorder.stop()
            self._recorder = None
        if self._engine and self._state in ("recording", "finishing"):
            self._engine.cancel_session(self._session)
        self._state = "ready" if self._engine and self._engine.is_ready else "loading"
        self._hud.hide()
        self._update_ui()

    def _start_engine(self) -> None:
        self._generation += 1
        generation = self._generation
        if self._engine:
            self._engine.stop()
        self._state = "loading"
        self._error_msg = ""
        self._deadline = time.monotonic() + 20
        self._engine = EngineClient(on_event=lambda ev: self._post("engine", (generation, ev)))
        self._engine.start()
        self._update_ui()

    def _engine_failed(self, message: str) -> None:
        self._generation += 1
        generation = self._generation
        self._cancel_recording()
        self._engine.stop()
        self._state = "error"
        if self._retries < 3:
            self._retries += 1
            self._error_msg = f"{message} Restarting…"
            self._root.after(1500, lambda: self._start_engine() if generation == self._generation else None)
        else:
            self._error_msg = f"{message} Choose Restart Engine."
        self._hud.show_notice(self._error_msg, is_error=True, duration_ms=3000)
        self._update_ui()

    def _check_deadlines(self, now: float) -> None:
        # A suspended UI cannot safely resume a previous recording or paste.
        interrupted = now - self._last_poll > 3
        self._last_poll = now
        if self._state == "sending" and (interrupted or now >= self._deadline):
            self._input_completed(self._generation, self._session, "Check destination")
        elif self._state in _ACTIVE_STATES and (
            interrupted or (self._state == "recording" and now - self._recorder.last_callback > 3)
        ):
            self._cancel_recording()
            self._hud.show_notice("Input interrupted. Check your mic and try again.", is_error=True)
        elif self._deadline and now >= self._deadline:
            self._engine_failed("Engine timed out.")

    def _handle_engine_event(self, generation: int, ev: dict) -> None:
        if generation != self._generation:
            return
        kind = ev.get("type")
        if "sessionId" in ev and (
            ev["sessionId"] != self._session or self._state not in ("recording", "finishing")
        ):
            return
        if kind in ("partial", "lang", "final") and "sessionId" not in ev:
            return
        if kind == "ready":
            if self._state != "loading":
                return
            self._deadline = 0.0
            load_ms = int(ev.get("loadMs", 0))
            last_lang = str(ev.get("lastLang", "en") or "en")
            self._current_detected_lang = last_lang.upper()
            self._state = "ready"
            self._error_msg = ""
            log(f"engine ready in {load_ms} ms (lastLang={last_lang})", tag="app")
            self._hud.show_notice(f"TinyWhisper ready ({load_ms} ms)", duration_ms=1400)
            self._update_ui()
        elif kind == "lang":
            lang = str(ev.get("lang", "") or "")
            if lang:
                self._current_detected_lang = lang.upper()
        elif kind == "partial":
            lang = str(ev.get("lang", "") or "")
            text = str(ev.get("text", "") or "")
            if lang:
                self._current_detected_lang = lang.upper()
            if self._state == "recording":
                self._hud.update_partial(text, self._active_badge())
        elif kind == "final":
            if self._state != "finishing" or self._recorder is not None:
                return
            self._deadline = 0.0
            self._retries = 0
            lang = str(ev.get("lang", "") or "").upper()
            text = str(ev.get("text", "") or "").strip()
            dur = float(ev.get("durationSec", 0.0) or 0.0)
            ms = int(ev.get("ms", 0) or 0)
            if lang:
                self._current_detected_lang = lang
            self._state = "ready" if self._engine.is_ready else "loading"
            if not text:
                self._clear_destination()
                self._hud.show_notice("No speech detected", duration_ms=1000)
                self._update_ui()
                return
            self._last_transcript = text
            self._last_stats = f"{lang} · {dur:.1f}s audio · {ms}ms"
            self._state = "sending"
            self._deadline = time.monotonic() + 2
            sid = self._session
            text_injector.insert_text(
                text, self._destination,
                lambda error: self._post("input_completed", (generation, sid, error)),
            )
            self._update_ui()
        elif kind == "error":
            self._engine_failed(str(ev.get("message", "Engine error")))
        elif kind == "exit":
            self._engine_failed(f"Engine stopped ({ev.get('status', -1)}).")

    def _input_completed(self, generation: int, sid: int, error: str | None) -> None:
        if generation != self._generation or sid != self._session or self._state != "sending":
            return
        self._clear_destination()
        self._deadline = 0
        self._state = "ready" if self._engine.is_ready else "loading"
        if error:
            self._last_stats = f"{error} · Use Copy Last"
            self._hud.show_notice(self._last_stats, is_error=True, duration_ms=3500)
        else:
            self._hud.show_done("Input sent · Check text", self._current_detected_lang, duration_ms=1200)
        self._update_ui()

    def _poll_events(self) -> None:
        self._check_deadlines(time.monotonic())
        if self._settings_signal.consume():
            self._post("show_settings", None)
        while True:
            try:
                kind, payload = self._events.get_nowait()
            except queue.Empty:
                break

            if kind == "engine":
                self._handle_engine_event(*payload)  # type: ignore[arg-type]
            elif kind == "key_press":
                self._handle_trigger_press()
            elif kind == "key_release":
                self._handle_trigger_release()
            elif kind == "cancel":
                if self._state in _ACTIVE_STATES:
                    self._cancel_recording()
            elif kind == "input_completed":
                self._input_completed(*payload)
            elif kind == "audio_drained":
                self._audio_drained(payload)
            elif kind == "audio_error":
                sid, message = payload
                if sid != self._session or self._recorder is None:
                    continue
                self._cancel_recording()
                self._hud.show_notice(message, is_error=True, duration_ms=2800)
                self._update_ui(refresh_mic=True)
            elif kind == "set_lang":
                mode = str(payload)
                if mode in ("auto", "en", "fa"):
                    self._language_mode = mode
                    self._cfg["languageMode"] = mode
                    save_config(self._cfg)
                    if mode != "auto":
                        self._current_detected_lang = language_badge(mode)
                    self._update_ui()
            elif kind == "set_trigger":
                mode = str(payload)
                if mode in ("right_ctrl", "right_alt", "alt_space", "f5"):
                    if self._state in _ACTIVE_STATES:
                        self._cancel_recording()
                    self._trigger_mode = mode
                    self._cfg["triggerMode"] = mode
                    save_config(self._cfg)
                    self._keys.mode = mode
                    self._update_ui()
            elif kind == "set_startup":
                ok = startup.set_enabled(bool(payload))
                if not ok:
                    self._hud.show_notice("Could not update startup setting", is_error=True)
                self._update_ui()
            elif kind == "open_mic":
                if sys.platform == "win32":
                    try:
                        os.startfile("ms-settings:privacy-microphone")  # type: ignore[attr-defined]
                    except Exception:
                        webbrowser.open("ms-settings:privacy-microphone")
            elif kind == "reload_keys":
                if self._state in _ACTIVE_STATES:
                    self._cancel_recording()
                self._keys.start()
                self._hud.show_notice("Hotkey listener reloaded" if self._keys.active else "Hotkey hook failed", is_error=not self._keys.active, duration_ms=1300)
                self._update_ui()
            elif kind == "copy_last":
                if self._last_transcript:
                    if text_injector.set_clipboard_text(self._last_transcript, self._root.winfo_id()):
                        self._hud.show_notice("Copied last transcript", duration_ms=1000)
                    else:
                        self._hud.show_notice("Copy failed · Try Copy Last again", is_error=True, duration_ms=3000)
            elif kind == "restart_engine":
                self._cancel_recording()
                self._retries = 0
                self._start_engine()
            elif kind == "show_settings":
                self._update_ui(refresh_mic=True)
                self._settings.show()
            elif kind == "open_support":
                webbrowser.open(SUPPORT_URL)
            elif kind == "quit":
                self.shutdown()
                return

        if self._level_dirty:
            self._level_dirty = False
            if self._state == "recording":
                self._hud.update_level(self._latest_level)

        self._root.after(20, self._poll_events)

    def run(self) -> None:
        log("TinyWhisper Windows starting", tag="app")
        try:
            text_injector.prepare_automation()
        except Exception:
            log("Field inspection unavailable. Use Copy Last.", tag="inject")
        first_run = not config_file().is_file()
        try:
            self._build_tray()
        except Exception as exc:
            log(f"Tray unavailable: {exc}", tag="app")
            self._tray = None
            self._settings.tray_unavailable()
        self._keys.start()
        self._start_engine()
        self._update_ui(refresh_mic=True)
        # Always open the window when explicitly requested (--show), on first run,
        # or if mic/hotkey needs attention — so non-technical users immediately see it works.
        if self._tray is None or "--show" in sys.argv or first_run or not self._mic_ok or not self._keys.active:
            self._settings.show()
            if first_run:
                save_config(self._cfg)
        self._root.after(20, self._poll_events)
        try:
            self._root.mainloop()
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        self._clear_destination()
        self._generation += 1
        try:
            if self._recorder:
                self._recorder.stop()
        except Exception:
            pass
        try:
            self._keys.stop()
        except Exception:
            pass
        try:
            self._engine.stop()
        except Exception:
            pass
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
            self._tray = None
        try:
            self._root.quit()
            self._root.destroy()
        except Exception:
            pass


def _notify_already_running() -> None:
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        MB_OK = 0x0
        MB_ICONINFORMATION = 0x40
        user32.MessageBoxW(
            None,
            "TinyWhisper is already running.\n\n"
            "Look near the clock at the bottom-right corner of your screen "
            "(you may need to click the ^ arrow), then click the TinyWhisper icon "
            "to open its window.",
            "TinyWhisper",
            MB_OK | MB_ICONINFORMATION,
        )
    except Exception:
        pass


def _notify_fatal_error(exc: BaseException) -> None:
    tb = traceback.format_exc()
    log(f"FATAL startup/runtime error:\n{tb}", tag="app")
    if sys.platform != "win32":
        sys.stderr.write(tb)
        return
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        MB_OK = 0x0
        MB_ICONERROR = 0x10
        user32.MessageBoxW(
            None,
            f"TinyWhisper hit an unexpected error and had to close:\n\n"
            f"{type(exc).__name__}: {exc}\n\n"
            f"Details were saved to:\n{log_file()}",
            "TinyWhisper Error",
            MB_OK | MB_ICONERROR,
        )
    except Exception:
        pass


def _run_self_test() -> int:
    """Headless startup verification for CI / frozen PyInstaller builds."""
    import threading

    import numpy as _np  # noqa: F401
    import pystray as _pystray  # noqa: F401
    import sounddevice as _sd  # noqa: F401
    from engine_client import find_node_executable, missing_assets
    from paths import engine_worker_path

    log("running --self-test", tag="selftest")
    _make_tray_icon("ready")
    text_injector.check_api()
    worker = engine_worker_path()
    assert worker.is_file(), f"worker.mjs missing at {worker}"
    missing = missing_assets(worker)
    assert not missing, f"missing assets: {missing}"
    node = find_node_executable()
    assert node, "node executable not found"

    root = tk.Tk()
    root.withdraw()
    try:
        hud = HUDOverlay(root)
        hud.show_listening("EN")
        hud.hide()
        sw = SettingsWindow(root, *(lambda *_a: None for _ in range(9)))
        sw.update("Ready", "auto", "right_ctrl", False, True, True, "سلام دنیا")
        sw.hide()
    finally:
        root.destroy()

    ready_ev = threading.Event()
    events: list[dict] = []

    def on_ev(ev: dict) -> None:
        events.append(ev)
        if ev.get("type") == "ready":
            ready_ev.set()

    client = EngineClient(on_event=on_ev)
    try:
        client.start()
        assert ready_ev.wait(timeout=20.0), f"engine did not reach ready: {events}"
    finally:
        client.stop()

    log(f"self-test PASSED (node={node}, worker={worker})", tag="selftest")
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        try:
            return _run_self_test()
        except Exception as exc:
            log(f"self-test FAILED:\n{traceback.format_exc()}", tag="selftest")
            try:
                sys.stderr.write(f"SELF-TEST FAILED: {exc}\n")
            except Exception:
                pass
            return 1
    try:
        _enable_dpi_awareness()
        # Create before acquiring the mutex so a second launch during startup
        # can leave a pending request before the Tk event loop is ready.
        signal = SettingsSignal()
        mutex = _acquire_single_instance()
        if mutex is None:
            log("another TinyWhisper instance is already running", tag="app")
            if not signal.request():
                _notify_already_running()
            signal.close()
            return 0
        try:
            app = TinyWhisperApp(signal)
            app.run()
        finally:
            signal.close()
        return 0
    except Exception as exc:
        _notify_fatal_error(exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
