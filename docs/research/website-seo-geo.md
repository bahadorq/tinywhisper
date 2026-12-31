# Research (R2): Website Design, SEO & AI Searchability (GEO / LLMO)

**Ticket:** `R2` ([pages-and-donations-tickets.md](../specs/pages-and-donations-tickets.md))
**Feeds into:** `T2` (`docs/` GitHub Pages site) and `T4` (post-launch indexing & off-site discovery)
**Public Target:** `https://bahadorq.github.io/tinywhisper/` (serving from `docs/` on `main`)
**Constraints:** Zero third-party CDNs, zero analytics/tracking scripts, zero build toolchain (plain HTML/CSS/JS + `.nojekyll`), English primary + compact Persian (`فارسی`) RTL section ([ADR 0001](../adr/0001-distribution-and-donations.md)).

---

## 1. Visual & Conversion Design Direction

### 1.1 Benchmarks: Indie macOS App Landing Pages
| Reference | What Makes It Work | What TinyWhisper Should Borrow |
| --- | --- | --- |
| **Superwhisper** (`superwhisper.com`) | Dark-mode precision, concise "voice into text" headline, privacy/local-first emphasis, crisp feature grid | Instant value prop + local-first privacy framing + modular feature cards |
| **MacWhisper** (`macwhisper.com`) | Concrete use cases, local vs. cloud comparison clarity, clean prosumer structure | Clear comparison table and scannable model/speed specs |
| **Ice** (`icemenubar.app`) | Minimalist open-source elegance — proves a free GitHub utility can look Apple-native without hype or bloat | Calm, honest open-source confidence; GitHub-first CTA; zero marketing fluff |
| **Hand Mirror** (`handmirror.app`) | Charming micro-utility clarity — shows the actual Mac interaction immediately rather than abstract illustrations | Hero visual depicting TinyWhisper's **real floating HUD pill** in action |

### 1.2 Aesthetic Identity for TinyWhisper: "Quiet Studio Instrument"
Instead of a generic purple-gradient AI SaaS template, TinyWhisper should visually echo **the actual macOS app** — the dark translucent floating HUD pill, warm signal dot, 5-bar audio level meter, and crisp `EN` / `FA` language switch badge.

- **Theme mode:** **Dark-first** (`color-scheme: dark light`) with full automatic `@media (prefers-color-scheme: light)` parity using CSS custom properties. No JS flash, no cookie needed.
- **Color Palette (WCAG AA+ contrast):**

| Token | Dark Theme (default) | Light Theme | Usage |
| --- | --- | --- | --- |
| `--bg` | `#0B0D10` | `#F6F7F9` | Page canvas (deep macOS graphite / cool alabaster) |
| `--surface` | `#12161C` | `#FFFFFF` | Cards, specs table, Quick Start shell |
| `--surface-elevated` | `#181E27` | `#EEF1F5` | HUD pill preview, code headers, badge pills |
| `--border` | `rgba(255, 255, 255, 0.09)` | `rgba(15, 23, 42, 0.10)` | Hairline borders (Apple-style 1px separators) |
| `--text` | `#F3F5F8` | `#11161D` | Primary headings & body copy |
| `--text-muted` | `#9CA6B5` | `#4B5565` | Secondary descriptions & labels (≥ 5.5:1 contrast) |
| `--accent` | `#34D399` | `#047857` | Local/private signal green (echoes active mic dot & `AX: OK`) |
| `--accent-soft` | `rgba(52, 211, 153, 0.12)` | `rgba(4, 120, 87, 0.10)` | Status pills, subtle highlights |
| `--amber` | `#F59E0B` | `#B45309` | Network-mismatch warnings on `#support` cards |
| `--amber-soft` | `rgba(245, 158, 11, 0.10)` | `rgba(180, 83, 9, 0.08)` | Warning callout background |
| `--qr-bg` | `#FFFFFF` | `#FFFFFF` | Always white behind QR codes for reliable scanning |
| `--qr-fg` | `#0B0D10` | `#0B0D10` | Always dark QR modules |

