"""Captures microphone audio at 16 kHz mono float32 PCM (80 ms chunks)."""

from __future__ import annotations

import math
import queue
import threading
import time
from typing import Callable

import numpy as np

from paths import log

TARGET_SAMPLE_RATE = 16_000
CHUNK_SAMPLES = 1280  # 80 ms at 16 kHz


def resample_linear(samples: np.ndarray, src_rate: int, dst_rate: int = TARGET_SAMPLE_RATE) -> np.ndarray:
    """Fast mono float32 linear resampler used when a mic rejects native 16 kHz."""
    if src_rate == dst_rate or samples.size == 0:
        return np.asarray(samples, dtype=np.float32)
    out_len = max(1, int(round(samples.size * (dst_rate / float(src_rate)))))
    src_idx = np.linspace(0.0, samples.size - 1, out_len, dtype=np.float64)
    return np.interp(src_idx, np.arange(samples.size, dtype=np.float64), samples).astype(np.float32)


def compute_level(samples: np.ndarray) -> float:
    """Map roughly -55 dBFS .. -10 dBFS RMS to 0.0 .. 1.0."""
    if samples.size == 0:
        return 0.0
    rms = float(np.sqrt(np.mean(samples * samples)))
    db = 20.0 * math.log10(max(rms, 1e-6))
    return max(0.0, min(1.0, (db + 55.0) / 45.0))


class ChunkAccumulator:
    """Buffers variable-sized float32 callbacks into fixed 1280-sample chunks."""

    def __init__(self, chunk_size: int = CHUNK_SAMPLES) -> None:
        self.chunk_size = chunk_size
        self._pending = np.empty(0, dtype=np.float32)

    def push(self, samples: np.ndarray) -> list[bytes]:
        arr = np.asarray(samples, dtype=np.float32).reshape(-1)
        if arr.size == 0:
            return []
        self._pending = np.concatenate((self._pending, arr)) if self._pending.size else arr.copy()
        out: list[bytes] = []
        while self._pending.size >= self.chunk_size:
            chunk = self._pending[: self.chunk_size]
            self._pending = self._pending[self.chunk_size :]
            out.append(chunk.astype("<f4", copy=False).tobytes())
        return out

    def reset(self) -> None:
        self._pending = np.empty(0, dtype=np.float32)


class AudioRecorder:
    """Low-latency microphone capture using sounddevice (PortAudio / WASAPI)."""

    def __init__(
        self,
        on_chunk: Callable[[bytes], None],
        on_level: Callable[[float], None],
        on_error: Callable[[str], None],
    ) -> None:
        self._on_chunk = on_chunk
        self._on_level = on_level
        self._on_error = on_error
        self._stream = None
        self._is_recording = False
        self.last_callback = 0.0
        self._src_rate = TARGET_SAMPLE_RATE
        self._acc = ChunkAccumulator(CHUNK_SAMPLES)
        self._audio_queue: queue.Queue[np.ndarray | None] = queue.Queue()
        self._worker: threading.Thread | None = None

    @staticmethod
    def has_input_device() -> bool:
        try:
            import sounddevice as sd

            info = sd.query_devices(kind="input")
            return bool(info and int(info.get("max_input_channels", 0)) > 0)
        except Exception:
            return False

    def start(self) -> bool:
        if self._is_recording:
            return True
        try:
            import sounddevice as sd
        except Exception as exc:
            self._on_error(f"Audio library unavailable (sounddevice): {exc}")
            return False

        self._acc.reset()
        self._audio_queue = queue.Queue()
        stream = None
        chosen_rate = TARGET_SAMPLE_RATE

        # Prefer native 16 kHz mono; fall back to device default rate and resample.
        attempts: list[int] = [TARGET_SAMPLE_RATE]
        try:
            dev = sd.query_devices(kind="input")
            default_rate = int(round(float(dev.get("default_samplerate", 48_000))))
            if default_rate != TARGET_SAMPLE_RATE and default_rate > 0:
                attempts.append(default_rate)
        except Exception:
            pass

        last_err: Exception | None = None
        for rate in attempts:
            for ch in (1, 2):
                try:
                    blocksize = max(256, int(round(rate * 0.064)))

                    def callback(indata, frames, time_info, status) -> None:
                        if not self._is_recording:
                            return
                        self.last_callback = time.monotonic()
                        if indata.ndim == 2 and indata.shape[1] > 1:
                            mono = np.mean(indata, axis=1, dtype=np.float32)
                        else:
                            mono = np.array(indata[:, 0], dtype=np.float32, copy=True)
                        self._audio_queue.put_nowait(mono)

                    stream = sd.InputStream(
                        samplerate=rate,
                        channels=ch,
                        dtype="float32",
                        blocksize=blocksize,
                        callback=callback,
                    )
                    chosen_rate = rate
                    break
                except Exception as exc:
                    last_err = exc
                    stream = None
            if stream is not None:
                break

        if stream is None:
            msg = f"Mic start failed: {last_err or 'No active input device found.'}"
            log(msg, tag="audio")
            self._on_error(msg)
            return False

        self._src_rate = chosen_rate
        self.last_callback = time.monotonic()
        self._is_recording = True
        self._stream = stream
        self._worker = threading.Thread(target=self._process_loop, daemon=True)
        self._worker.start()

        try:
            stream.start()
        except Exception as exc:
            self.stop()
            msg = f"Mic start failed: {exc}"
            log(msg, tag="audio")
            self._on_error(msg)
            return False

        log(f"recording started (src_rate={self._src_rate} Hz)", tag="audio")
        return True

    def stop(self) -> None:
        if not self._is_recording:
            return
        self._is_recording = False
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.abort()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass
        self._audio_queue.put(None)
        self._on_level(0.0)
        log("recording stopped", tag="audio")

    def _process_loop(self) -> None:
        while True:
            mono = self._audio_queue.get()
            if mono is None:
                break
            if self._src_rate != TARGET_SAMPLE_RATE:
                mono = resample_linear(mono, self._src_rate, TARGET_SAMPLE_RATE)
            self._on_level(compute_level(mono))
            for chunk_bytes in self._acc.push(mono):
                if not self._is_recording:
                    return
                self._on_chunk(chunk_bytes)
