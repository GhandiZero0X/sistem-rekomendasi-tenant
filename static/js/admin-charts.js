// static/js/admin-charts.js
// Visualisasi analitik komersial & demand penumpang lokal (CSP-compliant, nol CDN, nol innerHTML).
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function readAnalyticsPayload() {
    const el = document.getElementById("jtr-dashboard-analytics");
    if (!el) return null;
    try {
      return JSON.parse(el.textContent || "{}");
    } catch (e) {
      return null;
    }
  }

  function createEmptyNotice(text) {
    const p = document.createElement("p");
    p.className = "text-secondary small mb-0 py-3 text-center";
    p.textContent = text;
    return p;
  }

  function renderBarList(container, items, totalCount, unitLabel) {
    if (!container) return;
    container.textContent = "";

    const validTotal = Math.max(0, Number(totalCount) || 0);
    if (!items.length || validTotal === 0) {
      container.appendChild(
        createEmptyNotice("Belum ada data untuk ditampilkan.")
      );
      return;
    }

    const maxVal = Math.max(1, ...items.map((it) => Number(it.count) || 0));
    const list = document.createElement("div");
    list.className = "jtr-bar-list";

    items.forEach((item) => {
      const count = Math.max(0, Number(item.count) || 0);
      const sharePct = validTotal > 0 ? ((count / validTotal) * 100).toFixed(1) : "0.0";
      const widthPct = count > 0 ? Math.max(4, Math.round((count / maxVal) * 100)) : 0;

      const row = document.createElement("div");
      row.className = "jtr-bar-item";

      const meta = document.createElement("div");
      meta.className = "jtr-bar-meta";

      const lbl = document.createElement("span");
      lbl.className = "jtr-bar-label";
      lbl.textContent = item.label;

      const val = document.createElement("span");
      val.className = "jtr-bar-value";
      val.textContent = `${count} ${unitLabel} (${sharePct}%)`;

      meta.appendChild(lbl);
      meta.appendChild(val);

      const track = document.createElement("div");
      track.className = "jtr-bar-track";
      track.setAttribute("role", "progressbar");
      track.setAttribute("aria-label", item.label);
      track.setAttribute("aria-valuenow", String(count));
      track.setAttribute("aria-valuemin", "0");
      track.setAttribute("aria-valuemax", String(validTotal));

      const fill = document.createElement("div");
      fill.className = "jtr-bar-fill";
      fill.style.width = `${widthPct}%`;
      fill.style.backgroundColor = item.color;

      track.appendChild(fill);
      row.appendChild(meta);
      row.appendChild(track);
      list.appendChild(row);
    });

    container.appendChild(list);
  }

  function renderTerminalChart(tenantStats) {
    const container = document.getElementById("chartTerminalDist");
    if (!container) return;

    const counts = (tenantStats && tenantStats.by_terminal_code) || {};
    const ordered = [
      { key: "T1", label: "Terminal 1 (T1)", color: "#0B3C74" },
      { key: "T2", label: "Terminal 2 (T2)", color: "#0369A1" },
      { key: "Non-T1", label: "Non Terminal 1", color: "#0F766E" },
      { key: "Non-T2", label: "Non Terminal 2", color: "#D97706" },
    ];
    if (Number(counts.Lainnya || 0) > 0) {
      ordered.push({ key: "Lainnya", label: "Area Lainnya", color: "#64748B" });
    }

    const items = ordered.map((cfg) => ({
      label: cfg.label,
      count: Number(counts[cfg.key] || 0),
      color: cfg.color,
    }));
    const total = items.reduce((acc, it) => acc + it.count, 0);

    renderBarList(container, items, total, "tenant");
  }

  function renderCategoryDonut(tenantStats) {
    const container = document.getElementById("chartCategoryDonut");
    if (!container) return;
    container.textContent = "";

    const counts = (tenantStats && tenantStats.by_aktivitas_group) || {};
    const slices = [
      { key: "Makanan", label: "Makanan & Lounge", color: "#0B3C74" },
      { key: "Belanja", label: "Belanja & Event", color: "#0EA5A4" },
      { key: "Service", label: "Layanan (Service)", color: "#D97706" },
    ].map((s) => ({
      label: s.label,
      color: s.color,
      count: Math.max(0, Number(counts[s.key] || 0)),
    }));

    const total = slices.reduce((acc, s) => acc + s.count, 0);
    if (total === 0) {
      container.appendChild(createEmptyNotice("Belum ada data jenis usaha tenant."));
      return;
    }

    const wrap = document.createElement("div");
    wrap.className = "jtr-donut-wrap";

    const svgBox = document.createElement("div");
    svgBox.className = "jtr-donut-svg-box";

    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 120 120");
    svg.setAttribute("class", "jtr-donut-svg");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `Komposisi jenis usaha dari ${total} tenant`);

    const radius = 44;
    const circumference = 2 * Math.PI * radius;

    const bgCircle = document.createElementNS(SVG_NS, "circle");
    bgCircle.setAttribute("cx", "60");
    bgCircle.setAttribute("cy", "60");
    bgCircle.setAttribute("r", String(radius));
    bgCircle.setAttribute("fill", "none");
    bgCircle.setAttribute("stroke", "#E2E8F0");
    bgCircle.setAttribute("stroke-width", "16");
    svg.appendChild(bgCircle);

    let offset = 0;
    slices.forEach((slice) => {
      if (slice.count <= 0) return;
      const segLen = (slice.count / total) * circumference;
      const circle = document.createElementNS(SVG_NS, "circle");
      circle.setAttribute("cx", "60");
      circle.setAttribute("cy", "60");
      circle.setAttribute("r", String(radius));
      circle.setAttribute("fill", "none");
      circle.setAttribute("stroke", slice.color);
      circle.setAttribute("stroke-width", "16");
      circle.setAttribute("stroke-dasharray", `${segLen.toFixed(2)} ${circumference.toFixed(2)}`);
      circle.setAttribute("stroke-dashoffset", `${(-offset).toFixed(2)}`);
      svg.appendChild(circle);
      offset += segLen;
    });

    const center = document.createElement("div");
    center.className = "jtr-donut-center";
    const totalEl = document.createElement("span");
    totalEl.className = "jtr-donut-total";
    totalEl.textContent = String(total);
    const subEl = document.createElement("span");
    subEl.className = "jtr-donut-sub";
    subEl.textContent = "Tenant";
    center.appendChild(totalEl);
    center.appendChild(subEl);

    svgBox.appendChild(svg);
    svgBox.appendChild(center);

    const legend = document.createElement("ul");
    legend.className = "jtr-legend-list";
    slices.forEach((slice) => {
      const pct = ((slice.count / total) * 100).toFixed(1);
      const li = document.createElement("li");
      li.className = "jtr-legend-item";

      const left = document.createElement("span");
      left.className = "jtr-legend-label-wrap";
      const dot = document.createElement("span");
      dot.className = "jtr-legend-dot";
      dot.style.backgroundColor = slice.color;
      const name = document.createElement("span");
      name.textContent = slice.label;
      left.appendChild(dot);
      left.appendChild(name);

      const right = document.createElement("span");
      right.className = "fw-bold text-secondary tabular-nums";
      right.textContent = `${slice.count} (${pct}%)`;

      li.appendChild(left);
      li.appendChild(right);
      legend.appendChild(li);
    });

    wrap.appendChild(svgBox);
    wrap.appendChild(legend);
    container.appendChild(wrap);
  }

  function renderSearchTrendsChart(searchDemand) {
    const container = document.getElementById("chartSearchTrends");
    if (!container) return;

    const totalSearches = Number((searchDemand && searchDemand.total_searches) || 0);
    if (totalSearches === 0) {
      container.textContent = "";
      container.appendChild(
        createEmptyNotice(
          "Belum ada aktivitas pencarian filter penumpang. Lakukan pencarian di halaman publik untuk melihat tren."
        )
      );
      return;
    }

    const byAktivitas = (searchDemand && searchDemand.by_aktivitas) || {};
    const items = [
      { label: "Makanan", count: Number(byAktivitas.Makanan || 0), color: "#0B3C74" },
      { label: "Belanja", count: Number(byAktivitas.Belanja || 0), color: "#0EA5A4" },
      { label: "Service", count: Number(byAktivitas.Service || 0), color: "#D97706" },
    ];
    if (Number(byAktivitas["Semua / Lainnya"] || 0) > 0) {
      items.push({
        label: "Semua / Tanpa Kategori",
        count: Number(byAktivitas["Semua / Lainnya"] || 0),
        color: "#64748B",
      });
    }

    renderBarList(container, items, totalSearches, "cari");
  }

  function formatFilterPrice(val) {
    if (!val || val === "-") return "Semua Harga";
    if (typeof window.formatPriceLabel === "function") {
      return window.formatPriceLabel(val);
    }
    return String(val);
  }

  function renderSearchDemandTable(searchDemand) {
    const tbody = document.getElementById("searchDemandTableBody");
    const summaryBadge = document.getElementById("searchDemandSummaryBadge");
    if (!tbody) return;

    const totalSearches = Number((searchDemand && searchDemand.total_searches) || 0);
    const overallRelaxed = Number((searchDemand && searchDemand.overall_relaxed_rate) || 0);

    if (summaryBadge) {
      summaryBadge.textContent = `Total ${totalSearches} pencarian · Relaxed ${overallRelaxed.toFixed(1)}%`;
    }

    tbody.textContent = "";
    const combos = (searchDemand && searchDemand.top_combinations) || [];
    if (!combos.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.className = "text-center text-secondary py-4";
      td.textContent =
        "Belum ada kombinasi filter yang tercatat. Gunakan filter rekomendasi di halaman publik untuk mulai merekam permintaan.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    const fragment = document.createDocumentFragment();
    combos.forEach((item, idx) => {
      const tr = document.createElement("tr");

      const rankTd = document.createElement("td");
      rankTd.className = "text-center tabular-nums fw-bold text-secondary";
      rankTd.textContent = String(idx + 1);
      tr.appendChild(rankTd);

      const locTd = document.createElement("td");
      locTd.className = "fw-semibold";
      locTd.textContent = !item.lokasi || item.lokasi === "-" ? "Semua Terminal" : item.lokasi;
      tr.appendChild(locTd);

      const actTd = document.createElement("td");
      actTd.textContent = !item.aktivitas || item.aktivitas === "-" ? "Semua Aktivitas" : item.aktivitas;
      tr.appendChild(actTd);

      const priceTd = document.createElement("td");
      priceTd.textContent = formatFilterPrice(item.rentang_harga);
      tr.appendChild(priceTd);

      const countTd = document.createElement("td");
      countTd.className = "text-end tabular-nums fw-bold";
      countTd.textContent = `${item.search_count}x`;
      tr.appendChild(countTd);

      const relaxedTd = document.createElement("td");
      relaxedTd.className = "text-end";
      const rate = Number(item.relaxed_rate || 0);
      const pill = document.createElement("span");
      if (rate >= 30) {
        pill.className = "jtr-pill-warn";
      } else if (rate === 0) {
        pill.className = "jtr-pill-ok";
      } else {
        pill.className = "jtr-pill-muted";
      }
      pill.textContent = `${rate.toFixed(1)}% (${item.relaxed_count}x)`;
      relaxedTd.appendChild(pill);
      tr.appendChild(relaxedTd);

      fragment.appendChild(tr);
    });

    tbody.appendChild(fragment);
  }

  function updateKmeansPanel(metrics) {
    if (!metrics) return;
    const silEl = document.getElementById("kmeansSilhouette");
    const chEl = document.getElementById("kmeansCH");
    const dbEl = document.getElementById("kmeansDB");
    const distEl = document.getElementById("kmeansClusterDist");
    const reloadEl = document.getElementById("kmeansLastReload");
    const badgeEl = document.getElementById("kmeansQualityBadge");

    const sil = metrics.silhouette_score;
    if (silEl) silEl.textContent = sil !== null && sil !== undefined ? String(sil) : "-";
    if (chEl) {
      chEl.textContent =
        metrics.calinski_harabasz_score !== null &&
        metrics.calinski_harabasz_score !== undefined
          ? String(metrics.calinski_harabasz_score)
          : "-";
    }
    if (dbEl) {
      dbEl.textContent =
        metrics.davies_bouldin_score !== null &&
        metrics.davies_bouldin_score !== undefined
          ? String(metrics.davies_bouldin_score)
          : "-";
    }
    if (distEl) {
      distEl.textContent = `${Number(metrics.popular_count || 0)} / ${Number(metrics.new_count || 0)}`;
    }
    if (reloadEl) {
      reloadEl.textContent = metrics.last_reloaded_at || "-";
    }
    if (badgeEl) {
      if (sil === null || sil === undefined) {
        badgeEl.className = "jtr-pill-muted";
        badgeEl.textContent = "Data Terbatas";
      } else if (Number(sil) >= 0.5) {
        badgeEl.className = "jtr-pill-ok";
        badgeEl.textContent = "Segmentasi Sangat Baik";
      } else if (Number(sil) >= 0.25) {
        badgeEl.className = "jtr-pill-muted";
        badgeEl.textContent = "Segmentasi Cukup Baik";
      } else {
        badgeEl.className = "jtr-pill-warn";
        badgeEl.textContent = "Perlu Evaluasi";
      }
    }
  }

  function renderAllAnalytics(analytics) {
    if (!analytics) return;
    renderTerminalChart(analytics.tenant || {});
    renderCategoryDonut(analytics.tenant || {});
    renderSearchTrendsChart(analytics.search_demand || {});
    renderSearchDemandTable(analytics.search_demand || {});
    updateKmeansPanel(analytics.model_metrics || {});
  }

  document.addEventListener("DOMContentLoaded", function () {
    const analytics = readAnalyticsPayload();
    renderAllAnalytics(analytics);

    const refreshBtn = document.getElementById("refreshAnalyticsBtn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", async function () {
        refreshBtn.disabled = true;
        try {
          const res = await fetch("/api/v1/admin/stats", {
            credentials: "same-origin",
            headers: { Accept: "application/json" },
          });
          if (res.ok) {
            const fresh = await res.json();
            renderAllAnalytics(fresh);
          }
        } catch (err) {
          // Abaikan error jaringan sementara tanpa merusak UI eksisting
        } finally {
          refreshBtn.disabled = false;
        }
      });
    }
  });
})();