- **Typography (Zero-CDN Native System Stack — Instant LCP):**
  - Latin UI & Headings: `-apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Segoe UI", system-ui, sans-serif`
  - Persian RTL block (`[lang="fa"]`): `"SF Arabic", "Geeza Pro", "Noto Naskh Arabic", "Tahoma", system-ui, sans-serif` *(Note: macOS renders SF Arabic / Geeza Pro cleanly out of the box. Optionally self-host a subsetted `Vazirmatn` `.woff2` in a later polish pass if uniform Windows/Android Persian rendering is desired.)*
  - Monospace (commands, wallet addresses, keycaps): `ui-monospace, "SF Mono", Menlo, Consolas, monospace`
  - Type scale: Hero `clamp(2.25rem, 5vw, 3.6rem)` tight `-0.03em` tracking; section `h2` `clamp(1.5rem, 3vw, 2.1rem)`; body `1rem` (`1.65` line-height, `1.85` for Persian RTL).

### 1.3 Section Blueprint (Exact Order for `T2`)
1. **Sticky minimal header** (translucent backdrop-blur): TinyWhisper wordmark + small mic dot | anchors: `Features`, `Install`, `FAQ`, `فارسی`, `Support` | compact GitHub icon link.
2. **Hero** (single viewport above the fold on 1440×900 & mobile):
   - Status pill: `100% Offline · ~72 MB · Free & MIT`
   - `<h1>`: *Private, instant dictation for macOS — in English & Persian.*
   - Lead paragraph (1–2 sentences, direct entity keywords: TinyASR, Right Option `⌥`, zero cloud, ZWNJ).
   - Primary CTA row: **Install via GitHub** (scrolls to Quick Start), **View Source on GitHub**, **Support**.
   - Inline one-line copyable command chip (`git clone https://github.com/bahadorq/tinywhisper.git && cd tinywhisper && ./build.sh --install`).
   - **Signature visual:** Pure HTML/CSS **animated Floating HUD Pill mockup** — pulsing green dot, 5 animated waveform bars, `EN` / `FA` interactive toggle button showing realistic live-streaming English and Persian (`نیم‌فاصله`-accurate) sample transcripts! *(Zero external images or video weight; leaves a clean optional slot above/below for a future 15–30s demo GIF/video.)*
3. **Bento Feature Grid** (6 crisp cards, 3×2 desktop / 1-col mobile):
   - Automatic EN ↔ FA (`tinylid` + speech-energy gating)
   - Hybrid Tap or Hold (`< 0.35s` toggle / `≥ 0.35s` push-to-talk)
   - Built-in Persian ZWNJ (`نیم‌فاصله`) & punctuation
   - ~72 MB, ~390 ms Warm Boot (no multi-GB Whisper downloads)
   - Clipboard-Safe Auto-Paste (`Cmd+V` with restore)
   - 100% Local & Open Source (MIT, no telemetry, no API keys)
4. **At a Glance & Comparison Table** (dual win for human trust + AI citations):
   - Spec strip (`macOS 13+`, `~72 MB`, `~390 ms`, `MIT`, `EN + FA`, `75 swappable TinyASR languages`)
   - Factual comparison table: **TinyWhisper** vs **Superwhisper / Wispr Flow** vs **Local Whisper (`whisper.cpp`)** — matching `README.md` with honest trade-offs (including where TinyWhisper is *not* the right fit, e.g., raw v1 text without LLM rewriting).
5. **Quick Start & First-Run Permissions**:
   - Prerequisites chips (`macOS 13+`, `xcode-select --install`, `Node.js 18+`)
   - 3 numbered, copyable terminal steps
   - Concise Microphone + Accessibility (`AX: OK`) callout + Spotlight/Ice tip
6. **Compact Persian (`فارسی`) Section** (`<section id="fa" dir="rtl" lang="fa">`):
   - Clear headline & 2–3 short paragraphs explaining offline dictation, automatic English/Persian switching, `Right Option` shortcut, and proper Persian `ZWNJ` (نیم‌فاصله).
   - Wrap every Latin term (`TinyWhisper`, `Right Option`, `ZWNJ`, `TinyASR`, `macOS`, `BEP-20`, `TRC-20`, `GitHub`) in `<bdi>` so punctuation and BiDi order never scramble.
   - Subtle CTA link to `#support` noting voluntary zero-KYC crypto support.
7. **Support TinyWhisper (`#support`)**:
   - Exact layout, safety regex, placeholder state, QR rendering, and network warnings defined in [crypto-donations.md](crypto-donations.md) (`R1`).
