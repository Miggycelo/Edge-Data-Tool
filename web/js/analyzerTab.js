// Wiring for the "Analyze Excel Delay Report" tab: load a converted workbook, run the
// delay/missing-window analysis, show tables, and plot the annotated delay graph.

const analyzerState = {
  summary: null,
  data: null,
};

function summarizeNearbyEvents(events, limit = 3) {
  if (!events.length) return "-";
  const parts = events
    .slice(0, limit)
    .map((e) => `${formatTimestamp(e.record_time)} | ${e.type || "Event"} ${e.tag}`);
  if (events.length > limit) parts.push(`... +${events.length - limit} more`);
  return parts.join("; ");
}

function buildAnalyzerSummaryHtml(summary) {
  const delayStats = [
    ["Delay Instances", summary.delay_instance_count],
    ["Delayed Records", summary.delayed_record_count],
    ["Total Delay Span", summary.total_delayed_span_display],
    ["Average Delay", summary.avg_delay_display],
    ["Maximum Delay", summary.max_delay_display],
  ];
  const missingStats = [
    ["Missing Instances", summary.missing_data_instance_count],
    ["Missing Records", summary.total_missing_records],
    ["Total Missing Time", summary.total_missing_display],
  ];

  const tile = (cls) => ([label, value]) => `
    <div class="stat ${cls}">
      <div class="stat-value">${value}</div>
      <div class="stat-label">${label}</div>
    </div>`;

  return `
    <div class="card-title" title="${summary.source_file}">${summary.source_file}</div>
    <div class="stat-section-label">Delay</div>
    <div class="stat-grid">${delayStats.map(tile("stat-delay")).join("")}</div>
    <div class="stat-section-label">Missing Data</div>
    <div class="stat-grid">${missingStats.map(tile("stat-missing")).join("")}</div>
  `;
}

function populateInstanceTable(summary) {
  const tbody = document.querySelector("#analyzer-instances tbody");
  tbody.innerHTML = "";
  summary.instances.forEach((instance, idx) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td>${formatTimestamp(instance.start_record_time)}</td>
      <td>${formatTimestamp(instance.end_record_time)}</td>
      <td>${formatTimestamp(instance.start_received_time)}</td>
      <td>${formatTimestamp(instance.end_received_time)}</td>
      <td>${(instance.duration_seconds / 60).toFixed(1)} min</td>
      <td>${(instance.peak_delay_seconds / 60).toFixed(1)} min</td>
      <td>${instance.record_count}</td>
    `;
    tbody.appendChild(tr);
  });
}

function populateMissingTable(summary) {
  const tbody = document.querySelector("#analyzer-missing tbody");
  tbody.innerHTML = "";
  summary.missing_windows.forEach((win, idx) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td>${formatTimestamp(win.previous_record_time)}</td>
      <td>${formatTimestamp(win.missing_start_time)}</td>
      <td>${formatTimestamp(win.missing_end_time)}</td>
      <td>${formatTimestamp(win.next_record_time)}</td>
      <td>${win.missing_intervals}</td>
      <td>${(win.duration_seconds / 60).toFixed(1)} min</td>
      <td>${summarizeNearbyEvents(win.nearby_events)}</td>
    `;
    tbody.appendChild(tr);
  });
}

function populateAnalyzerEventCheckboxes(summary) {
  const container = document.getElementById("analyzer-event-checks");
  container.innerHTML = "";

  const seen = new Map();
  for (const event of summary.events) {
    const key = `${event.type}|${event.tag}`;
    if (!seen.has(key)) seen.set(key, event);
  }

  if (!seen.size) {
    container.innerHTML = '<p class="muted">No events found in the Event sheet.</p>';
    return;
  }

  for (const [key, event] of seen) {
    const label = document.createElement("label");
    label.className = "check-item";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.dataset.key = key;
    input.addEventListener("change", () => {
      if (!document.getElementById("chart-modal").classList.contains("hidden")) {
        plotAnalyzerChart();
      }
    });
    label.appendChild(input);
    label.append(` ${event.type || "Event"} ${event.tag} - ${describeTag(event.tag)}`);
    container.appendChild(label);
  }
}

function selectedAnalyzerEventKeys() {
  const boxes = document.querySelectorAll("#analyzer-event-checks input[type=checkbox]");
  const keys = new Set();
  boxes.forEach((box) => {
    if (box.checked) keys.add(box.dataset.key);
  });
  return keys;
}

async function analyzeExcelFile(file) {
  const buffer = await file.arrayBuffer();
  const workbook = XLSX.read(buffer, { type: "array", cellDates: true });

  const monitorSheet = workbook.Sheets["Monitor"];
  if (!monitorSheet) throw new Error("The workbook has no 'Monitor' sheet.");
  const monitorRows = XLSX.utils.sheet_to_json(monitorSheet, { defval: null });

  const eventSheet = workbook.Sheets["Event"];
  const eventRows = eventSheet ? XLSX.utils.sheet_to_json(eventSheet, { defval: null }) : [];

  const threshold = Number(document.getElementById("an-threshold").value.trim() || "60");
  const startVal = document.getElementById("an-start-epoch").value.trim();
  const endVal = document.getElementById("an-end-epoch").value.trim();

  const { summary, data } = analyzeExcelDelay(monitorRows, eventRows, {
    delayThresholdSeconds: threshold,
    startEpoch: startVal ? Number(startVal) : null,
    endEpoch: endVal ? Number(endVal) : null,
    sourceFileName: file.name,
  });

  analyzerState.summary = summary;
  analyzerState.data = data;

  document.getElementById("analyzer-summary").innerHTML = buildAnalyzerSummaryHtml(summary);
  populateInstanceTable(summary);
  populateMissingTable(summary);
  populateAnalyzerEventCheckboxes(summary);
}

function markerToggleOptions() {
  return {
    showDelays: document.getElementById("an-toggle-delays").checked,
    showMissing: document.getElementById("an-toggle-missing").checked,
  };
}

function plotAnalyzerChart() {
  if (!analyzerState.summary || !analyzerState.data) {
    alert("Load an Excel file first.");
    return;
  }
  openChartModal();
  renderDelayChart(
    "chart-canvas",
    analyzerState.summary,
    analyzerState.data,
    selectedAnalyzerEventKeys(),
    markerToggleOptions()
  );
}

function initAnalyzerTab() {
  document.getElementById("an-file-input").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      await analyzeExcelFile(file);
    } catch (err) {
      alert(`Analysis error: ${err.message}`);
    }
  });

  document.getElementById("an-plot-btn").addEventListener("click", plotAnalyzerChart);

  // Live-refresh the graph when a marker toggle changes and it's already open.
  ["an-toggle-delays", "an-toggle-missing"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => {
      if (!document.getElementById("chart-modal").classList.contains("hidden")) {
        plotAnalyzerChart();
      }
    });
  });
}
