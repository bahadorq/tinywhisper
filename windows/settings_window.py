"""Standalone control window for TinyWhisper on Windows (mirrors SettingsWindow.swift)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from engine_client import LANGUAGE_MODES, language_label
from hotkey_listener import TRIGGER_MODES, trigger_label
from paths import app_icon_path, is_rtl_text


class SettingsWindow:
    """Compact tkinter control window (closing hides it back to the system tray)."""

    def __init__(
        self,
        root: tk.Tk,
        on_language_changed: Callable[[str], None],
        on_trigger_changed: Callable[[str], None],
        on_startup_toggled: Callable[[bool], None],
        on_open_mic_settings: Callable[[], None],
        on_reload_keys: Callable[[], None],
        on_copy_last: Callable[[], None],
        on_restart_engine: Callable[[], None],
        on_support: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._root = root
        self._on_language_changed = on_language_changed
        self._on_trigger_changed = on_trigger_changed
        self._on_startup_toggled = on_startup_toggled
        self._on_open_mic_settings = on_open_mic_settings
        self._on_reload_keys = on_reload_keys
        self._on_copy_last = on_copy_last
        self._on_restart_engine = on_restart_engine
        self._on_support = on_support
        self._on_quit = on_quit

        self._win = tk.Toplevel(root)
        self._win.title("TinyWhisper")
        self._win.minsize(460, 0)
        self._win.resizable(False, False)
        self._win.protocol("WM_DELETE_WINDOW", self.hide)
        ico = app_icon_path()
        if ico is not None:
            try:
                self._win.iconbitmap(default=str(ico))
            except Exception:
                pass
        self._win.withdraw()

        self._status_var = tk.StringVar(value="Loading TinyASR…")
        self._lang_var = tk.StringVar(value=language_label("auto"))
        self._trigger_var = tk.StringVar(value=trigger_label("right_ctrl"))
        self._startup_var = tk.BooleanVar(value=False)
        self._mic_var = tk.StringVar(value="Mic: Checking…")
        self._hook_var = tk.StringVar(value="Keys: Checking…")
        self._tx_var = tk.StringVar(value="No transcript yet.")

        self._lang_map = {label: code for code, label, _ in LANGUAGE_MODES}
        self._trigger_map = {label: code for code, label in TRIGGER_MODES}

        self._build_ui()

    def _build_ui(self) -> None:
        pad = {"padx": 18, "pady": 6}
        root = ttk.Frame(self._win, padding=18)
        root.pack(fill="both", expand=True)

        ttk.Label(root, text="TinyWhisper — Local EN / FA Dictation", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(root, textvariable=self._status_var, foreground="#555555").pack(anchor="w", pady=(2, 12))

        # Language row
        lang_row = ttk.Frame(root)
        lang_row.pack(fill="x", pady=4)
        ttk.Label(lang_row, text="Language:", width=11).pack(side="left")
        lang_combo = ttk.Combobox(
            lang_row,
            textvariable=self._lang_var,
            values=[label for _, label, _ in LANGUAGE_MODES],
            state="readonly",
            width=30,
        )
        lang_combo.pack(side="left", fill="x", expand=True)
        lang_combo.bind("<<ComboboxSelected>>", self._handle_lang)

        # Shortcut row
        trig_row = ttk.Frame(root)
        trig_row.pack(fill="x", pady=4)
        ttk.Label(trig_row, text="Shortcut:", width=11).pack(side="left")
        trig_combo = ttk.Combobox(
            trig_row,
            textvariable=self._trigger_var,
            values=[label for _, label in TRIGGER_MODES],
            state="readonly",
            width=30,
        )
        trig_combo.pack(side="left", fill="x", expand=True)
        trig_combo.bind("<<ComboboxSelected>>", self._handle_trigger)

        ttk.Label(
            root,
            text="Quick tap (<0.35s) toggles hands-free. Hold (≥0.35s) records while held.\n"
                 "Right Ctrl avoids AltGr conflicts on international & Persian keyboards.",
            foreground="#666666",
            wraplength=415,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(4, 10))

        self._tray_hint = ttk.Label(
            root, wraplength=415, foreground="#555555",
            text="Closing keeps TinyWhisper running. Find the waveform by the clock "
                 "at the bottom right, under ^ if hidden, or reopen TinyWhisper from Start.",
        )
        self._tray_hint.pack(anchor="w", pady=(0, 10))

        # Start with Windows
        ttk.Checkbutton(
            root,
            text="Start TinyWhisper automatically with Windows",
            variable=self._startup_var,
            command=lambda: self._on_startup_toggled(bool(self._startup_var.get())),
        ).pack(anchor="w", pady=(0, 10))

        # Status & Permissions row
        perm_row = ttk.Frame(root)
        perm_row.pack(fill="x", pady=4)
        self._mic_lbl = ttk.Label(perm_row, textvariable=self._mic_var, font=("Segoe UI", 9, "bold"))
        self._mic_lbl.pack(side="left")
        ttk.Button(perm_row, text="Mic Settings", command=self._on_open_mic_settings).pack(side="left", padx=(8, 16))
        self._hook_lbl = ttk.Label(perm_row, textvariable=self._hook_var, font=("Segoe UI", 9, "bold"))
        self._hook_lbl.pack(side="left")
        ttk.Button(perm_row, text="Reload Keys", command=self._on_reload_keys).pack(side="left", padx=(8, 0))

        # Last transcript
        ttk.Label(root, text="Last transcript:", font=("Segoe UI", 9, "bold"), foreground="#555555").pack(anchor="w", pady=(12, 2))
        self._tx_lbl = ttk.Label(
            root,
            textvariable=self._tx_var,
            wraplength=415,
            justify="left",
            background="#F3F4F6",
            padding=8,
            relief="solid",
            borderwidth=1,
        )
        self._tx_lbl.pack(fill="x", pady=(0, 12))

        # Footer row
        footer = ttk.Frame(root)
        footer.pack(fill="x", side="bottom")
        ttk.Button(footer, text="Copy Last", command=self._on_copy_last).pack(side="left")
        ttk.Button(footer, text="Restart Engine", command=self._on_restart_engine).pack(side="left", padx=(6, 0))
        ttk.Button(footer, text="Support", command=self._on_support).pack(side="left", padx=(6, 0))
        ttk.Button(footer, text="Quit", command=self._on_quit).pack(side="right")

        del pad

    def _handle_lang(self, _event=None) -> None:
        code = self._lang_map.get(self._lang_var.get())
        if code:
            self._on_language_changed(code)

    def _handle_trigger(self, _event=None) -> None:
        code = self._trigger_map.get(self._trigger_var.get())
        if code:
            self._on_trigger_changed(code)

    def update(
        self,
        status: str,
        language_mode: str,
        trigger_mode: str,
        startup_enabled: bool,
        mic_ok: bool,
        hook_ok: bool,
        last_transcript: str,
    ) -> None:
        self._status_var.set(status)
        self._lang_var.set(language_label(language_mode))
        self._trigger_var.set(trigger_label(trigger_mode))
        self._startup_var.set(startup_enabled)
        self._mic_var.set("Mic: OK" if mic_ok else "Mic: Check")
        self._mic_lbl.configure(foreground="#15803D" if mic_ok else "#B45309")
        self._hook_var.set("Keys: OK" if hook_ok else "Keys: Off")
        self._hook_lbl.configure(foreground="#15803D" if hook_ok else "#B45309")

        if last_transcript:
            self._tx_var.set(last_transcript)
            if is_rtl_text(last_transcript):
                self._tx_lbl.configure(justify="right", anchor="e")
            else:
                self._tx_lbl.configure(justify="left", anchor="w")
        else:
            self._tx_var.set("No transcript yet.")
            self._tx_lbl.configure(justify="left", anchor="w")

    def tray_unavailable(self) -> None:
        self._tray_hint.configure(
            text="Tray icon unavailable. Minimize this window to the taskbar or reopen TinyWhisper from Start."
        )
        self._win.protocol("WM_DELETE_WINDOW", self._win.iconify)

    def show(self) -> None:
        self._win.update_idletasks()
        self._win.geometry("")
        self._win.deiconify()
        self._win.lift()
        self._win.focus_force()

    def hide(self) -> None:
        self._win.withdraw()