8. **FAQ (`<details>` accordion)**:
   - Mirrors the verified `README.md` Q&A with crisp, 60–140 word self-contained answers (privacy, EN↔FA switching, Right Option vs F5, `AX: Need` reset command, Ice/Bartender icon pinning, logs/state paths, LLM post-processing roadmap, and voluntary crypto donations).
9. **Footer**:
   - MIT License link (`github.com/bahadorq/tinywhisper`), **Apache License 2.0 attribution** to `dkaraush/tinyasr` (`TelegramMessenger/TinyASR`), links to `llms.txt`, `NOTICE`, `README.md`, and `GitHub Issues`.

### 1.4 Motion, Accessibility & Performance Targets
- Respect `@media (prefers-reduced-motion: reduce)` (stop HUD bar pulse & dot animation).
- Visible `:focus-visible` outline rings on every button, link, and `<details>` summary.
- Semantic HTML5 landmarks (`<header>`, `<nav>`, `<main>`, `<section>`, `<footer>`) and proper `aria-label` on icon/copy buttons.
- **Core Web Vitals / budget:** Zero external blocking resources, total HTML+CSS+JS < **40 KB uncompressed** (excluding optional tiny QR module), **LCP < 0.8s**, **CLS = 0**, **INP < 50ms**.

---

## 2. Traditional SEO Blueprint

### 2.1 Exact `<head>` Metadata (Ready for `T2`)
- **`<title>`** (~58 chars):
  `TinyWhisper — Free Offline EN/FA Dictation App for macOS`
- **`meta name="description"`** (~155 chars):
  `Free, MIT-licensed macOS menu bar dictation app powered by TinyASR (~72 MB, 100% offline). Auto-switches English & Persian (Farsi) with ZWNJ built in.`
- **Canonical & alternate:**
  ```html
  <link rel="canonical" href="https://bahadorq.github.io/tinywhisper/">
  <link rel="alternate" type="text/plain" href="https://bahadorq.github.io/tinywhisper/llms.txt" title="LLM summary">
  ```
- **Open Graph & Twitter Cards:**
  ```html
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="TinyWhisper">
  <meta property="og:title" content="TinyWhisper — Free Offline EN/FA Dictation for macOS">
  <meta property="og:description" content="100% local, open-source macOS menu bar voice typing (~72 MB) with automatic English & Persian detection and ZWNJ support.">
  <meta property="og:url" content="https://bahadorq.github.io/tinywhisper/">
  <meta property="og:locale" content="en_US">
  <meta property="og:locale:alternate" content="fa_IR">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="TinyWhisper — Free Offline EN/FA Dictation for macOS">
  <meta name="twitter:description" content="Free, MIT-licensed, 100% offline macOS dictation app with automatic English & Persian switching powered by TinyASR.">
  ```
  *(Note: Use `twitter:card="summary"` until a raster `1200×630` PNG social card `docs/og-image.png` is added, then upgrade to `summary_large_image` + `og:image`.)*

### 2.2 Semantic Heading Hierarchy
- Single `<h1>`: Hero headline (*Private, instant dictation for macOS — in English & Persian.*)
- `<h2>`: Features, At a Glance & Comparison, Quick Start, فارسی (Persian), Support TinyWhisper, FAQ
- `<h3>`: Card titles and install step labels (never skip heading levels).

### 2.3 High-Intent Keyword Map
| Intent Bucket | Target Phrases (English) | Target Phrases (Persian) |
| --- | --- | --- |
| **Commercial alternative** | *free Superwhisper alternative macOS*, *open source Wispr Flow alternative Mac*, *free offline dictation Mac* | *جایگزین رایگان Superwhisper برای مک* |
| **Language-specific niche (lowest competition, highest win rate)** | *offline Persian English dictation Mac*, *Farsi voice to text macOS*, *Persian ZWNJ speech to text* | *دیکته فارسی آفلاین مک*, *تبدیل گفتار به متن فارسی مک*, *تایپ صوتی فارسی انگلیسی مک* |
| **Tech / builder niche** | *TinyASR macOS app*, *tinylid bilingual dictation*, *lightweight local speech to text Apple Silicon* | *TinyASR مک*, *تبدیل صدا به متن آفلاین مک* |

### 2.4 Critical GitHub Pages Subdirectory Caveat (`robots.txt` per RFC 9309)
> **Important technical truth:** Per **RFC 9309**, crawlers **only** fetch `/robots.txt` from the **host root** (`https://bahadorq.github.io/robots.txt`). A project-subpath file at `https://bahadorq.github.io/tinywhisper/robots.txt` is **ignored by standard crawlers** (though useful if the site ever moves to a custom domain).

