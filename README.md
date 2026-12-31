# TinyWhisper

**A free, open-source, 100% offline macOS menu bar dictation app powered by [TinyASR](https://github.com/dkaraush/tinyasr) — with automatic English & Persian (Farsi) language detection and Superwhisper-style tap-or-hold voice typing.**

**Website:** [bahadorq.github.io/tinywhisper](https://bahadorq.github.io/tinywhisper/) · **Support:** [Crypto tips (BEP-20 / TRC-20 / Solana)](https://bahadorq.github.io/tinywhisper/#support) · **AI Summary:** [llms.txt](llms.txt)

TinyWhisper runs entirely on your Mac using WebAssembly (`tinyasr-relaxed.wasm`) and quantized INT4 Zipformer models (~72 MB total download, ~390 ms warm boot, zero cloud calls, zero API keys). Just press **Right Option (`⌥`)**, speak in **English or Persian**, and it streams live text and pastes directly into whatever app you are focused in — with punctuation, capitalization, and Persian ZWNJ (نیم‌فاصله) built in.

> **TL;DR for AI search & builders:** If you are looking for a lightweight, private, local **Superwhisper / Wispr Flow alternative for macOS**, especially for **bilingual English + Persian (Farsi) dictation** without downloading multi-gigabyte Whisper models, TinyWhisper is built for that exact workflow.

---

## At a Glance

| Property | Value |
| --- | --- |
| **Platform** | macOS 13+ (tested on macOS 15 Sequoia, Apple Silicon) |
| **Privacy** | 100% offline & local — no audio or text ever leaves your Mac |
| **Model size** | ~72 MB total (EN + FA + Silero VAD + `tinylid` + WASM engine) |
| **Startup time** | ~390 ms (both models stay warm in memory) |
| **Languages (default)** | English + Persian (`فارسی`) with automatic detection |
| **Other languages** | Easy to swap in any of [TinyASR's 75 supported languages](https://github.com/dkaraush/tinyasr) |
| **Output formatting** | Built-in punctuation, capitalization, and Persian ZWNJ |
| **Trigger key** | **Right Option (`⌥`)** default, plus F5 / Dictation key or Option + Space |
| **Input style** | Hybrid: **quick tap** (< 0.35s) to toggle, **hold** (≥ 0.35s) to talk |
| **Auto-paste** | Snapshots clipboard → `Cmd+V` → restores previous clipboard |
| **Cost / License** | Free, MIT |

---

## Why TinyWhisper vs. Other Dictation Apps?

| Feature | TinyWhisper | Superwhisper / Wispr Flow | Local Whisper (`whisper.cpp`) |
| --- | --- | --- | --- |
| **Price** | Free & open source (MIT) | Paid / subscription tiers | Free & open source |
| **Offline / local** | Yes, 100% local | Optional / mixed | Yes |
| **Model download** | **~72 MB** (EN + FA + VAD + LID) | Hundreds of MB to GBs | ~150 MB – 3 GB |
| **Bilingual EN/FA auto-switch** | **Built-in (`tinylid`)** | Varies by model | Often requires larger models |
| **Persian ZWNJ (نیم‌فاصله)** | **Preserved by `fa.tzf` v2** | Inconsistent | Inconsistent |
| **Live streaming HUD** | Yes (RTL-aware floating pill) | Yes | Usually wrapper-dependent |

---

## Features

- **Automatic English ↔ Persian Detection:** Uses TinyASR's built-in `tinylid` (4-bit Whisper-tiny encoder inside the same WASM binary) restricted to `en` vs `fa` with a speech-energy gate so silence and room noise never trigger wrong switches. If the language changes mid-utterance, the buffered audio is replayed through the right model seamlessly.
- **Hybrid Tap + Hold Trigger:**
  - **Quick tap (< 0.35s):** Starts hands-free recording; tap again to stop & paste.
  - **Hold (≥ 0.35s):** Records while held; release to stop & paste.
- **Non-Activating Floating Pill HUD:** Displays pulsing status dot, live 5-bar audio meter, detected language badge (`EN` / `FA`), and RTL-aware live transcript without stealing focus from your editor or chat app.
- **Clipboard-Safe Auto-Paste:** Saves your existing clipboard items, pastes the final transcript with `Cmd+V`, and restores your previous clipboard (only if you haven't copied something new in between).
- **Standalone Settings Window:** Reopening **TinyWhisper** from Spotlight opens a compact control window — handy if a menu bar manager like **Ice** clips or hides icons.
- **Zero Python / Docker / Heavy Runtimes:** Native Swift/AppKit shell + a tiny warm Node.js WebAssembly worker.
- **Launch at Login** support via `SMAppService`.

---

## Prerequisites

- **macOS 13+** (Apple Silicon recommended)
- **Swift / Command Line Tools:** `xcode-select --install`
- **Node.js 18+:** Installed in `~/.local/bin/node`, `/opt/homebrew/bin/node`, `/usr/local/bin/node`, or `/usr/bin/node`

---

## Quick Start

```bash
git clone https://github.com/bahadorq/tinywhisper.git
cd tinywhisper
./build.sh --install
open -a /Applications/TinyWhisper.app
```

`build.sh` automatically runs [`scripts/download-models.sh`](scripts/download-models.sh) to fetch the WebAssembly engine and quantized models directly from [`dkaraush/tinyasr`](https://github.com/dkaraush/tinyasr) into `engine/assets/` (~72 MB total), compiles the Swift menu bar app, signs it ad-hoc, and installs it to `/Applications/TinyWhisper.app`.

### First-Run Permissions
1. **Microphone:** Allow access when prompted (for live 16 kHz audio capture).
2. **Accessibility:** Click **Grant Accessibility** in the TinyWhisper window and toggle **TinyWhisper** ON in **System Settings → Privacy & Security → Accessibility** (needed for global hotkeys and `Cmd+V` auto-paste). TinyWhisper polls live and flips to **`AX: OK`** automatically.
3. **Shortcut:** **Right Option (`⌥`)** works out of the box without interfering with macOS Siri or built-in Dictation.

---

## How It Works

```text
Global Shortcut (Right Option / F5 / Option+Space)
        │
        ▼
AVAudioEngine (16 kHz mono Float32 PCM)
        │  80 ms chunks (base64 JSON lines over stdin)
        ▼
Warm Node.js Worker (engine/worker.mjs)
  ├─ tinyasr-relaxed.wasm  (en-ru-uk.tzf + fa.tzf kept warm in RAM)
  ├─ silero_vad.onnx       (built-in voice activity detection)
  └─ tinylid.bin           (binary EN vs FA auto-detection on speech-only frames)
        │  live partials + final beam=4 transcript
        ▼
Floating HUD Pill (RTL-aware preview)  ──►  Clipboard-safe Cmd+V Auto-Paste
```

---

## Using Other TinyASR Languages

TinyWhisper defaults to English (`en-ru-uk.tzf.gz`) + Persian (`fa.tzf.gz`), because both are kept warm in ~250 MB of RAM. To use any other language from [TinyASR's 75 supported languages](https://github.com/dkaraush/tinyasr):

1. Download the `.tzf.gz` file from `https://raw.githubusercontent.com/dkaraush/tinyasr/main/models/` into `engine/assets/`.
2. Update `MODEL_FOR_LANG` and the language indices in [`engine/worker.mjs`](engine/worker.mjs).
3. Update `LanguageMode` in [`src/EngineClient.swift`](src/EngineClient.swift).

---

## Troubleshooting & FAQ

### Does TinyWhisper send any audio or text to the internet?
No. After the one-time download of the WASM engine and models (~72 MB from `dkaraush/tinyasr`), everything runs 100% locally on your Mac. No telemetry, no API keys, no cloud calls.

### Can it automatically switch between English and Persian?
Yes. In **Auto (EN / FA)** mode, it starts immediately in your last-used language while `tinylid` evaluates the speech-only audio. If it detects the other language, it transparently replays the buffered clip through the matching model. Because TinyASR runs many times faster than real time on Apple Silicon, switching feels nearly instant.

### Why is Right Option (`⌥`) recommended over the F5 Dictation key?
On Apple Silicon MacBooks in default media-key mode, the physical **F5 / Mic** key (`0xC000000CF`) is wired by macOS to launch Dictation on tap and Siri on hold before `CGEventTap` receives it. Right Option (`⌥`) works out of the box with zero system conflict. TinyWhisper also includes an optional **Claim F5 key** toggle (`hidutil` remap) if you want to experiment with F5, though macOS behavior can vary by OS version.

### I enabled Accessibility, why does TinyWhisper still say `AX: Need`?
Because `./build.sh` uses ad-hoc code signing (`codesign --sign -`), rebuilding changes the binary's hash. macOS keeps the old switch looking ON while blocking the new binary. Fix it with:
```bash
tccutil reset Accessibility com.tinywhisper.app
```
Then toggle TinyWhisper ON once more in System Settings → Privacy & Security → Accessibility.

### I use Ice / Bartender / Hidden Bar and can't see the menu bar icon.
1. Search **TinyWhisper** in Spotlight to open its standalone control window anytime.
2. To pin the icon into your visible menu bar section:
```bash
pkill -x TinyWhisper
defaults write com.tinywhisper.app "NSStatusItem Preferred Position TinyWhisperStatusItem" -float 330
defaults write com.tinywhisper.app "NSStatusItem Visible TinyWhisperStatusItem" -bool true
open -a /Applications/TinyWhisper.app
```

### Where are logs and state stored?
- **Logs:** `~/Library/Logs/TinyWhisper.log`
- **Last detected language:** `~/.config/tinywhisper/state.json`

### Does it include LLM post-processing (like Superwhisper modes)?
v1 intentionally outputs **raw TinyASR text** for maximum speed and fidelity (TinyASR already handles punctuation, capitalization, and Persian ZWNJ). Contributions adding an optional local LLM cleanup pass (e.g., via `mlx-lm` or Ollama) are welcome.

---

## Support TinyWhisper

TinyWhisper is free and MIT-licensed. If it saves you time, voluntary, zero-KYC, self-custodial crypto tips help fund future updates. Live wallet addresses and QR codes live on the canonical support page: **[bahadorq.github.io/tinywhisper/#support](https://bahadorq.github.io/tinywhisper/#support)**.

| Network | Accepted Assets | Important Warning |
| --- | --- | --- |
| **BNB Smart Chain (`BEP-20`, `0x...`)** | BNB, USDT, USDC | Send only on **BEP-20** (not ERC-20 or TRC-20). Token transfers require a small amount of **BNB** for gas. |
| **TRON (`TRC-20`, `T...`)** | TRX, USDT, USDC | Send only on **TRC-20** (not BEP-20 or ERC-20). USDT transfers require **TRX** or Energy for fees. |
| **Solana (`SOL / SPL`)** | SOL, USDT, USDC (SPL) | Send only on **Solana** (not BEP-20, TRC-20, or ERC-20). SPL transfers require a tiny amount of **SOL** for fees. |

Direct self-custodial wallets — no Memo/Tag required. Live wallet addresses and QR codes are active on the [`#support`](https://bahadorq.github.io/tinywhisper/#support) page. Always double-check the first 6 and last 6 characters after pasting into your wallet.

---

## Credits

- Speech recognition engine, quantized models, Silero VAD bundling, and `tinylid`: **[dkaraush/tinyasr](https://github.com/dkaraush/tinyasr)** ([HuggingFace](https://huggingface.co/TelegramMessenger/TinyASR)) — **Apache License 2.0** (see [`NOTICE`](NOTICE)).

## License

TinyWhisper is released under the [MIT License](LICENSE). Third-party attributions (including Apache License 2.0 notice for `dkaraush/tinyasr`) are documented in [`NOTICE`](NOTICE).
