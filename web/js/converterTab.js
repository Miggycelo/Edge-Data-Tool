// Wiring for the "Convert JSON & Summaries" tab: load raw Edge JSON exports, show per-file
// delay/missing-data summaries, graph them with optional event markers, and export to .xlsx.

const converterState = {
  files: [], // { name, packets }
  events: [], // raw items from the selected event-marker file
};

function converterEpochRange() {
  const startVal = document.getElementById("conv-start-epoch").value.trim();
  const endVal = document.getElementById("conv-end-epoch").value.trim();
  return {
    startEpoch: startVal ? Number(startVal) : null,
    endEpoch: endVal ? Number(endVal) : null,
  };
}

function checkedEventTags() {
  const boxes = document.querySelectorAll("#conv-event-checks input[type=checkbox]");
  const tags = new Set();
  boxes.forEach((box) => {
    if (box.checked) tags.add(box.dataset.tag);
  });
  return tags;
}

function selectedEventsForChart() {
  const tags = checkedEventTags();
  if (!tags.size) return [];
  const out = [];
  for (const item of converterState.events) {
    const tag = item && item.tag !== undefined ? String(item.tag) : null;
    if (tag === null || !tags.has(tag)) continue;
    const epoch = item.record_time_epoch ?? item.time_epoch;
    const date = epoch !== undefined && epoch !== null ? new Date(Number(epoch) * 1000) : parseDate(item.record_time);
    if (!date) continue;
    out.push({ record_time: date, tag, description: describeTag(tag) });
  }
  return out;
}

function renderEventCheckboxes() {
  const container = document.getElementById("conv-event-checks");
  container.innerHTML = "";
  const tags = [...new Set(converterState.events.map((item) => item && item.tag).filter((t) => t !== undefined && t !== null))];
  tags.sort((a, b) => Number(a) - Number(b));

  if (!tags.length) {
    container.innerHTML = '<p class="muted">No tags found in the selected event file.</p>';
    return;
  }

  for (const tag of tags) {
    const label = document.createElement("label");
    label.className = "check-item";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.dataset.tag = String(tag);
    label.appendChild(input);
    label.append(` Tag ${tag} - ${describeTag(tag)}`);
    container.appendChild(label);
  }
}

function buildSummaryCard(file) {
  const { startEpoch, endEpoch } = converterEpochRange();
  const { summary, series } = summarizeJson(file.packets, { startEpoch, endEpoch });
  file.series = series;

  const card = document.createElement("div");
  card.className = "card";

  const info = document.createElement("div");
  info.className = "card-info";
  info.innerHTML = `
    <div class="card-title" title="${file.name}">${file.name}</div>
    <div class="stat-grid stat-grid-compact">
      <div class="stat stat-missing">
        <div class="stat-value">${summary.missing_1min}</div>
        <div class="stat-label">Missing Instances</div>
      </div>
      <div class="stat stat-missing">
        <div class="stat-value">${summary.sum_missing}</div>
        <div class="stat-label">Total Missing (min)</div>
      </div>
      <div class="stat stat-delay">
        <div class="stat-value">${summary.avg_delay_min ?? "-"}</div>
        <div class="stat-label">Avg Delay (min)</div>
      </div>
      <div class="stat stat-delay">
        <div class="stat-value">${summary.max_delay_min ?? "-"}</div>
        <div class="stat-label">Max Delay (min)</div>
      </div>
    </div>
    <div class="card-subtext">Avg ${summary.avg_delay_s ?? "-"}s &middot; Max ${summary.max_delay_s ?? "-"}s</div>
  `;
  card.appendChild(info);

  const actions = document.createElement("div");
  actions.className = "card-actions";

  const graphBtn = document.createElement("button");
  graphBtn.textContent = "Graph Data";
  graphBtn.className = "btn";
  graphBtn.addEventListener("click", () => {
    if (!file.series.length) {
      alert("No data available for plotting.");
      return;
    }
    openChartModal();
    renderSummaryChart("chart-canvas", file.name, file.series, selectedEventsForChart());
  });
  actions.appendChild(graphBtn);

  const convertBtn = document.createElement("button");
  convertBtn.textContent = "Convert to Excel";
  convertBtn.className = "btn btn-primary";
  convertBtn.addEventListener("click", () => {
    try {
      const { workbook, filenameHint } = buildWorkbookFromPackets(file.packets);
      downloadWorkbook(workbook, filenameHint);
    } catch (err) {
      alert(`Error converting ${file.name}: ${err.message}`);
    }
  });
  actions.appendChild(convertBtn);

  card.appendChild(actions);
  return card;
}

function renderConverterResults() {
  const grid = document.getElementById("conv-results");
  grid.innerHTML = "";
  for (const file of converterState.files) {
    try {
      grid.appendChild(buildSummaryCard(file));
    } catch (err) {
      const card = document.createElement("div");
      card.className = "card card-error";
      card.textContent = `${file.name}: ${err.message}`;
      grid.appendChild(card);
    }
  }
}

async function handleJsonFileSelection(fileList) {
  const files = [];
  for (const file of fileList) {
    try {
      const text = await file.text();
      const packets = JSON.parse(text);
      files.push({ name: file.name, packets: Array.isArray(packets) ? packets : [] });
    } catch (err) {
      alert(`Could not read ${file.name}: ${err.message}`);
    }
  }
  converterState.files = files;
  renderConverterResults();
}

async function handleEventFileSelection(file) {
  if (!file) return;
  try {
    const text = await file.text();
    const data = JSON.parse(text);
    converterState.events = Array.isArray(data) ? data : [];
    renderEventCheckboxes();
  } catch (err) {
    alert(`Could not read event file: ${err.message}`);
  }
}

function convertAllToExcel() {
  if (!converterState.files.length) {
    alert("No files loaded.");
    return;
  }
  for (const file of converterState.files) {
    try {
      const { workbook, filenameHint } = buildWorkbookFromPackets(file.packets);
      downloadWorkbook(workbook, filenameHint);
    } catch (err) {
      alert(`Error converting ${file.name}: ${err.message}`);
    }
  }
}

function initConverterTab() {
  document.getElementById("conv-json-input").addEventListener("change", (e) => {
    handleJsonFileSelection(e.target.files);
  });
  document.getElementById("conv-event-input").addEventListener("change", (e) => {
    handleEventFileSelection(e.target.files[0]);
  });
  document.getElementById("conv-convert-all").addEventListener("click", convertAllToExcel);
  document.getElementById("conv-start-epoch").addEventListener("change", renderConverterResults);
  document.getElementById("conv-end-epoch").addEventListener("change", renderConverterResults);
}
