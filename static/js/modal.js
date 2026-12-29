// static/js/modal.js
document.addEventListener("DOMContentLoaded", function () {
  const modal = document.getElementById("detailModal");
  if (!modal) return;

  const modalTitle = modal.querySelector(".modal-title");
  const modalBody = modal.querySelector(".modal-body");

  function renderTenantDetail(data) {
    if (!data) return;

    const nama = data.nama || "-";
    const jenis = data.jenis || "-";
    const lokasi = data.lokasi || "-";
    const terminal = data.terminal || "";
    const rating = data.rating ?? "-";
    const review = data.review ?? "-";
    const match = data.match !== undefined && data.match !== "" ? Number(data.match) : null;
    const rank = data.rank !== undefined && data.rank !== "" ? Number(data.rank) : null;
    const hargaText =
      typeof window.formatPriceLabel === "function"
        ? window.formatPriceLabel(data.harga)
        : !data.harga || String(data.harga).toLowerCase() === "non_applicable"
          ? "-"
          : data.harga;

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
    priceBadge.textContent = `Harga: ${hargaText}`;
    badgeRow.appendChild(priceBadge);

    imgCol.appendChild(badgeRow);

    // Kolom detail informasi
    const infoCol = document.createElement("div");
    infoCol.className = "col-md-7";

    // Blok skor kecocokan jika berasal dari hasil rekomendasi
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
          ? `Rekomendasi Teratas #${rank}`
          : "Indikator Kecocokan Filter";
      const matchVal = document.createElement("span");
      matchVal.className = "jtr-badge-teal tabular-nums";
      matchVal.textContent = `${match}% cocok`;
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
      reason.textContent =
        "Peringkat dihitung berdasarkan kesesuaian lokasi terminal, kategori aktivitas, rentang harga, rating, dan jumlah ulasan penumpang.";

      matchBox.appendChild(matchHead);
      matchBox.appendChild(bar);
      matchBox.appendChild(reason);
      infoCol.appendChild(matchBox);
    }

    const table = document.createElement("table");
    table.className = "table table-borderless align-middle mb-0";
    const tbody = document.createElement("tbody");

    const rows = [
      ["Nama Tenant", nama, false],
      ["Jenis Usaha", jenis, false],
      ["Lokasi", lokasi, false],
      ["Rating", `${rating} / 5.0`, true],
      ["Total Ulasan", `${review} ulasan`, true],
      ["Rentang Harga", hargaText, false],
    ];

    rows.forEach(([label, value, isNumeric], index) => {
      const tr = document.createElement("tr");
      const th = document.createElement("th");
      th.scope = "row";
      th.className = "text-secondary fw-semibold ps-0";
      if (index === 0) th.style.width = "38%";
      th.textContent = label;

      const td = document.createElement("td");
      td.className = isNumeric ? "fw-semibold tabular-nums" : "fw-medium";
      td.textContent = value;

      tr.appendChild(th);
      tr.appendChild(td);
      tbody.appendChild(tr);
    });

    table.appendChild(tbody);
    infoCol.appendChild(table);
    row.appendChild(imgCol);
    row.appendChild(infoCol);
    modalBody.appendChild(row);
  }

  modal.addEventListener("show.bs.modal", function (event) {
    const trigger = event.relatedTarget;
    if (!trigger) return;
    const source = trigger.closest("[data-nama]") || trigger;
    renderTenantDetail(source.dataset);
  });
});