**Recommended dual setup:**
1. Still ship **`docs/robots.txt`** inside this repo (for spec completeness and custom-domain portability).
2. *(Optional follow-up in `T4`)* Create a tiny public user-site repo **`bahadorq/bahadorq.github.io`** containing a root `robots.txt` pointing to `Sitemap: https://bahadorq.github.io/tinywhisper/sitemap.xml` — that is the one crawlers actually read!

#### Exact `docs/robots.txt`
```text
# Allow standard and AI search retrieval crawlers
User-agent: OAI-SearchBot
Allow: /

User-agent: GPTBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: Claude-SearchBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: Claude-User
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Googlebot
Allow: /

User-agent: Bingbot
Allow: /

User-agent: *
Allow: /

Sitemap: https://bahadorq.github.io/tinywhisper/sitemap.xml
# LLM summary: https://bahadorq.github.io/tinywhisper/llms.txt
```
*(Why allow both search and training crawlers here? For a free, MIT-licensed open-source app that explicitly wants to be recommended by ChatGPT, Claude, Perplexity, and Gemini, allowing `GPTBot` and `ClaudeBot` alongside search bots maximizes both parametric model awareness and live RAG citations. If you ever want to opt out of training while staying in search, switch `GPTBot`/`ClaudeBot`/`Google-Extended` to `Disallow: /`.)*

#### Exact `docs/sitemap.xml`
```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://bahadorq.github.io/tinywhisper/</loc>
    <lastmod>2026-12-31</lastmod>
    <changefreq>monthly</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>
```
*(Ensure `<loc>` keeps the exact **trailing slash** `/` — GitHub Pages redirects bare `/tinywhisper` to `/tinywhisper/`, which triggers Google Search Console `"Couldn't fetch"` errors on mismatched sitemap URLs.)*

---

## 3. AI Searchability (GEO / LLMO) — ChatGPT, Perplexity, Gemini & Claude

### 3.1 AI Crawler Reference Matrix
| Bot / User-Agent | Vendor | Role | Official Verification / Notes |
| --- | --- | --- | --- |
| **`OAI-SearchBot`** | OpenAI | ChatGPT Search indexing & citations | Official IP list: `https://openai.com/searchbot.json`; respects `robots.txt` (~24h update) |
| **`GPTBot`** | OpenAI | Foundation model training | Official IP list: `https://openai.com/gptbot.json`; independent of `OAI-SearchBot` |
| **`ChatGPT-User`** | OpenAI | Real-time user-prompted fetches | Official IP list: `https://openai.com/chatgpt-user.json` |
| **`Claude-SearchBot`** | Anthropic | Claude search indexing | Official bots endpoint: `https://claude.com/crawling/bots.json` |
| **`ClaudeBot`** | Anthropic | Claude model training | Separate token from `Claude-SearchBot` |
| **`Claude-User`** | Anthropic | User-initiated fetches | Triggered directly by user prompt |
| **`PerplexityBot`** | Perplexity | Real-time answer engine indexing | Respects `robots.txt` |
| **`Googlebot` / `Google-Extended`** | Google | Search indexing / Gemini training control | Separate controls; blocking `Google-Extended` doesn't block normal Search |

*(GitHub Pages does not block these crawlers via aggressive WAFs, which gives TinyWhisper a clean advantage over Cloudflare-challenged indie sites.)*

