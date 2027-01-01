import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import readline from "node:readline";
import os from "node:os";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ASSETS_DIR = path.join(__dirname, "assets");
const STATE_DIR = path.join(os.homedir(), ".config", "tinywhisper");
const STATE_FILE = path.join(STATE_DIR, "state.json");

const BEAM = 4;
const SAMPLE_RATE = 16000;
const MODEL_FOR_LANG = {
  en: "en-ru-uk.tzf.gz",
  fa: "fa.tzf.gz",
};

let sessionId;
const emit = (obj) => {
  if (sessionId !== undefined) obj.sessionId = sessionId;
  process.stdout.write(JSON.stringify(obj) + "\n");
};

const loadLastLang = () => {
  try {
    const raw = JSON.parse(fs.readFileSync(STATE_FILE, "utf8"));
    if (raw.lastLang === "en" || raw.lastLang === "fa") return raw.lastLang;
  } catch {}
  return "en";
};

const saveLastLang = (lang) => {
  if (lang !== "en" && lang !== "fa") return;
  try {
    fs.mkdirSync(STATE_DIR, { recursive: true });
    fs.writeFileSync(STATE_FILE, JSON.stringify({ lastLang: lang }), "utf8");
  } catch {}
};

function gunzipFile(filePath) {
  const raw = fs.readFileSync(filePath);
  if (raw[0] === 0x1f && raw[1] === 0x8b) {
    return new Uint8Array(zlib.gunzipSync(raw));
  }
  return new Uint8Array(raw);
}

function makeInstance(wasmModule) {
  const now = () => performance.now() / 1000;
  const ex = new WebAssembly.Instance(wasmModule, { env: { now } }).exports;
  const mem = () => new Uint8Array(ex.memory.buffer);
  const decoder = new TextDecoder();
  const encoder = new TextEncoder();

  function readCStr(ptr) {
    if (!ptr) return "";
    const m = mem();
    let end = ptr;
    while (m[end]) end++;
    return decoder.decode(m.subarray(ptr, end));
  }

  function allocBytes(bytes, allocFn) {
    const p = allocFn(bytes.length);
    mem().set(bytes, p);
    return [p, bytes.length];
  }

  function allocCStr(s, allocFn) {
    return allocBytes(encoder.encode(s + "\0"), allocFn);
  }

  function withFloat32(arr, allocFn, freeFn, fn) {
    const byteLen = arr.length * 4;
    const p = allocFn(byteLen);
    new Float32Array(ex.memory.buffer, p, arr.length).set(arr);
    try {
      return fn(p);
    } finally {
      freeFn(p, byteLen);
    }
  }

  return { ex, mem, readCStr, allocBytes, allocCStr, withFloat32 };
}

function formatWords(words) {
  let out = "";
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    if (!w || !w.text) continue;
    if (w.text === "\n" || w.text === "\n\n") {
      out += w.text;
      continue;
    }
    if (out.length > 0 && !out.endsWith("\n") && !w.join) {
      out += " ";
    }
    out += w.text;
  }
  return out.trim();
}

// Speech energy gate (same logic as tinyasr web demo): keeps 30 ms frames louder than
// noise floor + 12 dB (min -55 dBFS) with +/- 200 ms padding so silence never hits tinylid.
function speechOnly(samples) {
  const hop = 480; // 30 ms at 16 kHz
  const nf = Math.floor(samples.length / hop);
  if (!nf) return new Float32Array(0);
  const db = new Float32Array(nf);
  for (let f = 0; f < nf; f++) {
    let e = 0;
    const start = f * hop;
    for (let i = start; i < start + hop; i++) e += samples[i] * samples[i];
    db[f] = 10 * Math.log10(e / hop + 1e-12);
  }
  const sorted = Float32Array.from(db).sort();
  const floor = sorted[Math.floor(nf * 0.1)];
  const thr = Math.max(floor + 12, -55);
  const pad = Math.round(0.2 / 0.03);
  const keep = new Uint8Array(nf);
  let kept = 0;
  for (let f = 0; f < nf; f++) {
    if (db[f] > thr) {
      const a = Math.max(0, f - pad);
      const b = Math.min(nf - 1, f + pad);
      for (let g = a; g <= b; g++) {
        if (!keep[g]) {
          keep[g] = 1;
          kept++;
        }
      }
    }
  }
  const out = new Float32Array(kept * hop);
  let o = 0;
  for (let f = 0; f < nf; f++) {
    if (keep[f]) {
      out.set(samples.subarray(f * hop, (f + 1) * hop), o);
      o += hop;
    }
  }
  return out;
}

function concatFloat32(chunks) {
  let total = 0;
  for (const c of chunks) total += c.length;
  const out = new Float32Array(total);
  let offset = 0;
  for (const c of chunks) {
    out.set(c, offset);
    offset += c.length;
  }
  return out;
}

// ---- Boot WASM + models ----
const tBoot = performance.now();
const wasmBytes = fs.readFileSync(path.join(ASSETS_DIR, "tinyasr-relaxed.wasm"));
const wasmModule = new WebAssembly.Module(wasmBytes);

