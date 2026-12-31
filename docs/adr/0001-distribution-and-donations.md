# ADR 0001: Free Distribution, Zero-KYC Crypto Donations, and GitHub Pages Site

## Status
Accepted (2026-12-31)

## Context
TinyWhisper is published as a free, MIT-licensed macOS dictation app on GitHub (`bahadorq/tinywhisper`). We want users to install directly from GitHub with zero checkout friction, support the project voluntarily with minimal personal-data exposure, and maximize discoverability for both search engines and AI assistants. GitHub Sponsors relies on Stripe Express (requiring supported-country residence, government ID KYC, and IRS W-8BEN/W-9 tax forms), and Gumroad adds an unwanted checkout step in front of a free repo. Upstream `dkaraush/tinyasr` is licensed under **Apache License 2.0**, permitting redistribution and commercial use with attribution/notice.

## Decision
1. **Keep distribution direct on GitHub (no Gumroad):** Users clone/build straight from `github.com/bahadorq/tinywhisper`. No paywall or checkout wall.
2. **Use self-custodial crypto donations only (no GitHub Sponsors / Stripe):** Support **two networks only** — **BNB Smart Chain (`BEP-20`, `0x...`)** and **TRON (`TRC-20`, `T...`)** — accepting native coins (BNB / TRX) and tokens (e.g. USDT, USDC) on matching networks. Use placeholders in the initial commit until fresh dedicated wallet addresses are supplied. Include clear network-matching warnings.
3. **Host a static landing page on GitHub Pages from `docs/` on `main`:** Single-page site (`.nojekyll`) with English primary content, a compact Persian (`فارسی`) section, one-click Copy buttons + inline QR codes for both wallets, JSON-LD structured data, and a synced `llms.txt` copy. Keep personal data out of all public files (including ADRs).
4. **Wire native GitHub Sponsor button via `.github/FUNDING.yml`:** Use `custom: ["https://bahadorq.github.io/tinywhisper/#support"]` pointing to the crypto support section.
5. **Preserve upstream licensing:** Add explicit Apache 2.0 attribution for `dkaraush/tinyasr` in `README.md`, `NOTICE`, and the landing page.
6. **Do not rebuild the installed local app now:** Add the subtle `"Support TinyWhisper"` link in `src/SettingsWindow.swift` (and menu bar) in source only, deferring any `./build.sh --install` until v1.1 so the user's existing macOS Accessibility approval (`AX: OK`) is not invalidated.

## Consequences
- Zero KYC, zero payment processor fees, zero personal data exposure, and accessible to both global and Iranian supporters.
- Donation addresses are easy to swap/update in one place without touching Stripe or third-party accounts.
- Users must supply their own matching network (`BEP-20` vs `TRC-20`); UI cards must display explicit network warnings and QR codes.
- GitHub Pages exposes `docs/` publicly, so no personal data, local paths, or `HANDOFF.md` may live inside `docs/`.
- Future v1.1 rebuilds will bundle the new in-app Support link alongside any feature additions (e.g., optional local LLM cleanup).

## Amendment (2026-12-31)
- Added **Solana (`SOL / SPL`)** as a third self-custodial, zero-KYC network alongside **BEP-20 (`0x...`)** and **TRC-20 (`T...`)**.
- Replaced initial placeholders in `docs/app.js` with dedicated live public wallet addresses for all three networks.
