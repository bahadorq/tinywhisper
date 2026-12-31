# Spec: GitHub Pages Site & Zero-KYC Crypto Donations

**Status:** Draft — Ready for Research (`R1`, `R2`) then Implementation (`T1`–`T4`)
**Governs:** [ADR 0001](../adr/0001-distribution-and-donations.md), [GLOSSARY.md](../../GLOSSARY.md)
**Workspace:** `.` (repository root)
**Tickets:** [pages-and-donations-tickets.md](pages-and-donations-tickets.md)
**Public Target:** `https://bahadorq.github.io/tinywhisper/` (served from `docs/` on `main`)

---

## 1. Objective & Scope

Publish a lightweight, zero-dependency static landing page on GitHub Pages alongside repository funding metadata and upstream Apache 2.0 attribution so that:
- Anyone arriving from Google, GitHub, or AI search can understand, install, and verify TinyWhisper in under 30 seconds.
- Users who want to support development can send voluntary, zero-KYC crypto tips on **BNB Smart Chain (`BEP-20`)** or **TRON (`TRC-20`)** directly from the site or via GitHub's native **Sponsor** button.
- The macOS app source gets a subtle, non-intrusive Support link prepared for v1.1 **without rebuilding `/Applications/TinyWhisper.app`**.

### Explicit Non-Goals
- No Gumroad, Stripe, GitHub Sponsors, Ko-fi, or third-party checkout/analytics/tracking scripts.
- No server-side code, VPS, BTCPay Server, or build toolchain (no npm/Vite/Jekyll).
- No pre-built `.dmg` or binary release upload in this scope.
- No rebuild or reinstall of `/Applications/TinyWhisper.app` (preserves active `AX: OK` approval).
- No personal identifiers, local machine paths, or `HANDOFF.md` content in any public file.

---

## 2. Domain Terms & Constraints

- **BEP-20 (`0x...`)** and **TRC-20 (`T...`)** — see `GLOSSARY.md`. Both cards must display an explicit network-matching warning.
- **Placeholder policy:** Until the maintainer supplies fresh dedicated wallet addresses, use unambiguous placeholders:
  - `BEP-20`: `REPLACE_WITH_BEP20_ADDRESS`
  - `TRC-20`: `REPLACE_WITH_TRC20_ADDRESS`
  - QR containers must gracefully show a clean "Address pending" SVG/state whenever the configured string starts with `REPLACE_WITH_`, and automatically render a real QR matrix once valid addresses are pasted (zero broken images).
- **Persian BiDi rule:** In the compact Persian (`فارسی`) section, set `dir="rtl" lang="fa"` and wrap English terms (`TinyWhisper`, `Right Option`, `ZWNJ`, `BEP-20`, `TRC-20`, `GitHub`) in `<bdi>` (in HTML) or RLM/LRM marks (in plain Markdown).
- **Upstream licensing:** `dkaraush/tinyasr` is **Apache License 2.0**. Credit and license notice must appear in `NOTICE`, `README.md`, and the landing page footer.
- **Research-first gate:** Before designing/building `docs/` (`T2`), complete:
  - **`R1`** (`docs/research/crypto-donations.md`): Evaluate polished, zero-KYC crypto donation UX for **BEP-20** & **TRC-20** (QR, copy flow, self-hosted libraries, URI links vs static cards).
  - **`R2`** (`docs/research/website-seo-geo.md`): Research high-craft macOS app landing page design + traditional SEO + AI searchability / GEO (`OAI-SearchBot`, `llms.txt`, `sitemap.xml`, `SoftwareApplication` + `FAQPage` JSON-LD, off-site citations so ChatGPT/Perplexity/Gemini recommend TinyWhisper for free offline dictation queries).
- **No external dependencies:** Zero third-party CDNs/analytics in the final site.
- **GitHub Pages isolation:** Include `docs/.nojekyll` so GitHub serves static files verbatim without Jekyll processing.

---

## 3. Module Design

### A. `docs/index.html` + `docs/style.css` + `docs/app.js` + `docs/.nojekyll`
Single-page static site (zero external CDN requests required except optional system font stack):
- **Single source of truth for wallet config** in `docs/app.js`:
  ```js
  const WALLETS = [
    {
      id: "bep20",
      network: "BNB Smart Chain (BEP-20)",
      accepts: "BNB, USDT, USDC (BEP-20)",
      address: "REPLACE_WITH_BEP20_ADDRESS",
      warning: "Send only on BNB Smart Chain (BEP-20). Do not send TRC-20 tokens here.",
      explorerBase: "https://bscscan.com/address/"
    },
    {
      id: "trc20",
      network: "TRON (TRC-20)",
      accepts: "TRX, USDT, USDC (TRC-20)",
      address: "REPLACE_WITH_TRC20_ADDRESS",
      warning: "Send only on TRON (TRC-20). Do not send BEP-20 tokens here.",
      explorerBase: "https://tronscan.org/#/address/"
    }
  ];
  ```
