# Glossary

- **TinyASR**: Lightweight on-device speech recognition engine (`dkaraush/tinyasr`) using quantized INT4 Zipformer models compiled to WebAssembly (`tinyasr-relaxed.wasm`).
- **tinylid**: Built-in 4-bit Whisper-tiny spoken language identification model running inside the same WASM binary as TinyASR. Used here in binary `en` vs `fa` mode.
- **Silero VAD**: Built-in voice activity detector (`silero_vad.onnx.gz`) bundled with TinyASR sessions to ignore silence and detect speech boundaries.
- **Voice Command (`0x0C / 0x00CF`)**: The HID consumer usage code emitted by the Apple Silicon MacBook Dictation / Microphone key (F5) for press and release events.
- **HUD Pill**: Non-activating floating `NSPanel` shown at the bottom center of the active screen during recording/processing without stealing keyboard focus.
