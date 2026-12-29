// static/js/utils.js
(function (global) {
  "use strict";

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatPriceLabel(harga) {
    if (!harga) return "-";
    const normalized = String(harga).trim().toLowerCase();
    if (!normalized || normalized === "non_applicable") {
      return "-";
    }
    return normalized.charAt(0).toUpperCase() + normalized.slice(1);
  }

  function safeTenantImageSrc(gambar) {
    const clean = String(gambar || "").trim();
    if (!clean || clean.includes("..") || clean.includes("/") || clean.includes("\\")) {
      return "/static/images/logo.png";
    }
    return `/static/images/tenant/${encodeURIComponent(clean)}`;
  }

  function extractTerminalClient(lokasi) {
    const text = String(lokasi || "").trim();
    if (!text) return "Unknown";
    const nonTerm = text.match(/\bnon[\s-]*terminal\s*(\d+)\b/i) || text.match(/\bnon[\s-]*t(\d+)\b/i);
    if (nonTerm) return `Non-T${nonTerm[1]}`;
    if (/\bnon[\s-]*terminal\b/i.test(text)) return "Non-Terminal";
    const term = text.match(/\bterminal\s*(\d+)\b/i) || text.match(/\bt(\d+)\b/i);
    if (term) return `T${term[1]}`;
    return "Unknown";
  }

  function setButtonLoading(btn, isLoading, loadingText = "Memproses...") {
    if (!btn) return;
    if (isLoading) {
      if (!btn.dataset.originalHtml) {
        btn.dataset.originalText = btn.textContent.trim();
      }
      btn.disabled = true;
      btn.textContent = "";
      const spinner = document.createElement("span");
      spinner.className = "spinner-border spinner-border-sm me-2";
      spinner.setAttribute("aria-hidden", "true");
      btn.appendChild(spinner);
      btn.appendChild(document.createTextNode(loadingText));
    } else {
      btn.disabled = false;
      if (btn.dataset.originalText) {
        btn.textContent = btn.dataset.originalText;
      }
    }
  }

  function showJtrToast(message, variant = "info") {
    const container = document.getElementById("jtrToastContainer");
    if (!container || typeof global.bootstrap === "undefined") {
      return;
    }

    const bgMap = {
      success: "text-bg-success",
      danger: "text-bg-danger",
      warning: "text-bg-warning",
      info: "text-bg-primary",
    };

    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center border-0 ${bgMap[variant] || bgMap.info}`;
    toastEl.setAttribute("role", "status");
    toastEl.setAttribute("aria-live", "polite");
    toastEl.setAttribute("aria-atomic", "true");

    const flex = document.createElement("div");
    flex.className = "d-flex";

    const body = document.createElement("div");
    body.className = "toast-body fw-medium";
    body.textContent = String(message || "");

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className =
      variant === "warning"
        ? "btn-close me-2 m-auto"
        : "btn-close btn-close-white me-2 m-auto";
    closeBtn.setAttribute("data-bs-dismiss", "toast");
    closeBtn.setAttribute("aria-label", "Tutup notifikasi");

    flex.appendChild(body);
    flex.appendChild(closeBtn);
    toastEl.appendChild(flex);
    container.appendChild(toastEl);

    const toast = new global.bootstrap.Toast(toastEl, { delay: 3800 });
    toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
    toast.show();
  }

  function showJtrConfirm({
    title = "Konfirmasi Tindakan",
    message = "Apakah Anda yakin ingin melanjutkan?",
    confirmLabel = "Ya, Lanjutkan",
    confirmClass = "btn-danger",
    onConfirm,
  }) {
    const modalEl = document.getElementById("jtrConfirmModal");
    if (!modalEl || typeof global.bootstrap === "undefined") return;

    const titleEl = modalEl.querySelector("#jtrConfirmModalLabel");
    const msgEl = modalEl.querySelector("#jtrConfirmModalBody");
    const okBtn = modalEl.querySelector("#jtrConfirmModalBtn");

    if (titleEl) titleEl.textContent = title;
    if (msgEl) msgEl.textContent = message;

    const freshBtn = okBtn.cloneNode(true);
    freshBtn.className = `btn ${confirmClass} px-4`;
    freshBtn.textContent = confirmLabel;
    freshBtn.disabled = false;
    freshBtn.dataset.originalText = confirmLabel;
    okBtn.parentNode.replaceChild(freshBtn, okBtn);

    const modal = global.bootstrap.Modal.getOrCreateInstance(modalEl);

    freshBtn.addEventListener("click", async () => {
      if (typeof onConfirm !== "function") {
        modal.hide();
        return;
      }
      setButtonLoading(freshBtn, true, "Memproses...");
      try {
        await onConfirm();
        modal.hide();
      } finally {
        setButtonLoading(freshBtn, false);
      }
    });

    modal.show();
  }

  global.escapeHtml = escapeHtml;
  global.formatPriceLabel = formatPriceLabel;
  global.safeTenantImageSrc = safeTenantImageSrc;
  global.extractTerminalClient = extractTerminalClient;
  global.setButtonLoading = setButtonLoading;
  global.showJtrToast = showJtrToast;
  global.showJtrConfirm = showJtrConfirm;
})(window);
