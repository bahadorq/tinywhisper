"""Shared paths, logging, config persistence, and text helpers for TinyWhisper Windows."""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APP_NAME = "TinyWhisper"
SUPPORT_URL = "https://bahadorq.github.io/tinywhisper/#support"

# Matches Arabic / Persian / Hebrew / presentation forms for RTL alignment.
_RTL_RE = re.compile(r"[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]")
_LOG_LOCK = threading.Lock()


def is_rtl_text(text: str) -> bool:
    """Return True when text contains RTL characters (Persian/Arabic/Hebrew)."""
    return bool(_RTL_RE.search(text or ""))


def app_dir() -> Path:
    """Return directory containing TinyWhisper.exe (frozen) or windows/ (source)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_root() -> Path:
    """Return project root when running from source, or PyInstaller bundle dir."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent


def app_icon_path() -> Path | None:
    """Locate tinywhisper.ico for window/taskbar branding if present."""
    candidates = [
        app_dir() / "tinywhisper.ico",
        resource_root() / "tinywhisper.ico",
        app_dir() / "assets" / "tinywhisper.ico",
        resource_root() / "windows" / "assets" / "tinywhisper.ico",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def engine_worker_path() -> Path:
    """Locate engine/worker.mjs relative to installed app, frozen bundle, or source tree."""
    candidates = [
        app_dir() / "engine" / "worker.mjs",
        resource_root() / "engine" / "worker.mjs",
        Path(__file__).resolve().parent / "engine" / "worker.mjs",
        Path.cwd() / "engine" / "worker.mjs",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def config_dir() -> Path:
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / APP_NAME
    return Path.home() / ".config" / "tinywhisper"


def config_file() -> Path:
    return config_dir() / "windows-config.json"


def log_file() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / APP_NAME / "TinyWhisper.log"
    return Path.home() / ".config" / "tinywhisper" / "TinyWhisper.log"


def log(message: str, tag: str = "") -> None:
    prefix = f"[{tag}] " if tag else ""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = f"[{ts}] {prefix}{message}\n"
    if "--debug" in sys.argv:
        try:
            sys.stderr.write(line)
            sys.stderr.flush()
        except Exception:
            pass
    path = log_file()
    with _LOG_LOCK:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(line)
        except Exception:
            pass


DEFAULT_CONFIG: dict[str, Any] = {
    "languageMode": "auto",
    "triggerMode": "right_ctrl",
}


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    path = config_file()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cfg.update(raw)
    except Exception:
        pass
    if cfg.get("languageMode") not in ("auto", "en", "fa"):
        cfg["languageMode"] = "auto"
    if cfg.get("triggerMode") not in ("right_ctrl", "right_alt", "alt_space", "f5"):
        cfg["triggerMode"] = "right_ctrl"
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    path = config_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except Exception as exc:
        log(f"failed to save config: {exc}", tag="config")
