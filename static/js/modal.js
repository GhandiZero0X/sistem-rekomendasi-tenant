// static/js/modal.js
document.addEventListener("DOMContentLoaded", function () {
  const modal = document.getElementById("detailModal");
  if (!modal) return;

  const modalTitle = modal.querySelector(".modal-title");
  const modalBody = modal.querySelector(".modal-body");
  let activeAbortController = null;

  function tr(key, fallback) {
    return typeof window.jtrT === "function" ? window.jtrT(key, fallback) : fallback;
  }

  function formatPrice(harga) {
    if (typeof window.formatPriceLabelLocalized === "function") {
      return window.formatPriceLabelLocalized(harga);
    }
    if (typeof window.formatPriceLabel === "function") {
      return window.formatPriceLabel(harga);
    }
    return !harga || String(harga).toLowerCase() === "non_applicable" ? "-" : harga;
  }

  function buildSimilarCard(tenant) {
    const imgSrc =
      typeof window.safeTenantImageSrc === "function"
        ? window.safeTenantImageSrc(tenant.gambar)
        : `/static/images/tenant/${encodeURIComponent(String(tenant.gambar || ""))}`;

    const col = document.createElement("div");
    col.className = "col-sm-6 col-12";

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "jtr-similar-card w-100 text-start";
    btn.dataset.id = String(tenant.id ?? "");
    btn.dataset.nama = tenant.nama_brand ?? "";
    btn.dataset.jenis = tenant.jenis_usaha ?? "";
    btn.dataset.lokasi = tenant.lokasi ?? "";
    btn.dataset.terminal = tenant.terminal ?? "";
    btn.dataset.rating = tenant.rating ?? "";
    btn.dataset.review = tenant.total_review ?? "";
    btn.dataset.harga = tenant.rentang_harga ?? "";
    btn.dataset.match = tenant.match_score ?? "";
    btn.dataset.gambar = imgSrc;

    const thumb = document.createElement("img");
    thumb.src = imgSrc;
    thumb.alt = tenant.nama_brand || "Tenant";
    thumb.width = 64;
    thumb.height = 64;
    thumb.className = "jtr-similar-thumb flex-shrink-0";
    thumb.loading = "lazy";

    const info = document.createElement("div");
    info.className = "flex-grow-1 min-w-0";

    const nameEl = document.createElement("div");
    nameEl.className = "jtr-similar-name text-truncate";
    nameEl.textContent = tenant.nama_brand || "-";

    const locEl = document.createElement("div");
    locEl.className = "jtr-similar-loc text-truncate";
    locEl.textContent = tenant.lokasi || "-";

    const meta = document.createElement("div");
    meta.className = "d-flex flex-wrap align-items-center gap-2 mt-1 tabular-nums";

    if (tenant.terminal) {
      const tBadge = document.createElement("span");
      tBadge.className = "jtr-badge-teal";
      tBadge.textContent = tenant.terminal;
      meta.appendChild(tBadge);
    }

    const rSpan = document.createElement("span");
    rSpan.className = "small fw-semibold text-dark d-inline-flex align-items-center gap-1";
    const star = document.createElement("i");
    star.className = "bi bi-star-fill jtr-stat-star";
    star.setAttribute("aria-hidden", "true");
    rSpan.appendChild(star);
    rSpan.appendChild(document.createTextNode(String(tenant.rating ?? "-")));
    meta.appendChild(rSpan);

    if (tenant.match_score !== undefined && tenant.match_score !== null) {
      const mBadge = document.createElement("span");
      mBadge.className = "jtr-badge-navy ms-auto";
      mBadge.textContent = `${tenant.match_score}%`;
      meta.appendChild(mBadge);
    }

    info.appendChild(nameEl);
    info.appendChild(locEl);
    info.appendChild(meta);

    btn.appendChild(thumb);
    btn.appendChild(info);

    btn.addEventListener("click", () => {
      renderTenantDetail(btn.dataset);
      if (modalBody) modalBody.scrollTop = 0;
    });

    col.appendChild(btn);
    return col;
  }

  async function loadSimilarTenants(tenantId, containerEl) {
    if (!containerEl) return;

    if (activeAbortController) {
      activeAbortController.abort();
    }
    activeAbortController = new AbortController();

    containerEl.textContent = "";
    const loadingP = document.createElement("p");
    loadingP.className = "small text-secondary mb-0";
    loadingP.textContent = tr("modal.similar_loading", "Memuat tenant serupa...");
    containerEl.appendChild(loadingP);

    try {
      const res = await fetch(
        `/api/v1/tenants/${encodeURIComponent(tenantId)}/similar?limit=4`,
        {
          headers: { Accept: "application/json" },
          signal: activeAbortController.signal,
        }
      );
      if (!res.ok) {
        containerEl.textContent = "";
        const errP = document.createElement("p");
        errP.className = "small text-secondary mb-0";
        errP.textContent = tr("modal.similar_empty", "Belum ada tenant serupa lainnya.");
        containerEl.appendChild(errP);
        return;
      }

      const data = await res.json();
      const items = Array.isArray(data.similar) ? data.similar : [];
      containerEl.textContent = "";

      if (items.length === 0) {
        const emptyP = document.createElement("p");
        emptyP.className = "small text-secondary mb-0";
        emptyP.textContent = tr("modal.similar_empty", "Belum ada tenant serupa lainnya.");
        containerEl.appendChild(emptyP);
        return;
      }

      const grid = document.createElement("div");
      grid.className = "row g-2";
      items.forEach((item) => {
        grid.appendChild(buildSimilarCard(item));
      });
      containerEl.appendChild(grid);
    } catch (err) {
      if (err && err.name === "AbortError") return;
      console.error(err);
      containerEl.textContent = "";
      const errP = document.createElement("p");
      errP.className = "small text-danger mb-0";
      errP.textContent = tr("modal.similar_error", "Gagal memuat daftar tenant serupa.");
      containerEl.appendChild(errP);
    }
  }

  function renderTenantDetail(data) {
    if (!data) return;

    const tenantId = data.id ? String(data.id).trim() : "";
    const nama = data.nama || "-";
    const jenis = data.jenis || "-";
    const lokasi = data.lokasi || "-";
    const terminal = data.terminal || "";
    const rating = data.rating ?? "-";
    const review = data.review ?? "-";
    const match = data.match !== undefined && data.match !== "" ? Number(data.match) : null;
    const rank = data.rank !== undefined && data.rank !== "" ? Number(data.rank) : null;
    const hargaText = formatPrice(data.harga);

    if (modalTitle) {
      modalTitle.textContent = nama;
    }

    if (!modalBody) return;
    modalBody.textContent = "";

    const row = document.createElement("div");
    row.className = "row g-4 align-items-start";

    // Kolom gambar dengan rasio tetap
    const imgCol = document.createElement("div");
    imgCol.className = "col-md-5";

    const imgWrap = document.createElement("div");
    imgWrap.className = "rounded overflow-hidden border bg-light";
    imgWrap.style.aspectRatio = "16 / 10";

    const img = document.createElement("img");
    img.src = data.gambar || "/static/images/logo.png";
    img.alt = nama;
    img.className = "w-100 h-100 object-fit-cover";
    imgWrap.appendChild(img);
    imgCol.appendChild(imgWrap);

    // Badge ringkas di bawah foto
    const badgeRow = document.createElement("div");
    badgeRow.className = "d-flex flex-wrap gap-2 mt-3";

    const catBadge = document.createElement("span");
    catBadge.className = "jtr-badge-navy";
    catBadge.textContent = jenis;
    badgeRow.appendChild(catBadge);

    if (terminal) {
      const termBadge = document.createElement("span");
      termBadge.className = "jtr-badge-teal";
      termBadge.textContent = terminal;
      badgeRow.appendChild(termBadge);
    }

    const priceBadge = document.createElement("span");
    priceBadge.className = "jtr-badge-neutral";
    priceBadge.textContent = `${tr("modal.price_prefix", "Harga")}: ${hargaText}`;
    badgeRow.appendChild(priceBadge);

    imgCol.appendChild(badgeRow);

    // Kolom detail informasi
    const infoCol = document.createElement("div");
    infoCol.className = "col-md-7";

    // Blok skor kecocokan jika tersedia
    if (match !== null && !Number.isNaN(match)) {
      const matchBox = document.createElement("div");
      matchBox.className = "p-3 rounded border mb-3";
      matchBox.style.backgroundColor = "var(--jtr-canvas)";

      const matchHead = document.createElement("div");
      matchHead.className = "d-flex justify-content-between align-items-center mb-2";
      const matchLabel = document.createElement("span");
      matchLabel.className = "small fw-bold text-dark";
      matchLabel.textContent =
        rank && rank <= 3
          ? `${tr("modal.top_rank_title", "Rekomendasi Teratas")} #${rank}`
          : tr("modal.match_indicator", "Indikator Kecocokan Filter");
      const matchVal = document.createElement("span");
      matchVal.className = "jtr-badge-teal tabular-nums";
      matchVal.textContent = `${match}${tr("results.match_pct_suffix", "% cocok")}`;
      matchHead.appendChild(matchLabel);
      matchHead.appendChild(matchVal);

      const bar = document.createElement("div");
      bar.className = "jtr-match-bar mb-2";
      const fill = document.createElement("div");
      fill.className = "jtr-match-bar-fill";
      fill.style.width = `${Math.min(100, Math.max(0, match))}%`;
      bar.appendChild(fill);

      const reason = document.createElement("p");
      reason.className = "small text-secondary mb-0";
      reason.textContent = tr(
        "modal.match_reason",
        "Peringkat dihitung berdasarkan kesesuaian lokasi terminal, kategori aktivitas, rentang harga, rating, dan jumlah ulasan penumpang."
      );

      matchBox.appendChild(matchHead);
      matchBox.appendChild(bar);
      matchBox.appendChild(reason);
      infoCol.appendChild(matchBox);
    }

    const table = document.createElement("table");
    table.className = "table table-borderless align-middle mb-0";
    const tbody = document.createElement("tbody");

    const rows = [
      [tr("modal.tenant_name", "Nama Tenant"), nama, false],
      [tr("modal.business_type", "Jenis Usaha"), jenis, false],
      [tr("modal.location", "Lokasi"), lokasi, false],
      [tr("modal.rating", "Rating"), `${rating} ${tr("modal.out_of_5", "/ 5.0")}`, true],
      [tr("modal.total_reviews", "Total Ulasan"), `${review} ${tr("modal.reviews_unit", "ulasan")}`, true],
      [tr("modal.price_range", "Rentang Harga"), hargaText, false],
    ];

    rows.forEach(([label, value, isNumeric], index) => {
      const trEl = document.createElement("tr");
      const th = document.createElement("th");
      th.scope = "row";
      th.className = "text-secondary fw-semibold ps-0";
      if (index === 0) th.style.width = "38%";
      th.textContent = label;

      const td = document.createElement("td");
      td.className = isNumeric ? "fw-semibold tabular-nums" : "fw-medium";
      td.textContent = value;

      trEl.appendChild(th);
      trEl.appendChild(td);
      tbody.appendChild(trEl);
    });

    table.appendChild(tbody);
    infoCol.appendChild(table);
    row.appendChild(imgCol);
    row.appendChild(infoCol);
    modalBody.appendChild(row);

    // Bagian Tenant Serupa (berbasis cosine_sim)
    if (tenantId) {
      const similarSection = document.createElement("div");
      similarSection.className = "mt-4 pt-3 border-top";

      const simHead = document.createElement("div");
      simHead.className = "mb-2";

      const simTitle = document.createElement("h3");
      simTitle.className = "h6 fw-bold mb-1";
      simTitle.textContent = tr("modal.similar_title", "Tenant Serupa");

      const simSub = document.createElement("p");
      simSub.className = "small text-secondary mb-3";
      simSub.textContent = tr(
        "modal.similar_subtitle",
        "Pilihan tenant lain dengan profil kategori, lokasi, dan rating terdekat."
      );

      const simGridWrap = document.createElement("div");
      simGridWrap.id = "similarTenantsGrid";

      simHead.appendChild(simTitle);
      simHead.appendChild(simSub);
      similarSection.appendChild(simHead);
      similarSection.appendChild(simGridWrap);
      modalBody.appendChild(similarSection);

      loadSimilarTenants(tenantId, simGridWrap);
    }
  }

  modal.addEventListener("show.bs.modal", function (event) {
    const trigger = event.relatedTarget;
    if (!trigger) return;
    const source = trigger.closest("[data-nama]") || trigger;
    renderTenantDetail(source.dataset);
  });

  modal.addEventListener("hidden.bs.modal", function () {
    if (activeAbortController) {
      activeAbortController.abort();
      activeAbortController = null;
    }
  });
});
