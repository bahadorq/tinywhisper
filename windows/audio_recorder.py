"""Captures 16 kHz mono float32 PCM in 80 ms chunks plus a final short chunk."""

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


class LinearResampler:
    """Keep one sample clock across callbacks, including fractional 44.1 kHz blocks."""

    def __init__(self, src_rate: int, dst_rate: int = TARGET_SAMPLE_RATE) -> None:
        self._src = src_rate
        self._dst = dst_rate
        self._offset = 0  # source index of the first retained sample
        self._emitted = 0
        self._pending = np.empty(0, dtype=np.float32)

    def push(self, samples: np.ndarray, *, final: bool = False) -> np.ndarray:
        samples = np.asarray(samples, dtype=np.float32)
        if self._src == self._dst:
            return samples
        block = np.concatenate((self._pending, samples))
        total = self._offset + block.size
        # Round the duration once across all callbacks. For upsampling, wait
        # for the next interpolation point unless we're at end of input.
        count = round(total * self._dst / self._src)
        if final and total:
            count = max(1, count)
        elif total:
            count = min(count, 1 + (total - 1) * self._dst // self._src)
        indices = np.arange(self._emitted, count, dtype=np.int64)
        positions = (indices * self._src - self._offset * self._dst) / self._dst
        result = np.interp(positions, np.arange(block.size), block) if indices.size else []
        self._emitted = count
        next_offset = min(total, count * self._src // self._dst)
        self._pending = block[next_offset - self._offset :].copy()
        self._offset = next_offset
        return np.asarray(result, dtype=np.float32)


def resample_linear(samples: np.ndarray, src_rate: int, dst_rate: int = TARGET_SAMPLE_RATE) -> np.ndarray:
    return LinearResampler(src_rate, dst_rate).push(samples, final=True)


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

    def flush(self) -> bytes:
        tail = self._pending.astype("<f4", copy=False).tobytes()
        self._pending = np.empty(0, dtype=np.float32)
        return tail


class AudioRecorder:
    """One capture session. The controller starts a fresh recorder per gesture."""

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
        self._cancelled = threading.Event()
        self._closed = threading.Event()
        self._on_drained: Callable[[], None] | None = None
        self.last_callback = 0.0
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
        if self._worker is not None:
            return self._stream is not None
        try:
            import sounddevice as sd
        except Exception as exc:
            self._on_error(f"Audio library unavailable (sounddevice): {exc}")
            return False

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
                        if self._cancelled.is_set() or self._closed.is_set():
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

        self.last_callback = time.monotonic()
        self._stream = stream
        self._worker = threading.Thread(target=self._process_loop, args=(chosen_rate,), daemon=True)
        self._worker.start()

        try:
            stream.start()
        except Exception as exc:
            self.stop()
            msg = f"Mic start failed: {exc}"
            log(msg, tag="audio")
            self._on_error(msg)
            return False

        log(f"recording started (src_rate={chosen_rate} Hz)", tag="audio")
        return True

    def finish(self, on_drained: Callable[[], None]) -> None:
        """End input and notify the controller after the last PCM write."""
        if self._stream is None:
            return
        self._on_drained = on_drained
        self._close_input()

    def stop(self) -> None:
        """Cancel immediately, including a pending drain."""
        if self._cancelled.is_set():
            return
        self._cancelled.set()
        self._audio_queue.put_nowait(None)
        self._close_input()

    def _close_input(self) -> None:
        stream = self._stream
        if stream is None:
            return
        self._stream = None

        def close() -> None:
            try:
                try:
                    if self._cancelled.is_set():
                        stream.abort()
                    else:
                        stream.stop(ignore_errors=False)
                finally:
                    stream.close(ignore_errors=False)
            except Exception as exc:
                if not self._cancelled.is_set():
                    self._on_error(f"Mic stop failed: {exc}")
                    self.stop()
            finally:
                # PortAudio has returned from the last in-flight callback.
                self._closed.set()
                if not self._cancelled.is_set():
                    self._audio_queue.put_nowait(None)

        # Device teardown can stall. Keep Tk's cancellation and watchdog live.
        threading.Thread(target=close, daemon=True).start()

    def _process_loop(self, src_rate: int) -> None:
        resampler = LinearResampler(src_rate)
        acc = ChunkAccumulator()
        try:
            while True:
                mono = self._audio_queue.get()
                if self._cancelled.is_set():
                    return
                final = mono is None
                samples = resampler.push(np.empty(0, dtype=np.float32) if final else mono, final=final)
                self._on_level(compute_level(samples))
                for chunk in acc.push(samples):
                    if self._cancelled.is_set():
                        return
                    self._on_chunk(chunk)
                if final:
                    tail = acc.flush()
                    if tail and not self._cancelled.is_set():
                        self._on_chunk(tail)
                    if not self._cancelled.is_set() and self._on_drained:
                        self._on_drained()
                    return
        except Exception as exc:
            if not self._cancelled.is_set():
                self._on_error(f"Audio processing failed: {exc}")