// 1) ASR instance with both EN and FA models kept warm
const asr = makeInstance(wasmModule);
const ax = asr.ex;
const vadBytes = gunzipFile(path.join(ASSETS_DIR, "silero_vad.onnx.gz"));
const models = {};

function loadModel(lang) {
  const file = MODEL_FOR_LANG[lang];
  if (models[lang]) return models[lang];
  const mBytes = gunzipFile(path.join(ASSETS_DIR, file));
  const [mp, ml] = asr.allocBytes(mBytes, ax.tinyasr_alloc);
  const [vp, vl] = asr.allocBytes(vadBytes, ax.tinyasr_alloc);
  const errPtr = ax.tinyasr_alloc(256);
  const ptr = ax.tinyasr_load(mp, ml, vp, vl, errPtr, 256);
  ax.tinyasr_dealloc(mp, ml);
  ax.tinyasr_dealloc(vp, vl);
  const err = asr.readCStr(errPtr);
  ax.tinyasr_dealloc(errPtr, 256);
  if (!ptr) throw new Error(err || `Failed to load ${file}`);
  models[lang] = ptr;
  return ptr;
}

loadModel("en");
loadModel("fa");

// 2) tinylid instance for EN / FA auto-detection
const lid = makeInstance(wasmModule);
const lx = lid.ex;
const lidBytes = gunzipFile(path.join(ASSETS_DIR, "tinylid.bin.gz"));
const [lp, ll] = lid.allocBytes(lidBytes, lx.tinylid_alloc);
const lidHandle = lx.tinylid_load(lp, ll);
lx.tinylid_dealloc(lp, ll);
if (!lidHandle) throw new Error("Failed to load tinylid.bin.gz");
const lidCount = lx.tinylid_num_languages(lidHandle);
const lidLangs = [];
for (let i = 0; i < lidCount; i++) {
  lidLangs.push(lid.readCStr(lx.tinylid_language(lidHandle, i)));
}
const enIdx = lidLangs.indexOf("en");
const faIdx = lidLangs.indexOf("fa");

function detectEnVsFa(samples) {
  if (enIdx < 0 || faIdx < 0 || samples.length < SAMPLE_RATE * 0.35) return null;
  const maxSamples = SAMPLE_RATE * 20;
  const input = samples.length > maxSamples ? samples.subarray(0, maxSamples) : samples;
  const outPtr = lx.tinylid_alloc(lidCount * 4);
  const rc = lid.withFloat32(input, lx.tinylid_alloc, lx.tinylid_dealloc, (inPtr) =>
    lx.tinylid_predict(lidHandle, inPtr, input.length, SAMPLE_RATE, 0, outPtr)
  );
  const probs = new Float32Array(lx.memory.buffer, outPtr, lidCount).slice();
  lx.tinylid_dealloc(outPtr, lidCount * 4);
  if (rc !== 0) return null;
  const pEn = probs[enIdx] || 0;
  const pFa = probs[faIdx] || 0;
  const pairSum = pEn + pFa;
  if (pairSum <= 0.001) return null;
  const lang = pFa > pEn ? "fa" : "en";
  const pairConf = Math.max(pEn, pFa) / pairSum;
  return { lang, pEn, pFa, pairConf, maxRaw: Math.max(pEn, pFa) };
}

function createSession(lang) {
  const modelPtr = models[lang];
  const [lp2, ll2] = asr.allocCStr(lang, ax.tinyasr_alloc);
  const errPtr = ax.tinyasr_alloc(512);
  asr.mem()[errPtr] = 0;
  const s = ax.tinyasr_session_new(modelPtr, lp2, ax.tinyasr_clock(), BEAM, 0, errPtr, 512);
  const err = asr.readCStr(errPtr);
  ax.tinyasr_dealloc(lp2, ll2);
  ax.tinyasr_dealloc(errPtr, 512);
  if (!s) throw new Error(err || `Failed to create session for ${lang}`);
  return s;
}

// ---- Active recording state ----
let lastLang = loadLastLang();
let session = null;
let sessionLang = lastLang;
let sessionMode = "auto";
let sessionStartMs = 0;
let chunks = [];
let totalSamples = 0;
let committed = [];
let openWords = [];
let tailWords = [];
let lidChecksDone = 0;
let lidLocked = false;

function resetTranscriptBuffers() {
  committed = [];
  openWords = [];
  tailWords = [];
}

function applyEvents(events) {
  let changed = false;
  for (const e of events) {
    if (e.type === "commit") {
      committed.push(...e.words);
      openWords = [];
      tailWords = [];
      changed = true;
    } else if (e.type === "replace") {
      committed = [...e.words];
      openWords = [];
      tailWords = [];
      changed = true;
    } else if (e.type === "partial") {
      openWords = e.open || [];
      tailWords = e.tail || [];
      changed = true;
    }
  }
  return changed;
}

function currentText() {
  return formatWords([...committed, ...openWords, ...tailWords]);
}

