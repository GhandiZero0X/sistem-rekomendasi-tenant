// static/js/loading.js
document.addEventListener("DOMContentLoaded", function () {
  const loader = document.getElementById("loading-page");
  if (!loader) return;

  const hideLoader = () => {
    if (loader.classList.contains("is-hiding")) return;
    loader.classList.add("is-hiding");
    setTimeout(() => {
      loader.style.display = "none";
    }, 500);
  };

  // Jalankan animasi perakitan logo singkat (~1.25 detik) lalu fade-out halus
  const timer = setTimeout(hideLoader, 1250);

  window.addEventListener(
    "load",
    function () {
      // Pastikan tidak melebihi batas waktu maksimum walaupun aset lambat
      setTimeout(() => {
        clearTimeout(timer);
        hideLoader();
      }, 950);
    },
    { once: true }
  );
});
