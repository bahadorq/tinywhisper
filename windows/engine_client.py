"""Manages the warm persistent Node.js TinyASR + tinylid worker subprocess."""

from __future__ import annotations

import base64
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable

from paths import engine_worker_path, log, resource_root

LANGUAGE_MODES = (
    ("auto", "Auto (EN / FA)", "AUTO"),
    ("en", "English", "EN"),
    ("fa", "Persian (فارسی)", "FA"),
)


def language_label(mode: str) -> str:
    for code, label, _ in LANGUAGE_MODES:
        if code == mode:
            return label
    return "Auto (EN / FA)"


def language_badge(mode: str) -> str:
    for code, _, badge in LANGUAGE_MODES:
        if code == mode:
            return badge
    return "AUTO"


def find_node_executable() -> str | None:
    """Locate node.exe (or node) across common Windows/local install paths."""
    # Optional portable node.exe placed beside TinyWhisper.exe
    exe_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else resource_root()
    local_node = exe_dir / ("node.exe" if sys.platform == "win32" else "node")
    if local_node.is_file():
        return str(local_node)

    found = shutil.which("node")
    if found:
        return found

    if sys.platform == "win32":
        candidates = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs" / "node.exe",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "nodejs" / "node.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs" / "node.exe",
            Path(os.environ.get("NVM_SYMLINK", "")) / "node.exe",
            Path.home() / ".volta" / "bin" / "node.exe",
            Path.home() / "scoop" / "apps" / "nodejs" / "current" / "node.exe",
            Path.home() / "scoop" / "apps" / "nodejs-lts" / "current" / "node.exe",
        ]
    else:
        candidates = [
            Path.home() / ".local" / "bin" / "node",
            Path("/opt/homebrew/bin/node"),
            Path("/usr/local/bin/node"),
            Path("/usr/bin/node"),
        ]

    for path in candidates:
        if path and path.is_file():
            return str(path)
    return None


def missing_assets(worker_path: Path) -> list[str]:
    assets_dir = worker_path.parent / "assets"
    required = [
        "tinyasr-relaxed.wasm",
        "silero_vad.onnx.gz",
        "tinylid.bin.gz",
        "en-ru-uk.tzf.gz",
        "fa.tzf.gz",
    ]
    return [name for name in required if not (assets_dir / name).is_file()]


class EngineClient:
    """Thread-safe JSONL client for engine/worker.mjs."""

    def __init__(self, on_event: Callable[[dict], None]) -> None:
        self._on_event = on_event
        self._proc: subprocess.Popen[bytes] | None = None
        self._write_queue: queue.Queue[bytes | None] = queue.Queue()
        self._writer_thread: threading.Thread | None = None
        self._stdout_thread: threading.Thread | None = None
        self._stderr_thread: threading.Thread | None = None
        self._is_stopping = False
        self.is_ready = False

    def start(self) -> None:
        self.stop()
        self._is_stopping = False
        self.is_ready = False

        node_path = find_node_executable()
        if not node_path:
            self._emit_error(
                "Node.js 20+ not found. Install via: winget install OpenJS.NodeJS.LTS"
            )
            return

        worker_path = engine_worker_path()
        if not worker_path.is_file():
            self._emit_error(f"TinyASR worker script missing: {worker_path}")
            return

        missing = missing_assets(worker_path)
        if missing:
            self._emit_error(
                "Missing model assets (" + ", ".join(missing) + "). Run scripts\\download-models.ps1."
            )
            return

        creationflags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
        try:
            proc = subprocess.Popen(
                [node_path, str(worker_path)],
                cwd=str(worker_path.parent),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
                creationflags=creationflags,
            )
        except Exception as exc:
            self._emit_error(f"Failed to launch TinyASR engine: {exc}")
            return

        self._proc = proc
        self._write_queue = queue.Queue()
        self._writer_thread = threading.Thread(target=self._writer_loop, args=(proc, self._write_queue), daemon=True)
        self._stdout_thread = threading.Thread(target=self._stdout_loop, args=(proc,), daemon=True)
        self._stderr_thread = threading.Thread(target=self._stderr_loop, args=(proc,), daemon=True)
        self._writer_thread.start()
        self._stdout_thread.start()
        self._stderr_thread.start()
        log(f"started worker: {node_path} {worker_path}", tag="engine")

    def stop(self) -> None:
        self._is_stopping = True
        self.is_ready = False
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        # Never write to a potentially blocked stdin from the UI thread.
        self._write_queue.put_nowait(None)
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        def reap() -> None:
            proc.wait()
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe is not None:
                    pipe.close()
        threading.Thread(target=reap, daemon=True).start()

    def start_session(self, mode: str, session_id: int | None = None) -> None:
        self._send_json({"cmd": "start", "lang": mode, "sessionId": session_id})

    def push_audio(self, pcm_float32_bytes: bytes, session_id: int | None = None) -> None:
        b64 = base64.b64encode(pcm_float32_bytes).decode("ascii")
        self._send_json({"cmd": "audio", "pcm": b64, "sessionId": session_id})

    def finish_session(self, session_id: int | None = None) -> None:
        self._send_json({"cmd": "stop", "sessionId": session_id})

    def cancel_session(self, session_id: int | None = None) -> None:
        self._send_json({"cmd": "cancel", "sessionId": session_id})

    def _send_json(self, obj: dict) -> None:
        if self._proc is None or self._is_stopping:
            return
        if obj.get("sessionId") is None:
            obj.pop("sessionId", None)
        payload = (json.dumps(obj, separators=(",", ":")) + "\n").encode("utf-8")
        self._write_queue.put(payload)

    def _emit_error(self, message: str) -> None:
        log(message, tag="engine")
        self._on_event({"type": "error", "message": message})

    def _writer_loop(self, proc: subprocess.Popen[bytes], outgoing: queue.Queue[bytes | None]) -> None:
        stdin = proc.stdin
        if stdin is None:
            return
        while True:
            item = outgoing.get()
            if item is None or proc is not self._proc:
                break
            try:
                stdin.write(item)
                stdin.flush()
            except Exception as exc:
                if self._proc is proc:
                    self._emit_error(f"Engine pipe closed: {exc}")
                break

    def _stdout_loop(self, proc: subprocess.Popen[bytes]) -> None:
        stdout = proc.stdout
        if stdout is None:
            return
        try:
            for raw_line in iter(stdout.readline, b""):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line.decode("utf-8"))
                except Exception:
                    continue
                if isinstance(event, dict) and self._proc is proc:
                    if event.get("type") == "ready":
                        self.is_ready = True
                    self._on_event(event)
        except (ValueError, OSError):
            pass  # pipe closed during stop
        finally:
            if self._proc is proc:
                self.is_ready = False
            rc = proc.poll()
            if rc is None:
                try:
                    rc = proc.wait(timeout=0.5)
                except Exception:
                    rc = -1
            log(f"worker exited with status {rc}", tag="engine")
            if not self._is_stopping and self._proc is proc:
                self._on_event({"type": "exit", "status": rc})

    def _stderr_loop(self, proc: subprocess.Popen[bytes]) -> None:
        stderr = proc.stderr
        if stderr is None:
            return
        try:
            for raw_line in iter(stderr.readline, b""):
                msg = raw_line.decode("utf-8", errors="replace").strip()
                if msg:
                    log(f"worker stderr: {msg}", tag="engine")
        except (ValueError, OSError):
            pass
