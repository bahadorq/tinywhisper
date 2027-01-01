"""Exercise the actual Windows recorder using synthetic PortAudio callbacks."""

import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from audio_recorder import AudioRecorder, CHUNK_SAMPLES


@unittest.skipIf(np is None, "numpy unavailable")
class AudioFinishTests(unittest.TestCase):
    def setUp(self):
        self.sd = Mock()
        for stub in (patch("audio_recorder.log"), patch.dict(sys.modules, sounddevice=self.sd)):
            stub.start()
            self.addCleanup(stub.stop)

    def start(self, rate=16000, channels=1, level=None):
        stream = Mock()
        self.sd.query_devices.return_value = {"default_samplerate": rate}

        def open_input(**kwargs):
            if kwargs["samplerate"] != rate or kwargs["channels"] != channels:
                raise ValueError("unsupported format")
            stream.callback = kwargs["callback"]
            return stream

        self.sd.InputStream.side_effect = open_input
        self.chunks, self.errors = [], []
        self.rec = AudioRecorder(self.chunks.append, level or Mock(), self.errors.append)
        self.addCleanup(self.rec.stop)
        self.assertTrue(self.rec.start(), self.errors)
        self.stream = stream
        self.drained = threading.Event()

    def feed(self, samples):
        data = samples.reshape(-1, 1) if samples.ndim == 1 else samples
        self.stream.callback(data, len(data), None, None)

    def finish(self):
        self.rec.finish(self.drained.set)
        self.assertTrue(self.drained.wait(2), self.errors)
        self.rec._worker.join(2)
        self.assertFalse(self.rec._worker.is_alive())
        self.assertEqual(self.errors, [])
        self.stream.stop.assert_called_once()
        self.stream.close.assert_called_once()
        return np.frombuffer(b"".join(self.chunks), dtype="<f4")

    def test_immediate_finish_preserves_exact_pcm_and_emits_no_empty_frame(self):
        for n in (0, 1, 1279, 1280, 1281, 5 * CHUNK_SAMPLES + 77):
            with self.subTest(samples=n):
                self.start()
                original = np.linspace(-1, 1, n, dtype=np.float32)
                data = original.copy()
                self.feed(data)
                data.fill(0)  # PortAudio can reuse its memory immediately.
                np.testing.assert_array_equal(self.finish(), original)
                full, tail = divmod(n, CHUNK_SAMPLES)
                sizes = [CHUNK_SAMPLES] * full + ([tail] if tail else [])
                self.assertEqual([len(c) // 4 for c in self.chunks], sizes)

    def test_backlog_and_last_callback_during_stop_arrive_before_drain(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        self.start(level=lambda _: gate.wait(3))
        blocks = [np.full(n, i, np.float32) for i, n in enumerate((500, 2700, 6017, 95))]
        for block in blocks[:-1]:
            self.feed(block)
        self.stream.stop.side_effect = lambda **_: self.feed(blocks[-1])
        self.rec.finish(self.drained.set)
        self.assertTrue(self.rec._closed.wait(2))
        self.assertFalse(self.drained.is_set())
        self.feed(np.ones(555, np.float32))  # stale callback after close
        gate.set()
        np.testing.assert_array_equal(self.finish(), np.concatenate(blocks))

    def test_resampling_matches_whole_session_clock_across_uneven_stereo_blocks(self):
        for rate in (44100, 48000):
            with self.subTest(rate=rate):
                self.start(rate, channels=2)
                blocks = [round(rate * 0.064)] * 100 + [1, 4, 137, 223, 7, 1]
                samples = np.sin(np.arange(sum(blocks)) * 0.05).astype(np.float32)
                for part in np.split(samples, np.cumsum(blocks)[:-1]):
                    self.feed(np.column_stack((part, np.zeros_like(part))))
                actual = self.finish()
                positions = np.arange(round(len(samples) * 16000 / rate)) * rate / 16000
                expected = np.interp(positions, np.arange(len(samples)), samples / 2)
                np.testing.assert_allclose(actual, expected, atol=1e-6)

    def test_cancel_while_processing_drops_backlog_and_tail(self):
        gate, busy = threading.Event(), threading.Event()
        self.addCleanup(gate.set)

        def slow_level(_):
            busy.set()
            gate.wait(3)

        self.start(level=slow_level)
        self.feed(np.ones(5000, np.float32))
        self.assertTrue(busy.wait(2))
        self.feed(np.ones(100, np.float32))
        self.rec.finish(self.drained.set)
        self.assertTrue(self.rec._closed.wait(2))
        self.rec.stop()
        gate.set()
        self.rec._worker.join(2)
        self.assertFalse(self.rec._worker.is_alive())
        self.assertEqual(self.chunks, [])
        self.assertFalse(self.drained.is_set())

    def test_cancel_during_stalled_device_stop_does_not_wait_or_finish(self):
        gate, closing = threading.Event(), threading.Event()
        self.addCleanup(gate.set)
        self.start()

        def slow_stop(**kwargs):
            closing.set()
            gate.wait(3)

        self.stream.stop.side_effect = slow_stop
        self.feed(np.ones(777, np.float32))
        self.rec.finish(self.drained.set)
        self.assertTrue(closing.wait(2))
        self.rec.stop()
        self.rec._worker.join(2)
        self.assertFalse(self.rec._worker.is_alive())
        self.assertFalse(self.rec._closed.is_set())
        gate.set()
        self.assertTrue(self.rec._closed.wait(2))
        self.assertEqual(self.chunks, [])
        self.assertFalse(self.drained.is_set())

    def test_failed_stop_closes_input_and_reports_error_without_drain(self):
        self.start()
        self.stream.stop.side_effect = RuntimeError("device lost")
        self.feed(np.ones(777, np.float32))
        self.rec.finish(self.drained.set)
        self.assertTrue(self.rec._closed.wait(2))
        self.rec._worker.join(2)
        self.stream.close.assert_called_once()
        self.assertIn("device lost", self.errors[0])
        self.assertEqual(self.chunks, [])
        self.assertFalse(self.drained.is_set())

    def test_twenty_rapid_sessions_ignore_older_callbacks(self):
        old = []
        for sid in range(20):
            self.start()
            for callback in old:
                callback(np.ones((1280, 1), np.float32), 1280, None, None)
            old.append(self.stream.callback)
            block = np.full(1281, sid / 20, np.float32)
            self.feed(block)
            np.testing.assert_array_equal(self.finish(), block)
