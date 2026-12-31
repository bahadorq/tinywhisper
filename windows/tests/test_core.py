"""Cross-platform unit + engine protocol tests for TinyWhisper Windows client."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

WIN_DIR = Path(__file__).resolve().parent.parent
if str(WIN_DIR) not in sys.path:
    sys.path.insert(0, str(WIN_DIR))

if np is not None:
    from audio_recorder import CHUNK_SAMPLES, TARGET_SAMPLE_RATE, ChunkAccumulator, compute_level, resample_linear
else:
    CHUNK_SAMPLES = 1280
    TARGET_SAMPLE_RATE = 16_000

from engine_client import EngineClient, find_node_executable, missing_assets
from hotkey_listener import TriggerMatcher
from paths import engine_worker_path, is_rtl_text, load_config, save_config


class TestTriggerMatcher(unittest.TestCase):
    def test_right_ctrl_press_release_and_repeat(self):
        m = TriggerMatcher("right_ctrl")
        self.assertEqual(m.feed(TriggerMatcher.VK_LCONTROL, True), (None, False))
        self.assertEqual(m.feed(TriggerMatcher.VK_RCONTROL, True), ("press", False))
        self.assertEqual(m.feed(TriggerMatcher.VK_RCONTROL, True), (None, False))
        self.assertEqual(m.feed(TriggerMatcher.VK_RCONTROL, False), ("release", False))
        self.assertEqual(m.feed(TriggerMatcher.VK_RCONTROL, False), (None, False))

    def test_injected_events_ignored(self):
        m = TriggerMatcher("right_ctrl")
        self.assertEqual(m.feed(TriggerMatcher.VK_RCONTROL, True, is_injected=True), (None, False))
        self.assertFalse(m.is_pressed)

    def test_right_alt(self):
        m = TriggerMatcher("right_alt")
        self.assertEqual(m.feed(TriggerMatcher.VK_LMENU, True), (None, False))
        self.assertEqual(m.feed(TriggerMatcher.VK_RMENU, True), ("press", False))
        self.assertEqual(m.feed(TriggerMatcher.VK_RMENU, False), ("release", False))

    def test_f5_suppresses_and_swallows_repeats(self):
        m = TriggerMatcher("f5")
        self.assertEqual(m.feed(TriggerMatcher.VK_F5, True), ("press", True))
        self.assertEqual(m.feed(TriggerMatcher.VK_F5, True), (None, True))
        self.assertEqual(m.feed(TriggerMatcher.VK_F5, False), ("release", True))

    def test_alt_space_suppresses_and_releases_on_alt_up(self):
        m = TriggerMatcher("alt_space")
        self.assertEqual(m.feed(TriggerMatcher.VK_SPACE, True), (None, False))
        self.assertEqual(m.feed(TriggerMatcher.VK_LMENU, True), (None, False))
        self.assertEqual(m.feed(TriggerMatcher.VK_SPACE, True), ("press", True))
        self.assertEqual(m.feed(TriggerMatcher.VK_SPACE, True), (None, True))
        self.assertEqual(m.feed(TriggerMatcher.VK_LMENU, False), ("release", False))


@unittest.skipIf(np is None, "numpy not installed in this Python environment")
class TestAudioHelpers(unittest.TestCase):
    def test_chunk_accumulator_exact_sizes(self):
        acc = ChunkAccumulator(CHUNK_SAMPLES)
        self.assertEqual(acc.push(np.zeros(500, dtype=np.float32)), [])
        chunks = acc.push(np.ones(2200, dtype=np.float32))
        self.assertEqual(len(chunks), 2)
        for ch in chunks:
            self.assertEqual(len(ch), CHUNK_SAMPLES * 4)

    def test_resample_48k_to_16k(self):
        src = np.linspace(-0.5, 0.5, 4800, dtype=np.float32)
        out = resample_linear(src, 48_000, TARGET_SAMPLE_RATE)
        self.assertEqual(out.dtype, np.float32)
        self.assertEqual(len(out), 1600)

    def test_compute_level_bounds(self):
        self.assertEqual(compute_level(np.zeros(1600, dtype=np.float32)), 0.0)
        loud = np.full(1600, 0.8, dtype=np.float32)
        self.assertGreater(compute_level(loud), 0.9)
        self.assertLessEqual(compute_level(loud), 1.0)


class TestPathsAndConfig(unittest.TestCase):
    def test_rtl_detection_with_persian_zwnj(self):
        self.assertTrue(is_rtl_text("سلام می‌خواهم تست کنم"))
        self.assertFalse(is_rtl_text("Hello world 123"))

    def test_config_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"APPDATA": tmp}):
                cfg = load_config()
                self.assertEqual(cfg["languageMode"], "auto")
                self.assertEqual(cfg["triggerMode"], "right_ctrl")
                save_config({"languageMode": "fa", "triggerMode": "right_alt"})
                reloaded = load_config()
                self.assertEqual(reloaded["languageMode"], "fa")
                self.assertEqual(reloaded["triggerMode"], "right_alt")
                save_config({"languageMode": "bogus", "triggerMode": "bad"})
                clamped = load_config()
                self.assertEqual(clamped["languageMode"], "auto")
                self.assertEqual(clamped["triggerMode"], "right_ctrl")


class TestEngineClientIntegration(unittest.TestCase):
    def test_boots_real_worker_and_handles_silent_session(self):
        worker = engine_worker_path()
        if not find_node_executable() or missing_assets(worker):
            self.skipTest("Node.js or engine/assets not present")

        events: list[dict] = []
        ready_ev = threading.Event()
        final_ev = threading.Event()

        def on_event(ev: dict) -> None:
            events.append(ev)
            if ev.get("type") == "ready":
                ready_ev.set()
            elif ev.get("type") == "final":
                final_ev.set()

        client = EngineClient(on_event=on_event)
        try:
            client.start()
            self.assertTrue(ready_ev.wait(timeout=15.0), f"engine did not become ready: {events}")
            self.assertTrue(client.is_ready)

            client.start_session("auto")
            silence = bytes(CHUNK_SAMPLES * 4)
            client.push_audio(silence)
            client.finish_session()
            self.assertTrue(final_ev.wait(timeout=10.0), f"no final event received: {events}")
            finals = [e for e in events if e.get("type") == "final"]
            self.assertEqual(len(finals), 1)
            self.assertEqual(finals[0].get("text", ""), "")
        finally:
            client.stop()


class TestWindowsUIConstruction(unittest.TestCase):
    def test_settings_window_and_hud_construct_and_update(self):
        try:
            import tkinter as tk
        except Exception as exc:
            self.skipTest(f"tkinter unavailable: {exc}")

        from hud_overlay import HUDOverlay
        from settings_window import SettingsWindow

        try:
            root = tk.Tk()
        except Exception as exc:
            self.skipTest(f"display unavailable for Tk: {exc}")

        root.withdraw()
        try:
            hud = HUDOverlay(root)
            hud.show_listening("EN", toggled=False, trigger_name="Right Ctrl")
            hud.update_partial("سلام می‌خواهم تست کنم", "FA")
            hud.update_level(0.75)
            hud.show_processing("FA")
            hud.show_done("Done", "FA", duration_ms=10)
            hud.show_notice("Notice", duration_ms=10)
            hud.hide()

            sw = SettingsWindow(root, *(lambda *_a: None for _ in range(9)))
            sw.update(
                status="Ready",
                language_mode="auto",
                trigger_mode="right_ctrl",
                startup_enabled=False,
                mic_ok=True,
                hook_ok=True,
                last_transcript="سلام دنیا",
            )
            sw.hide()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