function pushToSession(samples) {
  const jsonStr = asr.withFloat32(samples, ax.tinyasr_alloc, ax.tinyasr_dealloc, (ptr) =>
    asr.readCStr(ax.tinyasr_session_push(session, ptr, samples.length))
  );
  if (!jsonStr) return false;
  return applyEvents(JSON.parse(jsonStr));
}

function switchSessionLanguage(targetLang, confidence) {
  if (session) {
    ax.tinyasr_session_free(session);
    session = null;
  }
  sessionLang = targetLang;
  resetTranscriptBuffers();
  session = createSession(targetLang);
  for (const ch of chunks) {
    pushToSession(ch);
  }
  emit({ type: "lang", lang: targetLang, confidence });
  const text = currentText();
  if (text) {
    emit({ type: "partial", text, lang: targetLang });
  }
}

function maybeAutoDetectMidSession() {
  if (sessionMode !== "auto" || lidLocked) return;
  // Check at ~1.5s, ~3.0s, ~5.5s of raw buffered audio
  const thresholds = [1.5, 3.0, 5.5];
  if (lidChecksDone >= thresholds.length) return;
  if (totalSamples < thresholds[lidChecksDone] * SAMPLE_RATE) return;
  lidChecksDone++;

  const sp = speechOnly(concatFloat32(chunks));
  if (sp.length < SAMPLE_RATE * 0.9) return;
  const r = detectEnVsFa(sp);
  if (!r) return;

  if (r.maxRaw >= 0.08 && r.pairConf >= 0.78) {
    if (r.lang !== sessionLang) {
      switchSessionLanguage(r.lang, r.pairConf);
    } else {
      emit({ type: "lang", lang: r.lang, confidence: r.pairConf });
    }
    if (r.pairConf >= 0.92 && r.maxRaw >= 0.35) {
      lidLocked = true;
    }
  }
}

function freeSession() {
  if (session) {
    ax.tinyasr_session_free(session);
    session = null;
  }
  chunks = [];
  totalSamples = 0;
  resetTranscriptBuffers();
  lidChecksDone = 0;
  lidLocked = false;
}

function handleCommand(msg) {
  if (msg.cmd === "start") {
    freeSession();
    sessionId = Number.isSafeInteger(msg.sessionId) ? msg.sessionId : undefined;
    sessionMode = msg.lang === "en" || msg.lang === "fa" ? msg.lang : "auto";
    sessionLang = sessionMode === "auto" ? lastLang : sessionMode;
    sessionStartMs = performance.now();
    session = createSession(sessionLang);
    emit({ type: "lang", lang: sessionLang, confidence: null });
    return;
  }

  if (msg.cmd !== "quit" && msg.sessionId !== undefined && msg.sessionId !== sessionId) return;

  if (msg.cmd === "audio") {
    if (!session || !msg.pcm) return;
    const buf = Buffer.from(msg.pcm, "base64");
    const samples = new Float32Array(
      buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength)
    );
    if (samples.length === 0) return;
    chunks.push(samples);
    totalSamples += samples.length;
    const changed = pushToSession(samples);
    if (changed) {
      const text = currentText();
      if (text) {
        emit({ type: "partial", text, lang: sessionLang });
      }
    }
    maybeAutoDetectMidSession();
    return;
  }

  if (msg.cmd === "stop") {
    if (!session) {
      emit({ type: "final", text: "", lang: sessionLang, durationSec: 0, ms: 0 });
      return;
    }
    const tStop = performance.now();
    const durationSec = totalSamples / SAMPLE_RATE;

    // Final EN vs FA check across the whole speech segment (if auto mode and not already locked)
    if (sessionMode === "auto" && !lidLocked && totalSamples > SAMPLE_RATE * 0.4) {
      const sp = speechOnly(concatFloat32(chunks));
      if (sp.length >= SAMPLE_RATE * 0.4) {
        const r = detectEnVsFa(sp);
        if (r && r.maxRaw >= 0.05 && r.pairConf >= 0.6 && r.lang !== sessionLang) {
          switchSessionLanguage(r.lang, r.pairConf);
        }
      }
    }

    const finJson = asr.readCStr(ax.tinyasr_session_finish(session));
    if (finJson) applyEvents(JSON.parse(finJson));
    const text = currentText();
    const lang = sessionLang;
    const ms = Math.round(performance.now() - tStop);

    if (text) {
      lastLang = lang;
      saveLastLang(lang);
    }

    freeSession();
    emit({ type: "final", text, lang, durationSec, ms });
    return;
  }

  if (msg.cmd === "cancel") {
    freeSession();
    return;
  }

  if (msg.cmd === "quit") {
    freeSession();
    process.exit(0);
  }
}

const bootMs = Math.round(performance.now() - tBoot);
emit({ type: "ready", loadMs: bootMs, lastLang, lidReady: enIdx >= 0 && faIdx >= 0 });

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", (line) => {
  if (!line.trim()) return;
  try {
    handleCommand(JSON.parse(line));
  } catch (err) {
    emit({ type: "error", message: String(err?.message || err) });
  }
});
rl.on("close", () => {
  freeSession();
  process.exit(0);
});
