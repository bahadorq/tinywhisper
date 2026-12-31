# Tickets: GitHub Pages Site & Zero-KYC Crypto Donations

**Spec:** [pages-and-donations.md](pages-and-donations.md)
**ADR:** [0001-distribution-and-donations.md](../../adr/0001-distribution-and-donations.md)
**Workspace:** `.` (repository root)

Tickets are ordered into **Phase 1 (Research)** and **Phase 2 (Implementation)** with non-overlapping files so parallel tickets never collide.

---

## Phase 1 — Research (Start Here, Parallel-Safe)

### R1 — Research Polished, Frictionless Crypto Donation UX
- **Target output:** `docs/research/crypto-donations.md`
- **Scope:**
  - Research the best-looking, zero-KYC, privacy-friendly ways for open-source websites to receive crypto donations — specifically supporting **BNB Smart Chain (`BEP-20`)** and **TRON (`TRC-20`)** (native BNB/TRX and tokens like USDT/USDC).
  - Compare approaches:
    1. Custom static donation modal/cards (QR code + copy address + network selector + exchange-safe warnings + amount chips).
    2. Lightweight open-source JS/SVG QR & wallet-UI libraries that can be self-hosted (zero external CDN tracking).
    3. Direct wallet deep-links / URI schemes (e.g. `ethereum:` / `tron:` / wallet connect vs plain copy+QR) and whether Web3 connect buttons actually help or hurt BEP-20/TRC-20 donors (especially Iranian & mobile users).
    4. Any zero-KYC hosted donation/checkout pages worth considering vs staying 100% static/self-custodial (trust, censorship resistance, fees, privacy).
  - Deliver a concrete UI/UX recommendation (wireframe notes, copy/micro-interaction details, QR approach, network-mismatch safeguards, and example references) to feed directly into **T2**.
- **Acceptance criteria:**
  - `docs/research/crypto-donations.md` includes a side-by-side comparison table, privacy/security trade-offs, verified links/references, and a single recommended design spec for **T2**.
  - Zero personal identifiers or real personal wallet addresses included.
- **Verification:**
  ```bash
  test -s docs/research/crypto-donations.md && grep -qi "BEP-20" docs/research/crypto-donations.md && grep -qi "TRC-20" docs/research/crypto-donations.md
  ```

### R2 — Research Website Design, SEO & AI Searchability (GEO / LLMO)
- **Target output:** `docs/research/website-seo-geo.md`
- **Scope:**
  - **Visual & conversion design:** Study high-craft open-source macOS app landing pages (e.g., Superwhisper, MacWhisper, Ice, Raycast, Linear, Hand Mirror, etc.). Define a distinctive, non-generic aesthetic direction (typography, dark/light palette, hero layout, demo placement, Persian RTL section treatment, subtle motion, mobile responsiveness) so TinyWhisper looks like a polished product rather than a template.
  - **Traditional SEO:** Exact `<title>`, meta description, semantic heading hierarchy, canonical URL, Open Graph / Twitter cards, `sitemap.xml`, `robots.txt`, Core Web Vitals / zero-bloat targets, and high-intent keywords (*free Superwhisper alternative macOS*, *offline Persian English dictation Mac*, *TinyASR macOS app*, etc.).
  - **AI Searchability (GEO / LLMO — ChatGPT, Perplexity, Gemini, Claude):**
    - Research what actually makes ChatGPT Search & other AI assistants discover and recommend a small open-source app (Bing indexing, GitHub README signals, `OAI-SearchBot` / `GPTBot` / `PerplexityBot` crawlability in `robots.txt`, `llms.txt` / `llms-full.txt`, `SoftwareApplication` + `FAQPage` JSON-LD structured data, factual comparison tables, clear "best for / use case" phrasing, and off-site citation signals like Awesome lists, Hacker News, Reddit, AlternativeTo).
    - Output a concrete checklist of on-page elements for **T2** and post-launch off-site actions for **T4** (or follow-up).
- **Acceptance criteria:**
  - `docs/research/website-seo-geo.md` includes: design references & recommended visual system (palette, fonts, section blueprint), SEO & AI-search checklist (including exact `robots.txt`, `sitemap.xml`, and JSON-LD fields), and a concise off-site discovery plan so ChatGPT can reliably surface TinyWhisper.
  - Zero personal identifiers included.
- **Verification:**
  ```bash
  test -s docs/research/website-seo-geo.md && grep -qi "OAI-SearchBot" docs/research/website-seo-geo.md && grep -qi "JSON-LD" docs/research/website-seo-geo.md
  ```

---

## Phase 2 — Implementation

