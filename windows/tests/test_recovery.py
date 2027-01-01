"""Exercise the actual tray controller without creating a window or opening a mic."""

import queue
import sys
import unittest
import time
from pathlib import Path
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with patch.dict(sys.modules, {name: Mock() for name in ("tkinter", "hud_overlay", "settings_window", "audio_recorder")}):
    import app


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        c = self.c = app.TinyWhisperApp.__new__(app.TinyWhisperApp)
        c._root, c._engine, c._recorder, c._hud = Mock(), Mock(), Mock(), Mock()
        c._update_ui = Mock()
        c._session, c._generation, c._retries = 3, 2, 0
        c._destination = Mock()
        c._current_detected_lang = "EN"
        self.capture = patch.object(app.text_injector, "capture_destination", return_value=c._destination)
        self.capture_mock = self.capture.start()
        self.addCleanup(self.capture.stop)
        c._recording_toggled = True
        c._state = "recording"
        c._language_mode = "en"
        c._deadline = 0
        c._settings_signal = Mock()
        c._settings_signal.consume.return_value = False
        c._events = queue.Queue()
        c._level_dirty = False
        c._last_poll = c._recorder.last_callback = time.monotonic()
        self.recorder = c._recorder

    def test_crash_stops_capture_and_old_exit_is_ignored(self):
        self.c._handle_engine_event(2, {"type": "exit"})
        self.recorder.stop.assert_called_once()
        self.assertFalse(self.c._recording_toggled)
        self.assertEqual(self.c._state, "error")
        self.c._handle_engine_event(2, {"type": "exit"})
        self.c._root.after.assert_called_once()

    def test_missing_callback_cancels_without_restart(self):
        self.recorder.last_callback -= 4
        self.c._check_deadlines(time.monotonic())
        self.recorder.stop.assert_called_once()
        self.assertEqual(self.c._state, "ready")

    def test_hung_finish_retires_worker(self):
        self.c._finish_recording()
        self.c._last_poll = self.c._deadline
        self.c._check_deadlines(self.c._deadline)
        self.c._engine.stop.assert_called_once()
        self.assertEqual(self.c._deadline, 0)
        self.recorder.stop.assert_called_once()
        self.c._audio_drained(3)
        self.c._engine.finish_session.assert_not_called()

    def test_cancel_beats_queued_drain_and_late_drain_cannot_stop_next_session(self):
        self.c._finish_recording()
        drain = self.recorder.finish.call_args.args[0]
        self.c._post("cancel", None)
        drain()
        self.c._poll_events()
        self.c._engine.cancel_session.assert_called_once_with(3)
        self.c._session = 4
        self.c._state = "finishing"
        self.c._recorder = Mock()
        drain()
        self.c._poll_events()
        self.c._engine.finish_session.assert_not_called()

    def test_controller_sends_tail_before_engine_stop_on_immediate_release(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy unavailable")
        from audio_recorder import AudioRecorder

        sd = Mock()
        sd.query_devices.return_value = {"default_samplerate": 16000}
        c = self.c
        c._state = "ready"
        c._trigger_mode = "right_ctrl"
        with patch.dict(sys.modules, sounddevice=sd), patch.object(app, "AudioRecorder", AudioRecorder), \
             patch("audio_recorder.log"):
            c._handle_trigger_press()
            self.capture_mock.assert_called_once_with()
            self.assertIs(c._destination, self.capture_mock.return_value)
            self.addCleanup(c._recorder.stop)
            callback = sd.InputStream.call_args.kwargs["callback"]
            pcm = np.linspace(-1, 1, 1281, dtype="<f4").reshape(-1, 1)
            callback(pcm, len(pcm), None, None)
            c._press_start -= 1
            c._handle_trigger_release()
            c._recorder._worker.join(2)
            c._poll_events()
            self.assertEqual(c._engine.method_calls, [
                call.start_session("en", 4),
                call.push_audio(pcm[:-1].tobytes(), 4),
                call.push_audio(pcm[-1:].tobytes(), 4),
                call.finish_session(4),
            ])

    def test_bounded_restart_and_manual_override(self):
        self.c._engine_failed("error")
        delayed = self.c._root.after.call_args.args[1]
        self.c._generation += 1
        self.c._start_engine = Mock()
        delayed()
        self.c._start_engine.assert_not_called()
        self.c._retries = 3
        self.c._engine_failed("error")
        self.c._root.after.assert_called_once()

    @patch.object(app.text_injector, "insert_text")
    def test_only_current_finishing_session_pastes_once(self, paste):
        final = dict(type="final", sessionId=3, text="test")
        self.c._handle_engine_event(2, final)
        self.c._finish_recording()
        self.c._finish_recording()
        self.recorder.finish.assert_called_once()
        self.c._handle_engine_event(2, final)
        self.c._engine.finish_session.assert_not_called()
        paste.assert_not_called()
        drain = self.recorder.finish.call_args.args[0]
        drain()
        drain()
        self.c._poll_events()
        self.c._engine.finish_session.assert_called_once_with(3)
        self.c._handle_engine_event(1, final)
        self.c._handle_engine_event(2, dict(final, sessionId=2))
        paste.assert_not_called()
        self.c._handle_engine_event(2, final)
        self.c._handle_engine_event(2, final)
        paste.assert_called_once()
        self.assertEqual(paste.call_args.args[:2], ("test", self.c._destination))
        self.c._hud.show_done.assert_not_called()
        self.assertEqual(self.c._state, "sending")
        paste.call_args.args[2](None)
        self.c._poll_events()
        self.c._hud.show_done.assert_called_once()
        self.assertEqual(self.c._state, "ready")

    @patch.object(app.text_injector, "insert_text")
    def test_failure_retains_transcript_and_offers_manual_copy(self, paste):
        c = self.c
        c._state, c._recorder = "finishing", None
        c._handle_engine_event(2, dict(type="final", sessionId=3, text="می‌خواهم"))
        paste.call_args.args[2]("Input blocked")
        c._poll_events()
        self.assertEqual(c._state, "ready")
        self.assertEqual(c._last_transcript, "می‌خواهم")
        c._hud.show_done.assert_not_called()
        self.assertIn("Copy Last", c._hud.show_notice.call_args.args[0])
        with patch.object(app.text_injector, "set_clipboard_text", return_value=False) as copy:
            c._post("copy_last", None)
            c._poll_events()
            copy.assert_called_once_with("می‌خواهم", c._root.winfo_id())
            self.assertIn("Copy failed", c._hud.show_notice.call_args.args[0])
            c._root.clipboard_clear.assert_not_called()

    @patch.object(app.text_injector, "insert_text")
    def test_cancel_and_timeout_invalidate_pending_dispatch(self, paste):
        for cancel in (False, True):
            c = self.c
            target = c._destination = Mock()
            c._state, c._recorder = "finishing", None
            c._handle_engine_event(2, dict(type="final", sessionId=3, text="test"))
            if cancel:
                c._cancel_recording()
            else:
                c._check_deadlines(c._deadline)
                self.assertIn("Copy Last", c._last_stats)
            target.cancelled.set.assert_called_once()
            paste.call_args.args[2](None)
            c._poll_events()
            c._hud.show_done.assert_not_called()
            self.assertEqual(c._state, "ready")
            c._engine.stop.assert_not_called()

    @patch.object(app.text_injector, "insert_text")
    def test_cancel_or_suspend_discards_late_final(self, paste):
        self.c._finish_recording()
        self.c._last_poll -= 5
        self.c._check_deadlines(time.monotonic())
        self.c._handle_engine_event(2, dict(type="final", sessionId=3, text="old"))
        paste.assert_not_called()


class WorkerSessionTests(unittest.TestCase):
    def test_stale_stop_and_audio_cannot_end_new_session(self):
        from engine_client import EngineClient, find_node_executable, missing_assets
        from paths import engine_worker_path
        if not find_node_executable() or missing_assets(engine_worker_path()):
            self.skipTest("Node or model assets unavailable")
        events = queue.Queue()
        engine = EngineClient(events.put)
        try:
            engine.start()
            self.assertEqual(events.get(timeout=15)["type"], "ready")
            engine.start_session("en", 1)
            engine.cancel_session(1)
            engine.start_session("fa", 2)
            engine.push_audio(bytes(5120), 1)
            engine.finish_session(1)
            engine.push_audio(bytes(5120), 2)
            engine.finish_session(2)
            while True:
                event = events.get(timeout=5)
                if event["type"] == "final":
                    break
                self.assertEqual(event["type"], "lang")
            self.assertEqual((event["sessionId"], event["lang"]), (2, "fa"))
            self.assertAlmostEqual(event["durationSec"], 0.08)
        finally:
            engine.stop()


class TrayDiscoveryTests(unittest.TestCase):
    def test_second_launch_requests_settings_without_second_worker(self):
        with patch.object(app, "SettingsSignal") as signal, \
             patch.object(app, "_acquire_single_instance", return_value=None), \
             patch.object(app, "TinyWhisperApp") as controller, \
             patch.object(app, "_notify_already_running") as fallback:
            self.assertEqual(app.main(), 0)
            signal.return_value.request.assert_called_once()
            controller.assert_not_called()
            fallback.assert_not_called()

    def test_tray_unavailable_shows_window(self):
        c = app.TinyWhisperApp.__new__(app.TinyWhisperApp)
        c._settings, c._tray = Mock(), Mock(visible=True)
        c._check_tray()
        c._settings.show.assert_not_called()
        c._tray.visible = False
        c._check_tray()
        c._settings.tray_unavailable.assert_called_once()
        c._settings.show.assert_called_once()

    @unittest.skipUnless(sys.platform == "win32", "Windows event API")
    def test_settings_request_delivered_once(self):
        import uuid
        name = "Local\\TinyWhisperTest" + uuid.uuid4().hex
        first, second = app.SettingsSignal(name), app.SettingsSignal(name)
        try:
            self.assertTrue(second.request())
            self.assertTrue(first.consume())
            self.assertFalse(first.consume())
        finally:
            second.close()
            first.close()
