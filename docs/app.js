(() => {
  "use strict";

  // Single source of truth for donation wallets.
  const WALLETS = [
    {
      id: "bep20",
      ticker: "BEP-20",
      network: "BNB Smart Chain",
      accepts: "BNB, USDT, USDC",
      address: "0x01653a095dB58EA2FDdD30D52d80C9D7d63911e5",
      pattern: /^0x[a-fA-F0-9]{40}$/,
      warningLabel: "BEP-20 only.",
      warning: "Do not send ERC-20 or TRC-20 tokens here. Token transfers need a small amount of BNB for gas.",
      explorerName: "BscScan",
      explorerBase: "https://bscscan.com/address/"
    },
    {
      id: "trc20",
      ticker: "TRC-20",
      network: "TRON Network",
      accepts: "TRX, USDT, USDC",
      address: "TFKPmWwC5ZPWRaad2q5eFKZVRnSUBh3m83",
      pattern: /^T[1-9A-HJ-NP-Za-km-z]{33}$/,
      warningLabel: "TRC-20 only.",
      warning: "Do not send BEP-20 or ERC-20 tokens here. USDT transfers need TRX or Energy for fees.",
      explorerName: "TronScan",
      explorerBase: "https://tronscan.org/#/address/"
    },
    {
      id: "solana",
      ticker: "SOL / SPL",
      network: "Solana",
      accepts: "SOL, USDT, USDC (SPL)",
      address: "3hjoXSq8JbVnwG1c74NU7bwxb84HmPKG429JbqLYqj3j",
      pattern: /^[1-9A-HJ-NP-Za-km-z]{32,44}$/,
      warningLabel: "Solana only.",
      warning: "Do not send BEP-20, TRC-20, or ERC-20 tokens here. SPL transfers need a tiny amount of SOL for fees.",
      explorerName: "Solscan",
      explorerBase: "https://solscan.io/account/"
    }
  ];

  const HUD_SAMPLES = {
    en: {
      badge: "EN",
      dir: "ltr",
      lang: "en",
      text: "Meeting notes are ready — let’s ship the offline macOS update this afternoon."
    },
    fa: {
      badge: "FA",
      dir: "rtl",
      lang: "fa",
      text: "یادداشت‌های جلسه آماده است؛ بیایید به‌روزرسانی آفلاین مک را همین امروز منتشر کنیم."
    }
  };

  function announce(message) {
    const region = document.getElementById("live-status");
    if (!region) return;
    region.textContent = "";
    setTimeout(() => {
      region.textContent = message;
    }, 20);
  }

  function isValidWallet(wallet) {
    return (
      typeof wallet.address === "string" &&
      !wallet.address.startsWith("REPLACE_WITH_") &&
      wallet.pattern.test(wallet.address)
    );
  }

  function copyText(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      return navigator.clipboard.writeText(text).catch(() => fallbackCopy(text));
    }
    return fallbackCopy(text);
  }

  function fallbackCopy(text) {
    return new Promise((resolve, reject) => {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try {
        const ok = document.execCommand("copy");
        document.body.removeChild(area);
        if (ok) resolve();
        else reject(new Error("Copy failed"));
      } catch (err) {
        document.body.removeChild(area);
        reject(err);
      }
    });
  }

  function wireCopyButton(button, getValue, label) {
    const defaultText = button.textContent;
    let timer = null;
    button.addEventListener("click", () => {
      const value = getValue();
      if (!value) return;
      copyText(value).then(() => {
        button.textContent = "Copied!";
        button.classList.add("is-copied");
        announce(label + " copied to clipboard.");
        if (timer) clearTimeout(timer);
        timer = setTimeout(() => {
          button.textContent = defaultText;
          button.classList.remove("is-copied");
        }, 2200);
      }).catch(() => {
        announce("Could not copy automatically. Please copy manually.");
      });
    });
  }

  function renderQrSvg(text, label) {
    if (!globalThis.LeanQR || typeof globalThis.LeanQR.generate !== "function") {
      return null;
    }
    const matrix = globalThis.LeanQR.generate(text, {
      minCorrectionLevel: globalThis.LeanQR.correction.M
    });
    const pad = 4;
    const total = matrix.size + pad * 2;
    let path = "";
    for (let y = 0; y < matrix.size; y++) {
      for (let x = 0; x < matrix.size; x++) {
        if (matrix.get(x, y)) {
          path += `M${x + pad} ${y + pad}h1v1h-1z`;
        }
      }
    }
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", `0 0 ${total} ${total}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
    svg.setAttribute("shape-rendering", "crispEdges");

    const bg = document.createElementNS(ns, "rect");
    bg.setAttribute("width", String(total));
    bg.setAttribute("height", String(total));
    bg.setAttribute("fill", "#FFFFFF");
    svg.appendChild(bg);

    const fg = document.createElementNS(ns, "path");
    fg.setAttribute("d", path);
    fg.setAttribute("fill", "#0B0D10");
    svg.appendChild(fg);

    return svg;
  }

  function buildPendingPlaceholder(ticker) {
    const wrap = document.createElement("div");
    wrap.className = "qr-pending-inner";
    const ns = "http://www.w3.org/2000/svg";
    const icon = document.createElementNS(ns, "svg");
    icon.setAttribute("viewBox", "0 0 24 24");
    icon.setAttribute("fill", "none");
    icon.setAttribute("stroke", "currentColor");
    icon.setAttribute("stroke-width", "1.6");
    icon.setAttribute("stroke-linecap", "round");
    icon.setAttribute("stroke-linejoin", "round");
    icon.setAttribute("aria-hidden", "true");
    icon.style.inlineSize = "34px";
    icon.style.blockSize = "34px";

    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "M3 7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7zm12 5h3");
    icon.appendChild(path);

    const label = document.createElement("span");
    label.textContent = `${ticker} wallet address pending`;

    wrap.appendChild(icon);
    wrap.appendChild(label);
    return wrap;
  }

  function buildAddressDisplay(wallet, valid) {
    const box = document.createElement("div");
    box.className = valid ? "addr-box is-live" : "addr-box";
    if (!valid) {
      box.textContent = wallet.address;
      return box;
    }
    const addr = wallet.address;
    const head = document.createElement("span");
    head.className = "addr-edge";
    head.textContent = addr.slice(0, 6);

    const mid = document.createTextNode(addr.slice(6, -6));

    const tail = document.createElement("span");
    tail.className = "addr-edge";
    tail.textContent = addr.slice(-6);

    box.appendChild(head);
    box.appendChild(mid);
    box.appendChild(tail);
    return box;
  }

  function renderWallets() {
    const container = document.getElementById("wallet-cards");
    if (!container) return;
    container.textContent = "";

    for (const wallet of WALLETS) {
      const valid = isValidWallet(wallet);

      const card = document.createElement("article");
      card.className = "wallet-card";
      card.id = `wallet-${wallet.id}`;

      const header = document.createElement("div");
      header.className = "wallet-header";

      const title = document.createElement("h3");
      title.className = "wallet-title";
      title.textContent = wallet.network;

      const ticker = document.createElement("span");
      ticker.className = "wallet-ticker";
      ticker.textContent = wallet.ticker;

      header.appendChild(title);
      header.appendChild(ticker);

      const accepts = document.createElement("p");
      accepts.className = "wallet-accepts";
      accepts.textContent = `Accepts: ${wallet.accepts}`;

      const qrFrame = document.createElement("div");
      qrFrame.className = valid ? "qr-frame" : "qr-frame is-pending";
      if (valid) {
        const svg = renderQrSvg(wallet.address, `${wallet.network} ${wallet.ticker} donation QR code`);
        if (svg) qrFrame.appendChild(svg);
        else qrFrame.appendChild(buildPendingPlaceholder(wallet.ticker));
      } else {
        qrFrame.appendChild(buildPendingPlaceholder(wallet.ticker));
      }

      const addrBox = buildAddressDisplay(wallet, valid);

      const actions = document.createElement("div");
      actions.className = "wallet-actions";

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "copy-btn";
      if (valid) {
        copyBtn.textContent = "Copy Address";
        copyBtn.setAttribute("aria-label", `Copy ${wallet.network} ${wallet.ticker} address`);
        wireCopyButton(copyBtn, () => wallet.address, `${wallet.ticker} address`);
      } else {
        copyBtn.textContent = "Address pending";
        copyBtn.disabled = true;
      }
      actions.appendChild(copyBtn);

      if (valid) {
        const explorer = document.createElement("a");
        explorer.className = "explorer-link";
        explorer.href = `${wallet.explorerBase}${encodeURIComponent(wallet.address)}`;
        explorer.target = "_blank";
        explorer.rel = "noopener noreferrer";
        explorer.textContent = `Verify on ${wallet.explorerName} →`;
        actions.appendChild(explorer);
      }

      const warning = document.createElement("p");
      warning.className = "wallet-warning";
      const strong = document.createElement("strong");
      strong.textContent = `Send on ${wallet.warningLabel} `;
      warning.appendChild(strong);
      warning.appendChild(document.createTextNode(wallet.warning));

      card.appendChild(header);
      card.appendChild(accepts);
      card.appendChild(qrFrame);
      card.appendChild(addrBox);
      card.appendChild(actions);
      card.appendChild(warning);

      container.appendChild(card);
    }
  }

  function wireHudPreview() {
    const buttons = document.querySelectorAll("[data-hud-lang]");
    const badge = document.getElementById("hud-badge");
    const transcript = document.getElementById("hud-transcript");
    if (!buttons.length || !badge || !transcript) return;

    for (const btn of buttons) {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-hud-lang");
        const sample = HUD_SAMPLES[key];
        if (!sample) return;

        for (const other of buttons) {
          other.setAttribute("aria-pressed", String(other === btn));
        }
        badge.textContent = sample.badge;
        transcript.setAttribute("dir", sample.dir);
        transcript.setAttribute("lang", sample.lang);
        transcript.textContent = sample.text;
      });
    }
  }

  function wireCommandCopyButtons() {
    const buttons = document.querySelectorAll("[data-copy]");
    for (const btn of buttons) {
      wireCopyButton(btn, () => btn.getAttribute("data-copy") || "", "Command");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    wireHudPreview();
    wireCommandCopyButtons();
    renderWallets();
  });
})();