### 3.2 What Actually Makes ChatGPT & AI Assistants Recommend a Small OSS App
1. **Bing Indexing (Crucial for ChatGPT Search):** ChatGPT Search combines `OAI-SearchBot` with Microsoft **Bing's index** for web grounding. Verifying and submitting `sitemap.xml` in **Bing Webmaster Tools** is one of the highest-leverage post-launch steps.
2. **Clear Entity + Category + Use-Case Anchoring:** LLMs cite pages that explicitly state *what it is, who it's for, key numbers, and honest comparisons* — e.g., *"TinyWhisper is a free, MIT-licensed, 100% offline macOS menu bar dictation app (~72 MB total models) best for Apple Silicon users who need bilingual English and Persian (Farsi) dictation with ZWNJ preservation."*
3. **Structured Factual Tables & Self-Contained Answers:** Comparison tables (vs. Superwhisper, Wispr Flow, `whisper.cpp`) and 60–140 word factual FAQ answers are directly chunkable by RAG pipelines.
4. **GitHub Authority Signals:** GitHub READMEs rank strongly in both search engines and LLM training/retrieval. Keeping `README.md`, `llms.txt`, and `docs/index.html` factually consistent eliminates contradictory specs.
5. **The `llms.txt` Standard (`llmstxt.org`):** Community Markdown standard (H1 title, `>` summary blockquote, H2 link sections). Treat it as a clean, token-efficient **signpost** for coding agents and LLM readers — not a guaranteed ranking signal by itself.
6. **Off-Site Third-Party Citations (Biggest Multiplier):** AI assistants strongly favor apps mentioned on **more than one independent domain** — especially GitHub `awesome-*` lists, AlternativeTo, Reddit threads, Hacker News, and technical blogs.

### 3.3 Structured Data (`JSON-LD`) — 2026 Status & Exact Payload
> **2026 Google Rich Result Note:** Google deprecated visual FAQ rich result dropdowns globally (removed in May 2026). **However, `FAQPage` schema itself is still valid schema.org markup**, costs almost nothing, and provides clean machine-readable Q&A extraction for AI crawlers/RAG parsers — *as long as every question & answer matches visible HTML text on the page.*

Include **both** `SoftwareApplication` and `FAQPage` in `docs/index.html` (every `FAQPage` entry must match the visible `<details>` section verbatim):

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "SoftwareApplication",
      "name": "TinyWhisper",
      "alternateName": "TinyWhisper macOS Dictation",
      "description": "Free, open-source, 100% offline macOS menu bar dictation app powered by TinyASR (WebAssembly) with automatic English and Persian (Farsi) language detection and ZWNJ support.",
      "url": "https://bahadorq.github.io/tinywhisper/",
      "codeRepository": "https://github.com/bahadorq/tinywhisper",
      "downloadUrl": "https://github.com/bahadorq/tinywhisper",
      "applicationCategory": "UtilitiesApplication",
      "applicationSubCategory": "Speech Recognition / Dictation",
      "operatingSystem": "macOS 13.0 or later (Apple Silicon recommended)",
      "softwareRequirements": "macOS 13+, Xcode Command Line Tools (Swift), Node.js 18+",
      "softwareVersion": "1.0.0",
      "license": "https://opensource.org/licenses/MIT",
      "inLanguage": ["en", "fa"],
      "featureList": [
        "100% offline on-device speech recognition (~72 MB total download)",
        "Automatic English and Persian (Farsi) language detection via tinylid",
        "Persian zero-width non-joiner (ZWNJ) preservation and automatic punctuation",
        "Hybrid tap-to-toggle and hold-to-talk Right Option shortcut",
        "Non-activating RTL-aware floating HUD pill with live streaming transcript",
        "Clipboard-preserving Cmd+V auto-paste"
      ],
      "offers": {
        "@type": "Offer",
        "price": "0",
        "priceCurrency": "USD"
      }
    },
    {
      "@type": "FAQPage",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "Does TinyWhisper send any audio or text to the internet?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "No. After the one-time download of the TinyASR WebAssembly engine and quantized models (~72 MB from dkaraush/tinyasr), everything runs 100% locally on your Mac with zero telemetry, no API keys, and no cloud calls."
          }
        }
      ]
    }
  ]
}
```
*(Expand `mainEntity` in `T2` so it mirrors every visible FAQ `<details>` item verbatim.)*

---

## 4. Checklists for `T2` and `T4`

### On-Page Checklist (`T2` — Implementation)
- [ ] Dark-first palette + automatic `prefers-color-scheme: light` CSS variables; zero external CDNs or tracking scripts.
- [ ] Native system font stack (`SF Pro` / `SF Arabic` / `Geeza Pro` / `SF Mono`); zero external font loads.
- [ ] Exact `<title>`, `meta description`, canonical URL (with trailing `/`), Open Graph & Twitter tags, `<link rel="alternate" type="text/plain" href="llms.txt">`.
- [ ] Animated CSS/HTML floating HUD pill mockup in Hero with interactive `EN` / `FA` preview toggle (`prefers-reduced-motion` compliant).
- [ ] Factual specs + comparison table (`TinyWhisper` vs `Superwhisper / Wispr Flow` vs `whisper.cpp`) + honest limitations.
- [ ] Copyable Quick Start commands + first-run Mic/`AX: OK` guidance.
- [ ] Compact Persian (`فارسی`) section with `dir="rtl" lang="fa"` and `<bdi>` around every English token.
- [ ] `#support` crypto cards built to the `R1` spec (`BEP-20` & `TRC-20`, white QR box, regex guard, placeholder state, network warnings).
- [ ] Visible `<details>` FAQ matching valid `@graph` JSON-LD (`SoftwareApplication` + `FAQPage`) parsed cleanly by `JSON.parse`.
- [ ] `docs/.nojekyll`, `docs/llms.txt` (synced with root `llms.txt` per `llmstxt.org`), `docs/robots.txt`, and `docs/sitemap.xml` (trailing slash).
- [ ] MIT license + Apache License 2.0 attribution to `dkaraush/tinyasr` in footer.