- **Page sections:**
  1. Hero (value prop, one-line install copy block, CTA buttons: **View on GitHub**, **Install**, **Support**).
  2. At-a-glance specs table (~72 MB, ~390 ms warm boot, macOS 13+, MIT, 100% offline, EN/FA auto-detect).
  3. Quick Start (3 copyable commands + first-run Mic/AX note).
  4. Compact Persian (`فارسی`) section explaining TinyWhisper, `Right Option`, and Persian `ZWNJ` support (`dir="rtl" lang="fa"`).
  5. `#support` section: renders the 2 wallet cards from `WALLETS` with **Copy** button (disabled/labeled `"Placeholder"` while starting with `REPLACE_WITH_`, full clipboard + `"Copied!"` toast once replaced), explorer link, inline QR slot (either placeholder badge or local QR SVG/canvas via tiny inline JS or generated SVG files in `docs/qr/`), and explicit network warnings.
  6. FAQ (`<details>` accordion matching the README Q&A) + footer with MIT license & Apache 2.0 attribution to `dkaraush/tinyasr`.
- **SEO & AI Discoverability in `<head>`:**
  - `<title>`, meta `description`, Open Graph (`og:title`, `og:description`, `og:type`, `og:url`), canonical URL `https://bahadorq.github.io/tinywhisper/`.
  - `application/ld+json` (`SoftwareApplication` schema: `macOS`, `Free`, `MIT`, `TinyWhisper`, `https://github.com/bahadorq/tinywhisper`).
  - Link `<link rel="alternate" type="text/plain" href="llms.txt" title="LLMs summary">`.

### B. `docs/llms.txt`, `docs/robots.txt` & `docs/sitemap.xml`
- `docs/llms.txt`: synced copy of root `llms.txt`, updated with the live GitHub Pages URL (`https://bahadorq.github.io/tinywhisper/`), `#support` link, and Apache 2.0 notice.
- `docs/robots.txt`: allows standard and AI search crawlers (explicit directives finalized by **R2**) and points to `sitemap.xml` and `llms.txt`.
- `docs/sitemap.xml`: canonical URL listing for Google / Bing / ChatGPT Search indexing.

### C. Repository Metadata: `.github/FUNDING.yml`, `NOTICE`, `README.md`, `llms.txt`
- `.github/FUNDING.yml`:
  ```yaml
  custom: ["https://bahadorq.github.io/tinywhisper/#support"]
  ```
- `NOTICE`: Apache 2.0 attribution notice for `dkaraush/tinyasr` (`TelegramMessenger/TinyASR`), `tinylid`, and Silero VAD references, stating that TinyWhisper bundles none of them in git and downloads them at build time via `scripts/download-models.sh`.
- `README.md`: add live GitHub Pages link near the top, add **Support TinyWhisper** section (linking `#support` and summarizing BEP-20 / TRC-20 with placeholders + network warning), and expand **Credits / License** with explicit Apache 2.0 note referencing `NOTICE`.
- Root `llms.txt`: mirror the Pages URL, support URL, and Apache 2.0 attribution.

### D. Source-Only App Link: `src/SettingsWindow.swift` & `src/main.swift`
- Add a subtle, unobtrusive `"Support TinyWhisper"` button/link in `SettingsWindow.swift` (`var onSupport: (() -> Void)?`) placed quietly in the footer row or below the last transcript, opening `https://bahadorq.github.io/tinywhisper/#support` via `NSWorkspace.shared.open`.
- Add a matching `"Support TinyWhisper…"` `NSMenuItem` in `main.swift` just above **Quit TinyWhisper**, wired to the same URL.
- **No rebuild:** validate with `swiftc -typecheck` only; do **not** run `./build.sh --install`.

---

## 4. Data & Schema Changes

- **No database, backend, or user-state schema changes.**
- New files: `docs/research/crypto-donations.md`, `docs/research/website-seo-geo.md`, `docs/.nojekyll`, `docs/index.html`, `docs/style.css`, `docs/app.js`, `docs/llms.txt`, `docs/robots.txt`, `docs/sitemap.xml`, `.github/FUNDING.yml`, `NOTICE`.
- Updated files: `README.md`, `llms.txt`, `src/SettingsWindow.swift`, `src/main.swift`.

---

## 5. Verification Criteria

1. **No broken syntax / Swift regressions:**
   - `swiftc -typecheck` passes across all `src/*.swift` files.
   - `node --check docs/app.js` exits `0`.
   - `JSON.parse` succeeds on the JSON-LD `<script type="application/ld+json">` block extracted from `docs/index.html`.
2. **Privacy audit:**
   - Privacy audit scanning `docs/`, `.github/`, `NOTICE`, `README.md`, `llms.txt`, and `src/` for `<personal-identifiers-and-local-paths>` returns zero matches (only public `github.com/bahadorq/tinywhisper` and `bahadorq.github.io/tinywhisper` are permitted).
3. **Zero external dependencies & clean GitHub Pages config:**
   - No `http://` or third-party CDN scripts/analytics in `docs/index.html` or `docs/app.js` (only outbound links and block explorer templates).
   - `docs/.nojekyll` exists and `git status` confirms no `engine/assets/*.{gz,wasm}`, `build/`, or `HANDOFF.md` are tracked.
4. **Live app untouched:**
   - `/Applications/TinyWhisper.app` timestamp is unchanged and `TinyWhisper` remains running with `AX: OK`.
5. **Post-implementation manual step:**
   - Enable **Settings → Pages → Deploy from a branch → `main` / `/docs`** on GitHub (can also be triggered via `gh api`) and replace `REPLACE_WITH_BEP20_ADDRESS` / `REPLACE_WITH_TRC20_ADDRESS` in `docs/app.js` (and `README.md` if duplicated there — prefer linking directly to `#support` or keeping addresses in sync).
