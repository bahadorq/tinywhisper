# Glossary

- **TinyASR**: Lightweight on-device speech recognition engine (`dkaraush/tinyasr`, Apache 2.0) using quantized INT4 Zipformer models compiled to WebAssembly (`tinyasr-relaxed.wasm`).
- **tinylid**: Built-in 4-bit Whisper-tiny spoken language identification model running inside the same WASM binary as TinyASR. Used here in binary `en` vs `fa` mode.
- **Silero VAD**: Built-in voice activity detector (`silero_vad.onnx.gz`) bundled with TinyASR sessions to ignore silence and detect speech boundaries.
- **Voice Command (`0x0C / 0x00CF`)**: The HID consumer usage code emitted by the Apple Silicon MacBook Dictation / Microphone key (F5) for press and release events.
- **HUD Pill**: Non-activating floating `NSPanel` shown at the bottom center of the active screen during recording/processing without stealing keyboard focus.
- **BEP-20 (BNB Smart Chain)**: Token standard on BNB Smart Chain (`0x...` address). One address accepts BNB and BEP-20 tokens (e.g., USDT, USDC).
- **TRC-20 (TRON)**: Token standard on the TRON network (`T...` address). One address accepts TRX and TRC-20 tokens (e.g., USDT, USDC).
- **Solana (`SOL` / `SPL`)**: Solana network address (Base58 Ed25519 public key) accepting SOL and SPL tokens (e.g., USDT, USDC).
- **GitHub Pages (`docs/` on `main`)**: Static website hosting served directly from the `docs/` directory at `https://bahadorq.github.io/tinywhisper/` (using `.nojekyll`).
- **`FUNDING.yml`**: `.github/FUNDING.yml` config file enabling the native GitHub Sponsor button via a `custom:` link to the `#support` section on GitHub Pages.
