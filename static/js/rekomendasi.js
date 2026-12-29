// static/js/rekomendasi.js
document.addEventListener("DOMContentLoaded", function () {
  const submitBtn = document.getElementById("lihatRekomendasiBtn");
  const resetTopBtn = document.getElementById("resetFilterTopBtn");
  const resetBtn = document.getElementById("resetFilterBtn");
  const searchInput = document.getElementById("tenantSearchInput");
  const clearSearchBtn = document.getElementById("clearSearchBtn");
  const selectLokasi = document.getElementById("kategoriSelect1");
  const selectAktivitas = document.getElementById("kategoriSelect2");
  const selectHarga = document.getElementById("kategoriSelect3");
  const inlineAlert = document.getElementById("filterInlineAlert");

  const hasilSection = document.getElementById("hasilRekomendasi");
  const hasilCountBadge = document.getElementById("hasilCountBadge");
  const activeFilterChips = document.getElementById("activeFilterChips");
  const container = document.getElementById("rekomendasiContainer");
  const tenantDefault = document.getElementById("tenantDefault");
  const loadMoreRecWrapper = document.getElementById("loadMoreRekomendasi");

  if (!submitBtn || !hasilSection || !container || !tenantDefault) return;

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
    return !harga || String(harga).toLowerCase() === "non_applicable" ? "-" : String(harga);
  }

  const LOKASI_LABELS = {
    T1: tr("filter.terminal_1", "Terminal 1"),
    T2: tr("filter.terminal_2", "Terminal 2"),
    "Non-T1": tr("filter.non_terminal_1", "Non Terminal 1"),
    "Non-T2": tr("filter.non_terminal_2", "Non Terminal 2"),
  };
  const AKTIVITAS_LABELS = {
    Makanan: tr("filter.act_food", "Makanan & Minuman"),
    Belanja: tr("filter.act_shopping", "Belanja & Ritel"),
    Service: tr("filter.act_service", "Layanan & Perbankan"),
  };
  const HARGA_LABELS = {
    murah: tr("filter.price_cheap", "Murah"),
    sedang: tr("filter.price_medium", "Sedang"),
    mahal: tr("filter.price_expensive", "Mahal"),
  };

  let activeRecAbort = null;
  let searchDebounceTimer = null;

  // === Helper kartu tenant (DOM API aman XSS, bebas nested interactive) ===
  function createTenantCardElement(tenant, options = {}) {
    const { hidden = false, rank = null } = options;

    const col = document.createElement("div");
    col.className = "tenant-card col-xl-3 col-lg-4 col-md-6 col-12";
    if (hidden) col.style.display = "none";

    const imgSrc =
      typeof window.safeTenantImageSrc === "function"
        ? window.safeTenantImageSrc(tenant.gambar)
        : `/static/images/tenant/${encodeURIComponent(String(tenant.gambar || ""))}`;

    const priceLabel = formatPrice(tenant.rentang_harga);

    const card = document.createElement("article");
    card.className = "jtr-tenant-card position-relative";
    if (rank !== null && rank <= 3) {
      card.classList.add("is-top-rank");
    }

    // Media
    const media = document.createElement("div");
    media.className = "jtr-tenant-media";

    if (rank !== null && rank <= 3) {
      const rankBadge = document.createElement("span");
      rankBadge.className = "jtr-rank-badge tabular-nums";
      rankBadge.textContent = `${tr("results.top_rank_prefix", "#")}${rank} ${tr("results.top_rank_suffix", "Teratas")}`;
      media.appendChild(rankBadge);
    }

    // Tombol "+ Bandingkan" (sibling di atas stretched-link dengan z-index: 3)
    const compareBtn = document.createElement("button");
    compareBtn.type = "button";
    compareBtn.className = "jtr-compare-btn";
    compareBtn.setAttribute("aria-pressed", "false");
    compareBtn.dataset.id = String(tenant.id ?? "");
    compareBtn.dataset.nama = tenant.nama_brand ?? "";
    compareBtn.dataset.jenis = tenant.jenis_usaha ?? "";
    compareBtn.dataset.lokasi = tenant.lokasi ?? "";
    compareBtn.dataset.terminal = tenant.terminal ?? "";
    compareBtn.dataset.rating = tenant.rating ?? "";
    compareBtn.dataset.review = tenant.total_review ?? "";
    compareBtn.dataset.harga = tenant.rentang_harga ?? "";
    compareBtn.dataset.gambar = imgSrc;
    const plusIcon = document.createElement("i");
    plusIcon.className = "bi bi-plus-lg";
    plusIcon.setAttribute("aria-hidden", "true");
    compareBtn.appendChild(plusIcon);
    compareBtn.appendChild(
      document.createTextNode(" " + tr("compare.add_btn", "+ Bandingkan").replace(/^\+\s*/, ""))
    );
    media.appendChild(compareBtn);

    const img = document.createElement("img");
    img.src = imgSrc;
    img.className = "jtr-tenant-image";
    img.alt = tenant.nama_brand ?? "Tenant";
    img.width = 480;
    img.height = 300;
    img.loading = "lazy";
    img.decoding = "async";
    media.appendChild(img);

    // Body
    const body = document.createElement("div");
    body.className = "jtr-tenant-body";

    const badges = document.createElement("div");
    badges.className = "d-flex flex-wrap align-items-center gap-2 mb-2";

    const catBadge = document.createElement("span");
    catBadge.className = "jtr-badge-navy";
    catBadge.textContent = tenant.jenis_usaha ?? "-";
    badges.appendChild(catBadge);

    if (tenant.terminal) {
      const termBadge = document.createElement("span");
      termBadge.className = "jtr-badge-teal";
      termBadge.textContent = tenant.terminal;
      badges.appendChild(termBadge);
    }

    const title = document.createElement("h3");
    title.className = "jtr-tenant-title";
    title.textContent = tenant.nama_brand ?? "-";

    const loc = document.createElement("p");
    loc.className = "jtr-tenant-location";
    const locIcon = document.createElement("i");
    locIcon.className = "bi bi-geo-alt flex-shrink-0 mt-1";
    locIcon.setAttribute("aria-hidden", "true");
    const locSpan = document.createElement("span");
    locSpan.textContent = tenant.lokasi ?? "-";
    loc.appendChild(locIcon);
    loc.appendChild(locSpan);

    body.appendChild(badges);
    body.appendChild(title);
    body.appendChild(loc);

    // Match score bar (jika tersedia dari /api/v1/recommendations)
    if (tenant.match_score !== undefined && tenant.match_score !== null) {
      const scoreNum = Math.min(100, Math.max(0, Number(tenant.match_score)));
      const matchBlock = document.createElement("div");
      matchBlock.className = "jtr-match-block";

      const matchLabelRow = document.createElement("div");
      matchLabelRow.className = "jtr-match-label";
      const mText = document.createElement("span");
      mText.textContent = tr("results.match_label", "Kecocokan");
      const mPct = document.createElement("span");
      mPct.className = "jtr-match-pct tabular-nums";
      mPct.textContent = `${scoreNum}%`;
      matchLabelRow.appendChild(mText);
      matchLabelRow.appendChild(mPct);

      const bar = document.createElement("div");
      bar.className = "jtr-match-bar";
      const fill = document.createElement("div");
      fill.className = "jtr-match-bar-fill";
      fill.style.width = `${scoreNum}%`;
      bar.appendChild(fill);

      matchBlock.appendChild(matchLabelRow);
      matchBlock.appendChild(bar);
      body.appendChild(matchBlock);
    }

    // Single interactive button trigger (stretched-link)
    const triggerBtn = document.createElement("button");
    triggerBtn.type = "button";
    triggerBtn.className = "jtr-card-trigger stretched-link";
    triggerBtn.setAttribute("data-bs-toggle", "modal");
    triggerBtn.setAttribute("data-bs-target", "#detailModal");
    triggerBtn.dataset.id = String(tenant.id ?? "");
    triggerBtn.dataset.nama = tenant.nama_brand ?? "";
    triggerBtn.dataset.jenis = tenant.jenis_usaha ?? "";
    triggerBtn.dataset.lokasi = tenant.lokasi ?? "";
    triggerBtn.dataset.terminal = tenant.terminal ?? "";
    triggerBtn.dataset.rating = tenant.rating ?? "";
    triggerBtn.dataset.review = tenant.total_review ?? "";
    triggerBtn.dataset.harga = tenant.rentang_harga ?? "";
    triggerBtn.dataset.match = tenant.match_score ?? "";
    triggerBtn.dataset.rank = rank !== null ? String(rank) : "";
    triggerBtn.dataset.gambar = imgSrc;
    triggerBtn.textContent = `${tr("directory.detail_btn", "Lihat Detail")} `;
    const arrowIcon = document.createElement("i");
    arrowIcon.className = "bi bi-arrow-right";
    arrowIcon.setAttribute("aria-hidden", "true");
    triggerBtn.appendChild(arrowIcon);

    // Stats footer
    const stats = document.createElement("div");
    stats.className = "jtr-tenant-stats tabular-nums";

    const ratingSpan = document.createElement("span");
    ratingSpan.className = "jtr-stat-item";
    const starIcon = document.createElement("i");
    starIcon.className = "bi bi-star-fill jtr-stat-star";
    starIcon.setAttribute("aria-hidden", "true");
    ratingSpan.appendChild(starIcon);
    ratingSpan.appendChild(document.createTextNode(` ${tenant.rating ?? "-"}`));

    const reviewSpan = document.createElement("span");
    reviewSpan.className = "jtr-stat-item";
    const chatIcon = document.createElement("i");
    chatIcon.className = "bi bi-chat-left-text";
    chatIcon.setAttribute("aria-hidden", "true");
    reviewSpan.appendChild(chatIcon);
    reviewSpan.appendChild(document.createTextNode(` ${tenant.total_review ?? 0}`));

    const priceSpan = document.createElement("span");
    priceSpan.className = "jtr-stat-item";
    const tagIcon = document.createElement("i");
    tagIcon.className = "bi bi-tag";
    tagIcon.setAttribute("aria-hidden", "true");
    priceSpan.appendChild(tagIcon);
    priceSpan.appendChild(document.createTextNode(` ${priceLabel}`));

    stats.appendChild(ratingSpan);
    stats.appendChild(reviewSpan);
    stats.appendChild(priceSpan);

    body.appendChild(triggerBtn);
    body.appendChild(stats);

    card.appendChild(media);
    card.appendChild(body);
    col.appendChild(card);
    return col;
  }

  // === On-Demand Pagination untuk Tenant Populer & Tenant Baru (AUD-24) ===
  function setupOnDemandLoader(wrapperId, containerId) {
    const wrapper = document.getElementById(wrapperId);
    const targetContainer = document.getElementById(containerId);
    if (!wrapper || !targetContainer) return;

    const loadBtn = wrapper.querySelector("button[data-section]");
    if (!loadBtn) return;

    loadBtn.addEventListener("click", async () => {
      const section = loadBtn.dataset.section;
      const nextPage = parseInt(loadBtn.dataset.nextPage || "2", 10);
      const perPage = parseInt(loadBtn.dataset.perPage || "8", 10);

      loadBtn.disabled = true;
      const originalText = loadBtn.textContent;
      loadBtn.textContent = "";
      const spinner = document.createElement("span");
      spinner.className = "spinner-border spinner-border-sm me-2";
      spinner.setAttribute("aria-hidden", "true");
      loadBtn.appendChild(spinner);
      loadBtn.appendChild(document.createTextNode(tr("results.loading_more", "Memuat...")));

      try {
        const res = await fetch(
          `/api/v1/tenants/public?section=${encodeURIComponent(section)}&page=${nextPage}&per_page=${perPage}`,
          { headers: { Accept: "application/json" } }
        );
        const data = await res.json();
        if (res.ok && Array.isArray(data.items)) {
          const frag = document.createDocumentFragment();
          data.items.forEach((item) => {
            frag.appendChild(createTenantCardElement(item, { hidden: false }));
          });
          targetContainer.appendChild(frag);
          if (window.jtrCompare) window.jtrCompare.syncButtons();

          if (data.has_more) {
            loadBtn.dataset.nextPage = String(nextPage + 1);
            loadBtn.textContent = originalText;
            loadBtn.disabled = false;
          } else {
            wrapper.classList.add("d-none");
          }
        } else {
          loadBtn.textContent = originalText;
          loadBtn.disabled = false;
        }
      } catch (err) {
        console.error(err);
        loadBtn.textContent = originalText;
        loadBtn.disabled = false;
      }
    });
  }

  setupOnDemandLoader("loadMorePopular", "tenantPopularContainer");
  setupOnDemandLoader("loadMoreNew", "tenantNewContainer");

  // === Skeleton Loading Cards ===
  function renderSkeletonCards(count = 4) {
    container.textContent = "";
    const frag = document.createDocumentFragment();
    for (let i = 0; i < count; i++) {
      const col = document.createElement("div");
      col.className = "col-xl-3 col-lg-4 col-md-6 col-12";
      const skCard = document.createElement("div");
      skCard.className = "jtr-skeleton-card";
      skCard.setAttribute("aria-hidden", "true");

      const mediaSk = document.createElement("div");
      mediaSk.className = "jtr-skeleton-box";
      mediaSk.style.height = "165px";
      mediaSk.style.borderRadius = "0";

      const bodySk = document.createElement("div");
      bodySk.className = "p-3 d-flex flex-column gap-2";

      const line1 = document.createElement("div");
      line1.className = "jtr-skeleton-box";
      line1.style.height = "14px";
      line1.style.width = "55%";

      const line2 = document.createElement("div");
      line2.className = "jtr-skeleton-box";
      line2.style.height = "18px";
      line2.style.width = "80%";

      const line3 = document.createElement("div");
      line3.className = "jtr-skeleton-box";
      line3.style.height = "12px";
      line3.style.width = "95%";

      const line4 = document.createElement("div");
      line4.className = "jtr-skeleton-box mt-2";
      line4.style.height = "12px";
      line4.style.width = "65%";

      bodySk.appendChild(line1);
      bodySk.appendChild(line2);
      bodySk.appendChild(line3);
      bodySk.appendChild(line4);
      skCard.appendChild(mediaSk);
      skCard.appendChild(bodySk);
      col.appendChild(skCard);
      frag.appendChild(col);
    }
    container.appendChild(frag);
  }

  // === Active Filter Chips ===
  function renderFilterChips(q, lokasi, aktivitas, harga) {
    if (!activeFilterChips) return;
    activeFilterChips.textContent = "";

    const chips = [];
    if (q) chips.push([tr("results.chip_query", "Kata kunci"), q]);
    if (lokasi) chips.push([tr("results.chip_location", "Lokasi"), LOKASI_LABELS[lokasi] || lokasi]);
    if (aktivitas) chips.push([tr("results.chip_activity", "Aktivitas"), AKTIVITAS_LABELS[aktivitas] || aktivitas]);
    if (harga) chips.push([tr("results.chip_price", "Harga"), HARGA_LABELS[harga] || harga]);

    chips.forEach(([key, val]) => {
      const span = document.createElement("span");
      span.className = "jtr-filter-chip";
      span.textContent = `${key}: ${val}`;
      activeFilterChips.appendChild(span);
    });
  }

  // === Reset Filter ke Direktori Default ===
  function resetFilters() {
    if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
    if (activeAbort()) {
      // aborted cleanly
    }
    if (searchInput) searchInput.value = "";
    if (clearSearchBtn) clearSearchBtn.classList.add("d-none");
    if (selectLokasi) selectLokasi.value = "";
    if (selectAktivitas) selectAktivitas.value = "";
    if (selectHarga) selectHarga.value = "";
    if (inlineAlert) inlineAlert.classList.add("d-none");

    hasilSection.classList.add("d-none");
    if (resetTopBtn) resetTopBtn.classList.add("d-none");
    if (loadMoreRecWrapper) loadMoreRecWrapper.classList.add("d-none");
    container.textContent = "";
    tenantDefault.classList.remove("d-none");
  }

  function activeAbort() {
    if (activeRecAbort) {
      activeRecAbort.abort();
      activeRecAbort = null;
      return true;
    }
    return false;
  }

  if (resetBtn) resetBtn.addEventListener("click", resetFilters);
  if (resetTopBtn) resetTopBtn.addEventListener("click", resetFilters);

  // === Batch reveal hasil rekomendasi ===
  const recBatchSize = 10;
  let recVisibleCount = 0;

  function revealNextRecBatch() {
    const items = container.querySelectorAll(".tenant-card");
    for (
      let i = recVisibleCount;
      i < recVisibleCount + recBatchSize && i < items.length;
      i++
    ) {
      items[i].style.display = "block";
    }
    recVisibleCount += recBatchSize;
    if (loadMoreRecWrapper) {
      loadMoreRecWrapper.classList.toggle("d-none", recVisibleCount >= items.length);
    }
  }

  const loadMoreRecBtn = loadMoreRecWrapper
    ? loadMoreRecWrapper.querySelector("button")
    : null;
  if (loadMoreRecBtn) {
    loadMoreRecBtn.addEventListener("click", revealNextRecBatch);
  }

  function renderEmptyState(message) {
    container.textContent = "";
    const col = document.createElement("div");
    col.className = "col-12";

    const box = document.createElement("div");
    box.className = "jtr-empty-state";

    const iconWrap = document.createElement("div");
    iconWrap.className = "jtr-empty-icon";
    const icon = document.createElement("i");
    icon.className = "bi bi-search";
    icon.setAttribute("aria-hidden", "true");
    iconWrap.appendChild(icon);

    const h3 = document.createElement("h3");
    h3.className = "h5 mb-2";
    h3.textContent = tr("results.empty_title", "Tenant Tidak Ditemukan");

    const p = document.createElement("p");
    p.className = "text-secondary mb-3 mx-auto";
    p.style.maxWidth = "460px";
    p.textContent =
      message ||
      tr(
        "results.empty_desc",
        "Coba ubah kata kunci pencarian, kombinasi terminal, aktivitas, atau reset filter untuk melihat seluruh direktori tenant."
      );

    const cta = document.createElement("button");
    cta.type = "button";
    cta.className = "btn btn-primary btn-sm px-4 py-2";
    cta.textContent = tr("results.show_all_btn", "Tampilkan Semua Tenant");
    cta.addEventListener("click", resetFilters);

    box.appendChild(iconWrap);
    box.appendChild(h3);
    box.appendChild(p);
    box.appendChild(cta);
    col.appendChild(box);
    container.appendChild(col);
  }

  function setSubmitLoading(isLoading) {
    submitBtn.disabled = isLoading;
    submitBtn.textContent = "";
    if (isLoading) {
      const sp = document.createElement("span");
      sp.className = "spinner-border spinner-border-sm me-2";
      sp.setAttribute("aria-hidden", "true");
      submitBtn.appendChild(sp);
      submitBtn.appendChild(document.createTextNode(tr("filter.searching_btn", "Mencari...")));
    } else {
      const icon = document.createElement("i");
      icon.className = "bi bi-search me-2";
      icon.setAttribute("aria-hidden", "true");
      submitBtn.appendChild(icon);
      submitBtn.appendChild(document.createTextNode(tr("filter.submit_btn", "Lihat Rekomendasi")));
    }
  }

  async function executeSearchAndRecommend({ silentEmptyAlert = false } = {}) {
    const q = (searchInput?.value || "").trim();
    const lokasi = selectLokasi?.value || "";
    const aktivitas = selectAktivitas?.value || "";
    const harga = selectHarga?.value || "";

    if (!q && !lokasi && !aktivitas && !harga) {
      if (silentEmptyAlert) {
        resetFilters();
      } else if (inlineAlert) {
        inlineAlert.textContent = tr(
          "filter.empty_filter_alert",
          "Masukkan kata kunci atau pilih minimal satu filter terlebih dahulu."
        );
        inlineAlert.classList.remove("d-none");
      }
      return;
    }

    if (inlineAlert) inlineAlert.classList.add("d-none");

    tenantDefault.classList.add("d-none");
    hasilSection.classList.remove("d-none");
    if (resetTopBtn) resetTopBtn.classList.remove("d-none");
    if (loadMoreRecWrapper) loadMoreRecWrapper.classList.add("d-none");

    renderFilterChips(q, lokasi, aktivitas, harga);
    if (hasilCountBadge) hasilCountBadge.textContent = tr("results.searching_badge", "Mencari...");

    activeAbort();
    activeRecAbort = new AbortController();

    setSubmitLoading(true);
    renderSkeletonCards(4);

    try {
      const params = new URLSearchParams({
        ...(q && { q }),
        ...(lokasi && { lokasi }),
        ...(aktivitas && { aktivitas }),
        ...(harga && { harga }),
      });

      const response = await fetch(`/api/v1/recommendations?${params.toString()}`, {
        headers: { Accept: "application/json" },
        signal: activeRecAbort.signal,
      });
      const data = await response.json();

      if (!response.ok) {
        if (hasilCountBadge) hasilCountBadge.textContent = tr("results.count_zero", "0 tenant");
        renderEmptyState(data.error || tr("results.generic_error", "Terjadi kesalahan saat memproses filter."));
        return;
      }

      const items = Array.isArray(data) ? data : data.recommendations || [];
      if (hasilCountBadge) {
        hasilCountBadge.textContent = `${items.length} ${tr("results.count_suffix", "tenant ditemukan")}`;
      }

      container.textContent = "";

      if (data.relaxed_filter && data.filter_note) {
        const noteCol = document.createElement("div");
        noteCol.className = "col-12";
        const alertDiv = document.createElement("div");
        alertDiv.className = "alert alert-info d-flex align-items-center gap-2 mb-0";
        alertDiv.setAttribute("role", "status");
        const infoIcon = document.createElement("i");
        infoIcon.className = "bi bi-info-circle-fill flex-shrink-0";
        infoIcon.setAttribute("aria-hidden", "true");
        const noteText = document.createElement("span");
        noteText.textContent = data.filter_note;
        alertDiv.appendChild(infoIcon);
        alertDiv.appendChild(noteText);
        noteCol.appendChild(alertDiv);
        container.appendChild(noteCol);
      }

      if (items.length === 0) {
        renderEmptyState(null);
        return;
      }

      const fragment = document.createDocumentFragment();
      items.forEach((tenant, idx) => {
        fragment.appendChild(
          createTenantCardElement(tenant, { hidden: true, rank: idx + 1 })
        );
      });
      container.appendChild(fragment);
      if (window.jtrCompare) window.jtrCompare.syncButtons();

      recVisibleCount = 0;
      revealNextRecBatch();
    } catch (err) {
      if (err && err.name === "AbortError") return;
      console.error(err);
      if (hasilCountBadge) hasilCountBadge.textContent = tr("results.load_error", "Gagal memuat");
      renderEmptyState(
        tr("results.network_error", "Gagal mengambil data rekomendasi dari server. Silakan coba lagi.")
      );
    } finally {
      setSubmitLoading(false);
    }
  }

  submitBtn.addEventListener("click", () => executeSearchAndRecommend({ silentEmptyAlert: false }));

  // Real-time search input (250ms debounce) kompatibel dengan filter dropdown maupun direktori default
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      const hasVal = searchInput.value.trim().length > 0;
      if (clearSearchBtn) clearSearchBtn.classList.toggle("d-none", !hasVal);

      if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
      searchDebounceTimer = setTimeout(() => {
        executeSearchAndRecommend({ silentEmptyAlert: true });
      }, 250);
    });

    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
        executeSearchAndRecommend({ silentEmptyAlert: false });
      }
    });
  }

  if (clearSearchBtn && searchInput) {
    clearSearchBtn.addEventListener("click", () => {
      searchInput.value = "";
      clearSearchBtn.classList.add("d-none");
      executeSearchAndRecommend({ silentEmptyAlert: true });
      searchInput.focus();
    });
  }
});
