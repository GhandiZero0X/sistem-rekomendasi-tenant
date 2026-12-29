// static/js/compare.js
(function (global) {
  "use strict";

  const MAX_COMPARE = 3;
  const selected = new Map();

  function tr(key, fallback) {
    return typeof global.jtrT === "function" ? global.jtrT(key, fallback) : fallback;
  }

  function formatPrice(harga) {
    if (typeof global.formatPriceLabelLocalized === "function") {
      return global.formatPriceLabelLocalized(harga);
    }
    if (typeof global.formatPriceLabel === "function") {
      return global.formatPriceLabel(harga);
    }
    return harga || "-";
  }

  function syncButtons() {
    document.querySelectorAll(".jtr-compare-btn[data-id]").forEach((btn) => {
      const id = String(btn.dataset.id || "");
      const isSelected = id !== "" && selected.has(id);
      btn.classList.toggle("is-selected", isSelected);
      btn.setAttribute("aria-pressed", isSelected ? "true" : "false");

      btn.textContent = "";
      const icon = document.createElement("i");
      icon.className = isSelected ? "bi bi-check2" : "bi bi-plus-lg";
      icon.setAttribute("aria-hidden", "true");
      btn.appendChild(icon);
      btn.appendChild(
        document.createTextNode(
          " " + (isSelected ? tr("compare.selected_btn", "Dipilih") : tr("compare.add_btn", "+ Bandingkan").replace(/^\+\s*/, ""))
        )
      );
    });
  }

  function renderFloatingBar() {
    const bar = document.getElementById("compareFloatingBar");
    const chipsWrap = document.getElementById("compareSelectedChips");
    const countBadge = document.getElementById("compareCountBadge");
    const openBtn = document.getElementById("openCompareModalBtn");

    if (!bar || !chipsWrap || !countBadge) return;

    if (selected.size === 0) {
      bar.classList.add("d-none");
      chipsWrap.textContent = "";
      return;
    }

    bar.classList.remove("d-none");
    countBadge.textContent = `${selected.size}/${MAX_COMPARE}`;
    if (openBtn) openBtn.disabled = false;

    chipsWrap.textContent = "";
    const frag = document.createDocumentFragment();

    selected.forEach((tenant, id) => {
      const chip = document.createElement("div");
      chip.className = "jtr-compare-chip";

      const thumb = document.createElement("img");
      thumb.src = tenant.gambar || "/static/images/logo.png";
      thumb.alt = "";
      thumb.width = 24;
      thumb.height = 24;
      thumb.className = "rounded-circle object-fit-cover flex-shrink-0";

      const label = document.createElement("span");
      label.className = "jtr-compare-chip-name";
      label.textContent = tenant.nama;

      const rmBtn = document.createElement("button");
      rmBtn.type = "button";
      rmBtn.className = "jtr-compare-chip-remove";
      rmBtn.dataset.removeId = id;
      rmBtn.setAttribute("aria-label", `${tr("compare.remove_aria", "Hapus dari perbandingan")}: ${tenant.nama}`);
      const rmIcon = document.createElement("i");
      rmIcon.className = "bi bi-x";
      rmIcon.setAttribute("aria-hidden", "true");
      rmBtn.appendChild(rmIcon);

      chip.appendChild(thumb);
      chip.appendChild(label);
      chip.appendChild(rmBtn);
      frag.appendChild(chip);
    });

    chipsWrap.appendChild(frag);
  }

  function renderCompareModal() {
    const body = document.getElementById("compareModalBody");
    if (!body) return;
    body.textContent = "";

    const items = Array.from(selected.values());
    if (items.length === 0) return;

    if (items.length === 1) {
      const hint = document.createElement("div");
      hint.className = "alert alert-info py-2 px-3 small mb-3";
      hint.setAttribute("role", "status");
      hint.textContent = tr(
        "compare.one_item_hint",
        "Pilih 1–2 tenant lagi untuk membandingkan lebih banyak metrik secara berdampingan."
      );
      body.appendChild(hint);
    }

    const ratings = items.map((t) => Number(t.rating) || 0);
    const reviews = items.map((t) => Number(t.review) || 0);
    const maxRating = Math.max(...ratings);
    const minRating = Math.min(...ratings);
    const maxReview = Math.max(...reviews);
    const minReview = Math.min(...reviews);

    const wrap = document.createElement("div");
    wrap.className = "table-responsive";

    const table = document.createElement("table");
    table.className = "table table-bordered align-middle jtr-compare-table mb-0";

    // Header
    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    const metricTh = document.createElement("th");
    metricTh.scope = "col";
    metricTh.className = "bg-light text-secondary";
    metricTh.style.minWidth = "140px";
    metricTh.textContent = tr("compare.metric_col", "Metrik");
    headRow.appendChild(metricTh);

    items.forEach((tenant) => {
      const th = document.createElement("th");
      th.scope = "col";
      th.className = "text-center bg-light";
      th.style.minWidth = "180px";
      th.textContent = tenant.nama;
      headRow.appendChild(th);
    });
    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");

    function appendRow(label, renderCellFn) {
      const trEl = document.createElement("tr");
      const th = document.createElement("th");
      th.scope = "row";
      th.className = "text-secondary fw-semibold bg-light bg-opacity-50";
      th.textContent = label;
      trEl.appendChild(th);

      items.forEach((tenant) => {
        const td = document.createElement("td");
        td.className = "text-center";
        renderCellFn(td, tenant);
        trEl.appendChild(td);
      });
      tbody.appendChild(trEl);
    }

    // 1. Foto
    appendRow(tr("compare.photo", "Foto"), (td, tenant) => {
      const img = document.createElement("img");
      img.src = tenant.gambar || "/static/images/logo.png";
      img.alt = tenant.nama;
      img.width = 140;
      img.height = 88;
      img.className = "rounded border object-fit-cover";
      td.appendChild(img);
    });

    // 2. Nama Brand
    appendRow(tr("compare.brand", "Nama Brand"), (td, tenant) => {
      td.classList.add("fw-bold");
      td.textContent = tenant.nama;
    });

    // 3. Terminal & Area
    appendRow(tr("compare.terminal_area", "Terminal & Area"), (td, tenant) => {
      if (tenant.terminal) {
        const badge = document.createElement("span");
        badge.className = "jtr-badge-teal d-inline-block mb-1";
        badge.textContent = tenant.terminal;
        td.appendChild(badge);
        td.appendChild(document.createElement("br"));
      }
      const locSpan = document.createElement("span");
      locSpan.className = "small text-secondary";
      locSpan.textContent = tenant.lokasi || "-";
      td.appendChild(locSpan);
    });

    // 4. Jenis Usaha
    appendRow(tr("compare.business_type", "Jenis Usaha"), (td, tenant) => {
      const badge = document.createElement("span");
      badge.className = "jtr-badge-navy";
      badge.textContent = tenant.jenis || "-";
      td.appendChild(badge);
    });

    // 5. Rentang Harga
    appendRow(tr("compare.price_range", "Rentang Harga"), (td, tenant) => {
      td.classList.add("fw-semibold");
      td.textContent = formatPrice(tenant.harga);
    });

    // 6. Rating (highlight tertinggi bila >= 2 & ada pembeda)
    appendRow(tr("compare.rating", "Rating"), (td, tenant) => {
      const val = Number(tenant.rating) || 0;
      const isHighest = items.length >= 2 && val === maxRating && maxRating > minRating;
      td.classList.add("tabular-nums", "fw-semibold");
      if (isHighest) td.classList.add("jtr-compare-best-cell");

      const wrapVal = document.createElement("div");
      wrapVal.className = "d-inline-flex align-items-center justify-content-center gap-1";
      const star = document.createElement("i");
      star.className = "bi bi-star-fill jtr-stat-star";
      star.setAttribute("aria-hidden", "true");
      wrapVal.appendChild(star);
      wrapVal.appendChild(document.createTextNode(` ${tenant.rating ?? "-"}`));
      td.appendChild(wrapVal);

      if (isHighest) {
        td.appendChild(document.createElement("br"));
        const hi = document.createElement("span");
        hi.className = "jtr-badge-approved mt-1 d-inline-block";
        hi.textContent = tr("compare.highest_badge", "Tertinggi");
        td.appendChild(hi);
      }
    });

    // 7. Jumlah Review (highlight tertinggi bila >= 2 & ada pembeda)
    appendRow(tr("compare.total_reviews", "Jumlah Review"), (td, tenant) => {
      const val = Number(tenant.review) || 0;
      const isHighest = items.length >= 2 && val === maxReview && maxReview > minReview;
      td.classList.add("tabular-nums", "fw-semibold");
      if (isHighest) td.classList.add("jtr-compare-best-cell");

      td.textContent = String(tenant.review ?? "0");
      if (isHighest) {
        td.appendChild(document.createElement("br"));
        const hi = document.createElement("span");
        hi.className = "jtr-badge-approved mt-1 d-inline-block";
        hi.textContent = tr("compare.highest_badge", "Tertinggi");
        td.appendChild(hi);
      }
    });

    table.appendChild(tbody);
    wrap.appendChild(table);
    body.appendChild(wrap);
  }

  function toggleTenant(dataset) {
    const id = String(dataset.id || "");
    if (!id) return;

    if (selected.has(id)) {
      selected.delete(id);
    } else {
      if (selected.size >= MAX_COMPARE) {
        if (typeof global.showJtrToast === "function") {
          global.showJtrToast(
            tr("compare.max_limit_msg", "Maksimal 3 tenant dapat dibandingkan sekaligus."),
            "warning"
          );
        }
        return;
      }
      selected.set(id, {
        id,
        nama: dataset.nama || "-",
        jenis: dataset.jenis || "-",
        lokasi: dataset.lokasi || "-",
        terminal: dataset.terminal || "",
        rating: dataset.rating ?? "-",
        review: dataset.review ?? "0",
        harga: dataset.harga || "",
        gambar: dataset.gambar || "/static/images/logo.png",
      });
    }

    syncButtons();
    renderFloatingBar();
  }

  global.jtrCompare = {
    syncButtons,
    toggleTenant,
  };

  document.addEventListener("DOMContentLoaded", function () {
    // Delegated click handler untuk tombol "+ Bandingkan" pada seluruh kartu
    document.addEventListener("click", function (e) {
      const compareBtn = e.target.closest(".jtr-compare-btn[data-id]");
      if (compareBtn) {
        e.preventDefault();
        e.stopPropagation();
        toggleTenant(compareBtn.dataset);
        return;
      }

      const removeBtn = e.target.closest(".jtr-compare-chip-remove[data-remove-id]");
      if (removeBtn) {
        selected.delete(String(removeBtn.dataset.removeId));
        syncButtons();
        renderFloatingBar();
      }
    });

    const clearBtn = document.getElementById("clearCompareBtn");
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        selected.clear();
        syncButtons();
        renderFloatingBar();
      });
    }

    const openBtn = document.getElementById("openCompareModalBtn");
    const compareModalEl = document.getElementById("compareModal");
    if (openBtn && compareModalEl && typeof global.bootstrap !== "undefined") {
      openBtn.addEventListener("click", () => {
        renderCompareModal();
        global.bootstrap.Modal.getOrCreateInstance(compareModalEl).show();
      });
    }

    syncButtons();
    renderFloatingBar();
  });
})(window);
