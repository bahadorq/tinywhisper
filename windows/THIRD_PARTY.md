# TinyWhisper for Windows

TinyWhisper's source is available at https://github.com/bahadorq/tinywhisper
under the MIT terms in `LICENSE`. The installer includes the speech assets
listed in `NOTICE`. The site's QR library is absent from this application.
See `licenses/inventory.json` for build versions and SHA-256 hashes of staged
files. The inventory excludes itself and files created by the installer.

## Speech assets

The five files under `engine/assets` are unchanged copies from
[TinyASR](https://github.com/dkaraush/tinyasr/tree/82df8aaa266baacd80f54f80459028dd24e55b31).
Upstream covers the WebAssembly engine and its model directory under
Apache 2.0. See `licenses/TinyASR.txt` and the
[Telegram Messenger model card](https://huggingface.co/TelegramMessenger/TinyASR).

- `tinyasr-relaxed.wasm` runs the speech engine. `en-ru-uk.tzf.gz` and
  `fa.tzf.gz` provide recognition. Upstream credits
  [ESPnet YODAS v3](https://huggingface.co/datasets/espnet/yodas3)
  ([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)) for training data.
- `tinylid.bin.gz` uses a quantized [Whisper tiny](https://github.com/openai/whisper)
  encoder for language detection. See `licenses/Whisper.txt` for OpenAI's MIT notice.
- `silero_vad.onnx.gz` detects speech using [Silero VAD](https://github.com/snakers4/silero-vad).
  See `licenses/Silero-VAD.txt` for the Silero Team's MIT notice.

## Runtimes and libraries

- `licenses/Node.txt` includes [Node.js](https://github.com/nodejs/node/blob/v22.24.0/LICENSE)
  and its third-party notices.
- `licenses/Python.txt` accompanies [CPython](https://www.python.org/).
  See also Tcl.txt, Tk.txt, OpenSSL.txt, libffi.txt and zlib.txt under
  `licenses` for [native dependencies](https://github.com/python/cpython/blob/v3.12.10/PCbuild/get_externals.bat).
- The named directories in `licenses` contain the installed wheel notices for
  sounddevice, numpy, Pillow, comtypes, cffi, pycparser, six and PyInstaller
  (including its bootloader exception). See `licenses/PortAudio.txt` for the
  [PortAudio](https://github.com/PortAudio/portaudio) audio library.
- TinyWhisper uses [pystray](https://github.com/moses-palmer/pystray/tree/v0.19.5)
  under the GNU Lesser General Public License v3. The `licenses/pystray`
  directory includes the LGPL and GPL texts and unmodified Python source.
  The source copy is for inspection and rebuilding. To use a modified library,
  get the matching TinyWhisper source, install the locked Windows build
  dependencies, replace the environment's pystray package with your modified
  source and rebuild using `windows/build-exe.ps1` with that interpreter.
  TinyWhisper permits modification and reverse engineering to debug such changes.
