# Research (R1): Zero-KYC, Frictionless Crypto Donation UX (`BEP-20` & `TRC-20`)

**Ticket:** `R1` ([pages-and-donations-tickets.md](../specs/pages-and-donations-tickets.md))
**Feeds into:** `T2` (`docs/` GitHub Pages `#support` section)
**Constraints:** Zero KYC, zero backend/server, zero third-party CDNs or tracking scripts, direct self-custodial donations on **BNB Smart Chain (`BEP-20`, `0x...`)** and **TRON (`TRC-20`, `T...`)** only ([ADR 0001](../adr/0001-distribution-and-donations.md)).

---

## 1. Executive Summary

For a free, open-source macOS app hosted on GitHub Pages, the highest-trust, lowest-friction, and most privacy-preserving donation experience is **100% static, self-custodial network cards** paired with a **zero-dependency client-side SVG QR generator** (or pre-generated inline SVGs), **one-click copy with visual address verification**, and **explicit network/gas warnings**.

- **Do NOT use** third-party QR image APIs (e.g., `api.qrserver.com`), CDN scripts, hosted custodial gateways (NOWPayments, Cryptomus), or WalletConnect/Web3 "Connect Wallet" buttons as the primary flow.
- **DO use** raw-address QR codes rendered locally in the browser (e.g., `lean-qr` or Project Nayuki's MIT QR generator, ~2–4.5 KB gzipped) directly from a single `WALLETS` array in `docs/app.js`.
- **DO handle** placeholder addresses (`REPLACE_WITH_*`) gracefully with a clean `"Address pending"` SVG state so the site can launch cleanly before dedicated donation wallets are plugged in.

---

## 2. Approach Comparison Matrix

| Approach | KYC Required | Fees / Custody | Privacy & Censorship Resistance | External Dependencies | Works for Mobile & Exchange Users? | Verdict for TinyWhisper |
| --- | --- | --- | --- | --- | --- | --- |
| **1. Custom static cards (QR + Copy + warnings)** | **None** | **0%** / direct to self-custody | **Highest** — no third party sees donor IP, amount, or clicks | **None** (100% static) | **Yes** — works with Trust Wallet, MetaMask, TronLink, and centralized exchange withdrawals | **Recommended (Primary)** |
| **2. Self-hosted JS/SVG QR library** (e.g., `lean-qr`, Nayuki `qrcodegen`, `qrcode-svg`) | **None** | **0%** / direct to self-custody | **Highest** — QR matrix computed client-side, zero leaks | Tiny MIT JS file (~2–4.5 KB gzipped) or pre-rendered `.svg` | **Yes** — crisp vector scaling in light/dark themes | **Recommended (Pairing with #1)** |
| **3. Third-party QR image API** (e.g., `api.qrserver.com`) | None | 0% | **Poor** — leaks donor IP, `Referer`, and exact wallet address to a third party | External HTTPS request | Yes, but breaks offline/ad-blockers/censored networks | **Reject** |
| **4. Payment URI deep-links** (`ethereum:` EIP-681 / `tron:` / `tronlinkoutside://`) | None | 0% / direct | High | None | **Inconsistent** — breaks on desktop, exchange apps, and when wallet is on the wrong chain | **Optional secondary helper only** (never replace raw QR) |
| **5. Web3 "Connect Wallet" / WalletConnect** | None | 0% / direct | **Lower** — RPC & relay endpoints log IPs; many RPCs geo-block sanctioned regions | Heavy JS SDKs (100s of KB) + external WalletConnect relay/RPC | **Poor** for Iranian & mobile donors; increases phishing anxiety | **Reject** |
| **6. Hosted crypto gateways** (NOWPayments, Cryptomus) | **Yes** (business/ID verification) | ~0.4%–1% + custody/withdrawal risk | **Low** — custodial intermediary, can freeze funds or block regions | Hosted checkout iframe/redirect | Yes | **Reject** (violates ADR 0001) |
| **7. Self-hosted processors** (BTCPay Server, SHKeeper) | None | 0% (plus VPS cost ~$5–20/mo) | High (self-hosted) | Requires VPS, Docker/backend, ongoing ops | Yes | **Reject for v1** (overkill for voluntary tips) |
| **8. Open-source funding platforms** (Giveth, Geyser Fund) | None (wallet sign-in) | Minimal/0% on-chain | Medium (public platform profile) | External platform | Giveth targets EVM public goods (no TRC-20); Geyser is BTC/Lightning only | **Reject** (network mismatch) |
| **9. CoinTr.ee (`cointr.ee`, e.g., `cointr.ee/nbtv`)** | None | 0% / direct to self-custody | Medium (centralized Google Firebase host) | External React+Firebase web app | Lists BTC/ETH/BNB/TRX/USDT/XMR/ZEC, **no Solana**, ambiguous `USDT` network label | **Reject** (shutting down Dec 31, 2026) |

---

## 3. Deep-Dive Evaluation

### 3.1 Self-Hosted QR Libraries (Zero External Requests)

Three mature, dependency-free, MIT-compatible JavaScript/TypeScript options are suitable for direct vendoring into `docs/` (or running once at author time to emit static SVGs):

| Library | License | Bundle Size (approx.) | Output Format | Notes |
| --- | --- | --- | --- | --- |
| **`lean-qr`** (`davidje13/lean-qr`) | MIT | **< 4 KB gzipped** standard (~7 KB raw); **~2 KB gzipped** `nano` build | Raw matrix, SVG, Canvas | Modern ESM, ISO 18004 compliant, zero dependencies, smallest footprint |
| **Project Nayuki `QR-Code-generator`** | MIT | **~4–4.5 KB gzipped** (~11.5–12 KB raw) | Raw boolean module grid | Cleanest reference implementation of ISO/IEC 18004 Model 2; map modules into a single SVG `<path>` for crisp rendering |
| **`qrcode-svg`** (`papnkukn/qrcode-svg`) | MIT | Slightly larger (pure JS) | Ready-to-use SVG string (`join: true` single `<path>`) | Zero dependencies; works in both browser and Node.js |

**Recommendation:** Vendor **`lean-qr`** (or Nayuki's `qrcodegen` single-file build) locally under `docs/vendor/` with its MIT copyright notice, **or** generate crisp single-`<path>` inline SVG matrices dynamically from `WALLETS[].address` in `docs/app.js`. That way:
- Updating a donation address requires editing **one string** in `docs/app.js` — no separate image regeneration step.
- Zero external network requests ever leave the user's browser.
- SVG renders razor-sharp on Retina macOS displays and prints cleanly.

**Quiet zone & contrast rule:** Always render QR codes on a **pure white (`#FFFFFF`) background with dark modules (`#0B0D10`) and at least 4 modules of quiet-zone padding** — even in Dark Mode! Many mobile wallet scanners (especially older Android cameras and exchange apps) fail to read inverted (light-on-dark) QR codes.

### 3.2 URI Schemes, Deep Links & Web3 Connect Buttons

#### BEP-20 (BNB Smart Chain, Chain ID `56`) — EIP-681
EIP-681 defines contract-call URIs for EVM chains:
```text
# Template for ERC-20 / BEP-20 token transfer
ethereum:<token_contract>@<chain_id>/transfer?address=<recipient>&uint256=<amount_in_wei>

# Example: 10 USDT (BEP-20, 18 decimals on BSC — NOT 6!)
ethereum:0x55d398326f99059fF775485246999027B3197955@56/transfer?address=<RECIPIENT>&uint256=10000000000000000000
```
*Pitfalls found in practice:*
- **Decimals mismatch trap:** USDT on Ethereum uses **6 decimals**, while USDT on BNB Smart Chain (`0x55d398326f99059fF775485246999027B3197955`) uses **18 decimals**. Getting this wrong causes catastrophic over/under-amount prompts.
- **Chain switching fragility:** Trust Wallet parses `@56` reasonably well, but MetaMask (desktop & mobile) may show a network mismatch error or require manual chain switching if the user is on Ethereum Mainnet.
- **Exchange app incompatibility:** Centralized exchange withdrawal scanners expect a **plain `0x...` address**. Scanning an `ethereum:0x55d3...@56/transfer?...` URI often fails with *"Invalid address"*!

#### TRON (`TRC-20`, Chain ID `0x2b6653dc`) — URIs & Deep Links
- A generic `tron:<address>?amount=<v>&token=<c>` URI has **inconsistent support** across mobile wallets.
- **TronLink** uses a proprietary URL-encoded JSON deep link:
  `tronlinkoutside://pull.activity?param=<encodedJSON>` (mainnet `chainId: "0x2b6653dc"`, USDT TRC-20 contract `TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t`, **6 decimals**, 1 TRX = `1,000,000` SUN).
- **Trust Wallet** uses a universal link (`https://link.trustwallet.com/open_url?coin_id=195&url=...`) designed to open a dApp browser — which still requires TronWeb + adapter JS (`@tronweb3/tronwallet-adapter-trust`).

#### Why Web3 "Connect Wallet" Hurts TinyWhisper Donors
1. **Geo-restrictions & VPN friction:** Many public WalletConnect relays, Infura/Alchemy RPC nodes, and wallet CDNs throttle or block IPs from sanctioned regions — hurting Iranian users who are a core audience for bilingual EN/FA dictation.
2. **Security/trust backlash:** Open-source Mac users are understandably wary of clicking "Connect Wallet" on an unfamiliar static page (signature-drainer fatigue). A plain read-only address + QR code is **provably incapable** of requesting malicious approvals or signatures.
3. **Mobile & exchange donors:** Many supporters send tips from an exchange withdrawal screen or a separate phone wallet. Copying a plain address or scanning a plain-address QR works universally in **100%** of apps.
4. **Zero bloat:** Skipping ethers/viem/TronWeb/WalletConnect saves ~300–600 KB of JS and eliminates third-party dependency supply-chain risk.

**Verdict:** Primary QR code and Copy button must **always** contain the **raw wallet address only** (`0x...` or `T...`). Optional `"Suggested amounts"` chips (e.g., `$5`, `$15`, `$30`) can be purely informational captions or omitted entirely to keep the UI calm and honest — never silently rewrite the QR into an incompatible EIP-681 or TronLink payload.

### 3.3 Zero-KYC Hosted / Self-Hosted Alternatives (Why Stay Static?)
- **NOWPayments / Cryptomus:** Require business/KYC verification and act as custodial intermediaries. Unsuitable for an anonymous, zero-KYC open-source repo.
- **SHKeeper:** Lightweight open-source self-hosted processor supporting BTC, ETH, LTC, TRON, BNB, USDT, USDC with zero KYC — good option *only* if TinyWhisper ever sells paid licenses or needs automated order webhooks. Overkill for voluntary tips.
- **BTCPay Server:** Gold-standard self-hosted Bitcoin/Lightning processor, but heavy to maintain and does not natively target BEP-20/TRC-20 voluntary tip cards cleanly.
- **Giveth / Geyser Fund:** Great zero-KYC public-goods/crowdfunding UIs, but neither matches TinyWhisper's exact BEP-20 + TRC-20 static GitHub Pages goal.
- **CoinTr.ee (`cointr.ee`, e.g., `cointr.ee/nbtv`):** Legitimate, non-custodial, zero-KYC crypto "link-in-bio" page (React + Google Firebase) used by creators like Naomi Brockwell (NBTV). **Not recommended for TinyWhisper** because:
  1. Its live frontend bundle displays a shutdown banner: **`"CoinTr.ee will be shutting down December 31, 2026"`**.
  2. Its supported asset list lacks **Solana (`SOL / SPL`)**.
  3. It labels **`USDT`** generically without explicit network separation (`BEP-20` vs `TRC-20` vs `ERC-20`), increasing donor error risk.
  4. It depends on a centralized third-party Firebase backend rather than TinyWhisper's static GitHub Pages host.
- **Static OSS inspiration:** Projects like `kraiwen23/crypto-jar` (static Cloudflare Pages donation widget) and `thebrandonlucas/bitcoin-qr` (zero-dependency QR web component) validate the pure client-side pattern.

---

## 4. Recommended UI/UX Specification for `T2` (`#support`)

### 4.1 Wireframe Layout

**Desktop (≥ 768px): Two balanced side-by-side cards (no hidden tabs!)**
Showing both networks side-by-side lets visitors immediately compare fees/networks at a glance with zero extra clicks (only 2 networks exist, so tabs add friction without reducing clutter).

```text
+-------------------------------------------------------------------+
|  SUPPORT TINYWHISPER                                              |
|  TinyWhisper is free and MIT-licensed. If it saves you time,      |
|  voluntary crypto tips help fund future updates (no KYC, direct). |
|                                                                   |
|  +---------------------------+   +-----------------------------+  |
|  | [BNB badge] BEP-20        |   | [TRX badge] TRC-20          |  |
|  | BNB Smart Chain           |   | TRON Network                |  |
|  | Accepts: BNB, USDT, USDC  |   | Accepts: TRX, USDT, USDC    |  |
|  |                           |   |                             |  |
|  |    +-----------------+    |   |    +-----------------+      |  |
|  |    |   WHITE QR BOX  |    |   |    |   WHITE QR BOX  |      |  |
|  |    |  (4-mod quiet)  |    |   |    |  (4-mod quiet)  |      |  |
|  |    +-----------------+    |   |    +-----------------+      |  |
|  |                           |   |                             |  |
|  |  0x1234... (chunked full) |   |  TAbcde... (chunked full)   |  |
|  |  [ Copy Address ]  [Scan] |   |  [ Copy Address ]  [Scan]   |  |
|  |                           |   |                             |  |
|  |  ! Send only on BEP-20.   |   |  ! Send only on TRC-20.     |  |
|  |    Do not send ERC-20 /   |   |    Do not send BEP-20 /     |  |
|  |    TRC-20. Keep tiny BNB  |   |    ERC-20. Requires TRX or  |  |
|  |    for gas.               |   |    Energy for USDT fees.    |  |
|  |                           |   |                             |  |
|  |  Verify on BscScan ->     |   |  Verify on TronScan ->      |  |
|  +---------------------------+   +-----------------------------+  |
|                                                                   |
|  Note: Non-custodial addresses — no Memo/Tag required.            |
|  Always double-check the first 6 and last 6 characters after      |
|  pasting into your wallet.                                        |
+-------------------------------------------------------------------+
```

**Mobile (< 768px):** Single column stack, QR box centered (`176px × 176px`), Copy button full-width (`min-height: 44px` touch target).

### 4.2 Micro-Interactions & Security Details
1. **Address verification (anti-clipboard-hijack):**
   - Display the full address in a monospace box (`word-break: break-all` or `overflow-wrap: anywhere`) with the **first 6 and last 6 characters subtly bolded/tinted** so donors can visually spot clipboard-replacing malware before hitting Send.
2. **One-click Copy flow:**
   - Use `navigator.clipboard.writeText(address)` with a `<textarea>` `execCommand("copy")` fallback for restricted browsers.
   - Change button label to **`Copied!`** with a checkmark icon for **2.2 seconds**, plus a polite `aria-live="polite"` announcement for screen readers.
   - When `address` starts with `REPLACE_WITH_`:
     - Show a clean monochrome SVG placeholder (`"Wallet address pending"` — dashed border, subtle lock/wallet icon, **never** a broken `<img>` or fake scannable QR).
     - Disable the Copy button and label it `"Address pending"`.
     - Hide the explorer link (`BscScan` / `TronScan`) until a valid address is configured.
3. **Format sanity check before rendering QR:**
   - Validate `BEP-20`: `/^0x[a-fA-F0-9]{40}$/`
   - Validate `TRC-20`: `/^T[1-9A-HJ-NP-Za-km-z]{33}$/`
   - Only invoke the local QR renderer when the address matches its network's regex; otherwise fall back to the pending/invalid placeholder badge. This prevents accidentally turning a typo into a scannable burn address!
4. **Network-mismatch & fee warnings (concise, scannable):**
   - **BEP-20 card:** *"Send only on **BNB Smart Chain (BEP-20)**. Do not send TRC-20 or Ethereum Mainnet (ERC-20) funds here. Token transfers require a tiny amount of **BNB** for gas."*
   - **TRC-20 card:** *"Send only on **TRON (TRC-20)**. Do not send BEP-20 or ERC-20 funds here. USDT transfers require **TRX** or Energy for network fees."*
   - **Global footnote:** *"Direct self-custodial wallets — no Memo/Tag required. Thank you for supporting open-source software."*
   - *(Optional subtle note inside a collapsible `<details>`)*: Reference official token contract addresses so cautious donors can verify token identity (`BEP-20 USDT: 0x55d3...7955`, `TRC-20 USDT: TR7NHq...Lj6t`).
5. **Persian section cross-link:**
   - Include a short RTL callout link in the Persian (`فارسی`) section pointing to `#support` (wrapping `BEP-20` and `TRC-20` in `<bdi>` tags) noting that voluntary crypto support works globally with zero bank cards or KYC.

### 4.3 Suggested `WALLETS` Schema for `docs/app.js`
```js
const WALLETS = [
  {
    id: "bep20",
    ticker: "BEP-20",
    network: "BNB Smart Chain",
    accepts: "BNB, USDT, USDC",
    address: "REPLACE_WITH_BEP20_ADDRESS",
    pattern: /^0x[a-fA-F0-9]{40}$/,
    warning: "Send only on BNB Smart Chain (BEP-20). Do not send TRC-20 tokens here. Token transfers need a small amount of BNB for gas.",
    explorerName: "BscScan",
    explorerBase: "https://bscscan.com/address/"
  },
  {
    id: "trc20",
    ticker: "TRC-20",
    network: "TRON Network",
    accepts: "TRX, USDT, USDC",
    address: "REPLACE_WITH_TRC20_ADDRESS",
    pattern: /^T[1-9A-HJ-NP-Za-km-z]{33}$/,
    warning: "Send only on TRON (TRC-20). Do not send BEP-20 tokens here. TRC-20 transfers need TRX or Energy for fees.",
    explorerName: "TronScan",
    explorerBase: "https://tronscan.org/#/address/"
  }
];
```

### 4.4 Privacy & Operational Recommendations (For Maintainer)
- Use **fresh, dedicated wallet addresses** solely for TinyWhisper (never reuse a personal/exchange-linked address).
- **Never** publish private keys, seed phrases, or exchange deposit addresses that require a Memo/Tag.
- Double-check checksum capitalization for the BEP-20 (`0x...`) address (EIP-55) and Base58Check integrity for the TRC-20 (`T...`) address before committing.
- Because `github.com/bahadorq/tinywhisper` is public, **wallet addresses are permanently visible** in git history once committed — treat them as public donation endpoints only.

---

## 5. Verified References

- **EIP-681 (Transaction Request URIs):** <https://ethereum.org> (`EIP-681` specification for `ethereum:<contract>@<chainId>/transfer?...`)
- **Chain IDs & Gas / Token Standards:** BNB Smart Chain (`chainId: 56`, USDT BEP-20 `0x55d398326f99059fF775485246999027B3197955`, 18 decimals); TRON Mainnet (`chainId: 0x2b6653dc`, USDT TRC-20 `TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t`, 6 decimals).
- **QR Code Libraries (MIT, Zero Dependencies):**
  - `lean-qr` — <https://github.com/davidje13/lean-qr>
  - Project Nayuki QR Code Generator — <https://www.nayuki.io/page/qr-code-generator-library> / <https://github.com/nayuki/QR-Code-generator>
  - `qrcode-svg` — <https://www.npmjs.com/package/qrcode-svg>
- **TRON DeepLink & Adapter Docs:**
  - TronLink DeepLink documentation (`tronlinkoutside://pull.activity?param=...`) — <https://www.tronlink.org>
  - Trust Wallet Universal Link (`coin_id=195` for TRON) — <https://trustwallet.com>
  - `@tronweb3/tronwallet-adapter-trust` — <https://www.npmjs.com/package/@tronweb3/tronwallet-adapter-trust>
- **Open-Source Static Donation Examples:**
  - `kraiwen23/crypto-jar` — <https://github.com/kraiwen23/crypto-jar>
  - `thebrandonlucas/bitcoin-qr` — <https://github.com/thebrandonlucas/bitcoin-qr>
- **Self-Hosted Alternative (for future reference only):** SHKeeper (MIT/OSS multi-chain processor supporting TRON & BNB).