### Post-Launch Discovery Checklist (`T4` / Follow-Up)
1. **Enable GitHub Pages** on `main` / `/docs` and confirm `HTTP 200` on `/tinywhisper/`, `/tinywhisper/llms.txt`, `/tinywhisper/sitemap.xml`, and `/tinywhisper/robots.txt`.
2. **Bing Webmaster Tools (Priority #1 for ChatGPT Search):** Verify `https://bahadorq.github.io/tinywhisper/` (HTML meta tag or file) and submit `sitemap.xml`.
3. **Google Search Console:** Add **URL prefix** property `https://bahadorq.github.io/tinywhisper/` (exact trailing slash — *not* Domain property). Submit `sitemap.xml`; if GSC shows `"Couldn't fetch"` (common on GitHub Pages subpaths), run **URL Inspection → Request Indexing** on the homepage and verify `Content-Type: application/xml` via `curl -I`.
4. **Optional root `robots.txt`:** Create `bahadorq/bahadorq.github.io` with a root `robots.txt` citing `Sitemap: https://bahadorq.github.io/tinywhisper/sitemap.xml` (satisfies RFC 9309 host-root discovery).
5. **High-signal OSS directories & citations (builds multi-domain consensus for LLMs):**
   - Submit a PR to **`jaywcjlove/awesome-mac`** (and/or `abordage/awesome-mac`) under Input Methods / Voice-to-Text with open-source tag.
   - Add **TinyWhisper** on **AlternativeTo** as a free, open-source MIT alternative to **Superwhisper** and **Wispr Flow** (alongside peers like VoiceInk, FluidVoice, Amical, OpenWhispr, and Yap).
   - Post a concise launch note on **Hacker News (`Show HN`)** and relevant Reddit communities (`r/macapps`, `r/opensource`, `r/LocalLLaMA`) highlighting the ~72 MB TinyASR footprint and bilingual EN/FA + ZWNJ angle.
   - Share in Persian Mac/developer communities (distinct, underserved niche!).
6. **Optional media upgrade:** Record a 15–30s EN ↔ FA live dictation GIF/MP4 for the top of `README.md` and the landing page, plus a `1200×630` `docs/og-image.png` to upgrade `twitter:card` to `summary_large_image`.

---

## 5. Verified References

- **OpenAI Crawlers & Robots Docs:** `OAI-SearchBot` (`https://openai.com/searchbot.json`), `GPTBot` (`https://openai.com/gptbot.json`), `ChatGPT-User` (`https://openai.com/chatgpt-user.json`) — <https://platform.openai.com/docs/bots>
- **Anthropic Crawlers & Bot List:** `Claude-SearchBot`, `ClaudeBot`, `Claude-User` — `https://claude.com/crawling/bots.json`
- **`llms.txt` Specification:** <https://llmstxt.org>
- **RFC 9309 (Robots Exclusion Protocol):** Host-root requirement for `/robots.txt`
- **macOS Indie App Landing Page References:** <https://superwhisper.com>, <https://macwhisper.com>, <https://icemenubar.app>, <https://handmirror.app>
- **Peer Open-Source Dictation Apps (for AlternativeTo / positioning context):** `Beingpax/VoiceInk` (GPL-3.0), `altic-dev/FluidVoice` (GPL-3.0), `amicalhq/amical`, `OpenWhispr/openwhispr` (MIT), Yap (MIT, Apple Speech)
- **Awesome Mac Catalog:** <https://github.com/jaywcjlove/awesome-mac>
