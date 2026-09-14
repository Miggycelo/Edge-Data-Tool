// Tab switching and the shared chart modal used by both tabs.

function openChartModal() {
  document.getElementById("chart-modal").classList.remove("hidden");
}

function closeChartModal() {
  document.getElementById("chart-modal").classList.add("hidden");
  destroyChart("chart-canvas");
}

function initTabs() {
  const buttons = document.querySelectorAll(".tab-btn");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      buttons.forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initConverterTab();
  initAnalyzerTab();
  document.getElementById("chart-modal-close").addEventListener("click", closeChartModal);
  document.getElementById("chart-modal").addEventListener("click", (e) => {
    if (e.target.id === "chart-modal") closeChartModal();
  });
});
