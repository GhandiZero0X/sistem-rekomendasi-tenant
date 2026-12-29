// static/js/i18n.js
(function (global) {
  "use strict";

  let dict = {};
  const dataEl = document.getElementById("jtr-i18n-data");
  if (dataEl && dataEl.textContent) {
    try {
      dict = JSON.parse(dataEl.textContent);
    } catch (e) {
      console.error("Failed to parse i18n dictionary:", e);
    }
  }

  const currentLang = (document.documentElement.getAttribute("lang") || "id").toLowerCase();

  function jtrT(keyPath, fallback = "") {
    const parts = String(keyPath || "").split(".");
    let cur = dict;
    for (const part of parts) {
      if (cur && typeof cur === "object" && Object.prototype.hasOwnProperty.call(cur, part)) {
        cur = cur[part];
      } else {
        return fallback;
      }
    }
    return typeof cur === "string" ? cur : fallback;
  }

  function formatPriceLabelLocalized(harga) {
    if (!harga) return "-";
    const normalized = String(harga).trim().toLowerCase();
    if (!normalized || normalized === "non_applicable") {
      return jtrT("filter.price_na", "-");
    }
    if (normalized === "murah") return jtrT("filter.price_cheap", "Murah");
    if (normalized === "sedang") return jtrT("filter.price_medium", "Sedang");
    if (normalized === "mahal") return jtrT("filter.price_expensive", "Mahal");
    return normalized.charAt(0).toUpperCase() + normalized.slice(1);
  }

  global.JTR_I18N = dict;
  global.JTR_LANG = currentLang;
  global.jtrT = jtrT;
  global.formatPriceLabelLocalized = formatPriceLabelLocalized;

  document.addEventListener("DOMContentLoaded", function () {
    const buttons = document.querySelectorAll(".jtr-lang-btn[data-lang]");
    if (!buttons.length) return;

    const csrfToken =
      document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

    buttons.forEach((btn) => {
      btn.addEventListener("click", async function () {
        const targetLang = btn.dataset.lang;
        if (!targetLang || targetLang === currentLang) return;

        buttons.forEach((b) => (b.disabled = true));
        try {
          const res = await fetch("/api/v1/lang", {
            method: "POST",
            credentials: "same-origin",
            headers: {
              "Content-Type": "application/json",
              Accept: "application/json",
              "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify({ lang: targetLang }),
          });
          if (res.ok) {
            global.location.reload();
          } else {
            buttons.forEach((b) => (b.disabled = false));
          }
        } catch (err) {
          console.error(err);
          buttons.forEach((b) => (b.disabled = false));
        }
      });
    });
  });
})(window);