### T1 — Funding Metadata, Upstream Apache 2.0 Notice & Root Docs
- **Target files:** `.github/FUNDING.yml`, `NOTICE`, `README.md`, `llms.txt`
- **Depends on:** Can start in parallel with R1/R2 (or incorporate R2's keyword/FAQ tweaks right after R2).
- **Acceptance criteria:**
  - `.github/FUNDING.yml` contains `custom: ["https://bahadorq.github.io/tinywhisper/#support"]`.
  - `NOTICE` provides Apache License 2.0 attribution for `dkaraush/tinyasr` (`TelegramMessenger/TinyASR`), `tinylid`, and Silero VAD, clarifying they are fetched at build time and not redistributed in git.
  - `README.md` links to `https://bahadorq.github.io/tinywhisper/`, adds a concise **Support TinyWhisper** section describing voluntary BEP-20 (`0x...`) & TRC-20 (`T...`) crypto tips (pointing to `#support` as canonical source) with an explicit network-matching warning, and references `NOTICE` under Credits/License.
  - `llms.txt` includes the GitHub Pages URL, `#support` URL, and Apache 2.0 attribution.
- **Verification:**
  ```bash
  test -f .github/FUNDING.yml && test -f NOTICE && \
  grep -q "bahadorq.github.io/tinywhisper/#support" .github/FUNDING.yml README.md llms.txt && \
  grep -qi "Apache License 2.0" NOTICE README.md
  ```

### T2 — Design & Build Static GitHub Pages Landing Site (`docs/`)
- **Depends on:** **R1** (crypto donation UX) and **R2** (website design, SEO & GEO).
- **Target files:** `docs/.nojekyll`, `docs/index.html`, `docs/style.css`, `docs/app.js`, `docs/llms.txt`, `docs/robots.txt`, `docs/sitemap.xml` (plus any self-hosted QR SVGs/helper script under `docs/`)
- **Acceptance criteria:**
  - Implements the visual system and layout recommended by **R2** (responsive, polished, dark/light-aware, zero third-party CDNs or analytics).
  - Implements the `#support` crypto donation experience recommended by **R1**, driven from `WALLETS` in `docs/app.js` (BEP-20 & TRC-20 placeholders `REPLACE_WITH_BEP20_ADDRESS` / `REPLACE_WITH_TRC20_ADDRESS`, Copy buttons, network-matching warnings, explorer links, graceful QR placeholder state).
  - Contains: Hero with copyable install snippet, specs & comparison tables, Quick Start, compact Persian (`فارسی`) section (`dir="rtl" lang="fa"` with `<bdi>` around English terms), FAQ `<details>` list, and footer with MIT + Apache 2.0 attribution.
  - `<head>` includes meta description, Open Graph/Twitter tags, canonical URL, `<link rel="alternate" type="text/plain" href="llms.txt">`, and valid JSON-LD (`SoftwareApplication` + `FAQPage` per **R2**).
  - `docs/llms.txt` matches root `llms.txt`; `docs/robots.txt` explicitly allows standard & AI search crawlers (per **R2**); `docs/sitemap.xml` lists canonical URL(s).
- **Verification:**
  ```bash
  test -f docs/.nojekyll && test -f docs/sitemap.xml && node --check docs/app.js && \
  python3 -c '
  import json, re
  html = open("docs/index.html", encoding="utf-8").read()
  blocks = re.findall(r"<script type=\"application/ld\+json\">(.*?)</script>", html, re.S)
  assert blocks, "missing JSON-LD"
  for b in blocks: json.loads(b)
  print("JSON-LD blocks valid:", len(blocks))
  ' && \
  ! grep -rniE "cdn\.|googletagmanager|analytics|fonts\.googleapis" docs/
  ```

### T3 — Source-Only Subtle Support Link in macOS App (No Rebuild)
- **Target files:** `src/SettingsWindow.swift`, `src/main.swift`
- **Depends on:** None (parallel-safe with R1, R2, T1, T2).
- **Acceptance criteria:**
  - `SettingsWindow` exposes `var onSupport: (() -> Void)?` and renders a quiet, non-intrusive `"Support TinyWhisper"` button/link in the footer area without crowding existing controls.
  - `main.swift` wires `settingsWindow.onSupport` and adds a `"Support TinyWhisper…"` `NSMenuItem` directly above **Quit TinyWhisper**, opening `https://bahadorq.github.io/tinywhisper/#support` via `NSWorkspace.shared.open`.
  - **Do NOT run `./build.sh` or touch `/Applications/TinyWhisper.app`.**
- **Verification:**
  ```bash
  swiftc -typecheck -swift-version 5 \
    -framework AppKit -framework AVFoundation -framework Carbon -framework CoreGraphics -framework IOKit -framework ServiceManagement \
    src/AudioRecorder.swift src/EngineClient.swift src/F5KeyListener.swift src/HUDPanel.swift src/SettingsWindow.swift src/TextInjector.swift src/main.swift && \
  grep -q "bahadorq.github.io/tinywhisper/#support" src/main.swift
  ```

### T4 — Privacy Audit, Commit, Push, Enable Pages & Indexing Checklist
- **Depends on:** R1, R2, T1, T2, T3
- **Target files:** Verification & git/GitHub ops only.
- **Acceptance criteria:**
  - Zero personal identifiers or local machine paths (`<personal-identifiers-and-local-paths>`) across all tracked files (excluding public `bahadorq` GitHub URLs).
  - Working tree commits only intended files (`HANDOFF.md`, `build/`, `engine/assets/*.{gz,wasm}` remain untracked/ignored).
  - Pushed cleanly to `origin/main`.
  - GitHub Pages enabled on `main` / `/docs` (via `gh api` or documented 2-click Settings step) and live URL returns HTTP 200.
  - Verify `/Applications/TinyWhisper.app` was not modified.
  - Summarize post-launch AI-discovery submission steps from **R2** (e.g., Bing Webmaster Tools / Google Search Console sitemap submission, Awesome lists).
- **Verification:**
  ```bash
  # Verify zero matches for <personal-identifiers-and-local-paths> across docs/ .github/ NOTICE README.md llms.txt src/
  git status -s && \
  gh api repos/bahadorq/tinywhisper/pages --jq '{html_url, source, status}'
  ```
