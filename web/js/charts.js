// Chart.js rendering for both tabs. Pan/zoom with the mouse wheel or drag; double-click resets.
//
// Color roles (see palette.md-style reasoning): the delay line is plain data, so it takes a
// neutral categorical hue (blue). "Delay" and "missing data" are operational severity states,
// not identities, so they use fixed status colors (warning amber / critical red) rather than
// arbitrary categorical hues. Events are a third, unrelated identity, so they get their own
// categorical hue (violet) and never borrow the status colors.
const VIZ = {
  line: "#2a78d6",
  lineWash: "rgba(42, 120, 214, 0.10)",
  warning: "#fab219",
  warningWash: "rgba(250, 178, 25, 0.16)",
  critical: "#d03b3b",
  criticalWash: "rgba(208, 59, 59, 0.13)",
  event: "#4a3aa7",
  ink: "#0b0b0b",
  inkSecondary: "#52514e",
  inkMuted: "#898781",
  gridline: "#e1e0d9",
  baseline: "#c3c2b7",
  surface: "#fcfcfb",
};

const chartRegistry = new Map();

function destroyChart(canvasId) {
  const existing = chartRegistry.get(canvasId);
  if (existing) {
    existing.destroy();
    chartRegistry.delete(canvasId);
  }
}

function baseScales(yLabel, yMax) {
  return {
    x: {
      type: "time",
      time: { tooltipFormat: "yyyy-MM-dd HH:mm:ss" },
      title: { display: true, text: "Record Time", color: VIZ.inkSecondary, font: { weight: "600" } },
      grid: { color: VIZ.gridline, tickLength: 6 },
      border: { color: VIZ.baseline },
      ticks: { color: VIZ.inkMuted },
    },
    y: {
      title: { display: true, text: yLabel, color: VIZ.inkSecondary, font: { weight: "600" } },
      beginAtZero: true,
      suggestedMax: yMax,
      grid: { color: VIZ.gridline },
      border: { color: VIZ.baseline },
      ticks: { color: VIZ.inkMuted },
    },
  };
}

function baseTooltip() {
  return {
    backgroundColor: VIZ.ink,
    titleFont: { weight: "600" },
    padding: 10,
    cornerRadius: 6,
    displayColors: false,
  };
}

function zoomPluginOptions() {
  return {
    pan: { enabled: true, mode: "xy", modifierKey: null },
    zoom: {
      wheel: { enabled: true },
      pinch: { enabled: true },
      drag: { enabled: false },
      mode: "xy",
    },
    limits: {
      x: { min: "original", max: "original" },
      y: { min: "original", max: "original" },
    },
  };
}

function wireResetOnDoubleClick(canvasId) {
  const canvas = document.getElementById(canvasId);
  canvas.ondblclick = () => {
    const chart = chartRegistry.get(canvasId);
    if (chart) chart.resetZoom();
  };
}

function findNearestSeriesY(series, targetDate) {
  let best = null;
  let bestDiff = Infinity;
  for (const point of series) {
    if (point.record_time == null) continue;
    const diff = Math.abs(point.record_time.getTime() - targetDate.getTime());
    if (diff < bestDiff) {
      bestDiff = diff;
      best = point;
    }
  }
  return best ? best.delay_min ?? best.delay_minutes ?? 0 : 0;
}

function lineDataset(points) {
  return {
    label: "Delay (minutes)",
    data: points,
    borderColor: VIZ.line,
    backgroundColor: VIZ.lineWash,
    fill: true,
    borderWidth: 2,
    borderCapStyle: "round",
    borderJoinStyle: "round",
    pointRadius: 0,
    pointHitRadius: 8,
    spanGaps: false,
    tension: 0.05,
  };
}

// A small pill badge (just a number) instead of a verbose multi-line box, so instances that sit
// close together don't collide — full start/end/duration detail already lives in the tables
// below the chart.
function numberBadge(id, xValue, yValue, index, bg, textColor) {
  return {
    [id]: {
      type: "label",
      xValue,
      yValue,
      content: [String(index + 1)],
      font: { size: 10, weight: "700" },
      color: textColor,
      backgroundColor: bg,
      borderWidth: 0,
      borderRadius: 8,
      padding: { top: 2, bottom: 2, left: 6, right: 6 },
    },
  };
}

// --- Tab 1: JSON summary/delay chart with optional event markers ---
function renderSummaryChart(canvasId, fileLabel, series, selectedEvents) {
  destroyChart(canvasId);
  const canvas = document.getElementById(canvasId);
  const points = series.map((p) => ({ x: p.record_time, y: p.delay_min }));

  const annotations = {};
  (selectedEvents || []).forEach((ev, idx) => {
    const y = findNearestSeriesY(series, ev.record_time);
    annotations[`marker-${idx}`] = {
      type: "point",
      xValue: ev.record_time,
      yValue: y,
      backgroundColor: VIZ.event,
      borderColor: VIZ.surface,
      borderWidth: 2,
      radius: 4,
    };
    annotations[`label-${idx}`] = {
      type: "label",
      xValue: ev.record_time,
      yValue: y,
      content: [`Tag ${ev.tag} – ${ev.description}`],
      font: { size: 10, weight: "600" },
      color: VIZ.ink,
      backgroundColor: "rgba(252,252,251,0.95)",
      borderColor: VIZ.event,
      borderWidth: 1,
      borderRadius: 4,
      padding: 5,
      yAdjust: -30,
      callout: { display: true, side: 6, borderColor: VIZ.event },
    };
  });

  const chart = new Chart(canvas, {
    type: "line",
    data: { datasets: [lineDataset(points)] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: baseScales("Delay (minutes)"),
      plugins: {
        title: { display: true, text: fileLabel, color: VIZ.ink, font: { size: 14, weight: "700" } },
        legend: { display: false },
        tooltip: baseTooltip(),
        annotation: { annotations },
        zoom: zoomPluginOptions(),
      },
    },
  });

  chartRegistry.set(canvasId, chart);
  wireResetOnDoubleClick(canvasId);
  return chart;
}

// --- Tab 2: delay-instance / missing-window chart with optional selected events ---
function renderDelayChart(canvasId, summary, data, selectedEventKeys, options = {}) {
  const { showDelays = true, showMissing = true } = options;
  destroyChart(canvasId);
  const canvas = document.getElementById(canvasId);
  const points = data.map((p) => ({ x: p.record_time, y: p.delay_minutes }));

  let yMax = 30;
  for (const p of data) if (p.delay_minutes > yMax) yMax = Math.ceil(p.delay_minutes * 1.1);

  const annotations = {};

  if (showDelays) summary.instances.forEach((instance, idx) => {
    const mid = new Date((instance.start_record_time.getTime() + instance.end_record_time.getTime()) / 2);
    annotations[`delay-box-${idx}`] = {
      type: "box",
      xMin: instance.start_record_time,
      xMax: instance.end_record_time,
      backgroundColor: VIZ.warningWash,
      borderWidth: 0,
    };
    Object.assign(annotations, numberBadge(`delay-badge-${idx}`, mid, yMax * 0.97, idx, VIZ.warning, VIZ.ink));
  });

  if (showMissing) summary.missing_windows.forEach((win, idx) => {
    const mid = new Date((win.missing_start_time.getTime() + win.next_record_time.getTime()) / 2);
    annotations[`missing-box-${idx}`] = {
      type: "box",
      xMin: win.missing_start_time,
      xMax: win.next_record_time,
      backgroundColor: VIZ.criticalWash,
      borderWidth: 0,
    };
    Object.assign(annotations, numberBadge(`missing-badge-${idx}`, mid, yMax * 0.78, idx, VIZ.critical, "#ffffff"));
  });

  if (selectedEventKeys && selectedEventKeys.size) {
    let n = 0;
    for (const event of summary.events) {
      const key = `${event.type}|${event.tag}`;
      if (!selectedEventKeys.has(key)) continue;
      const y = findNearestSeriesY(data, event.record_time);
      annotations[`event-point-${n}`] = {
        type: "point",
        xValue: event.record_time,
        yValue: y,
        backgroundColor: VIZ.event,
        borderColor: VIZ.surface,
        borderWidth: 2,
        radius: 4,
      };
      annotations[`event-label-${n}`] = {
        type: "label",
        xValue: event.record_time,
        yValue: y,
        content: [`${event.type || "Event"} ${event.tag} – ${describeTag(event.tag)}`, formatShort(event.record_time)],
        font: { size: 9, weight: "600" },
        color: VIZ.ink,
        backgroundColor: "rgba(252,252,251,0.95)",
        borderColor: VIZ.event,
        borderWidth: 1,
        borderRadius: 4,
        padding: 5,
        yAdjust: 34,
        callout: { display: true, side: 6, borderColor: VIZ.event },
      };
      n += 1;
    }
  }

  const chart = new Chart(canvas, {
    type: "line",
    data: { datasets: [lineDataset(points)] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: baseScales("Delay (minutes)", yMax),
      plugins: {
        title: {
          display: true,
          text: `Delay Analysis – ${summary.source_file}`,
          color: VIZ.ink,
          font: { size: 14, weight: "700" },
        },
        legend: { display: false },
        tooltip: baseTooltip(),
        annotation: { annotations },
        zoom: zoomPluginOptions(),
      },
    },
  });

  chartRegistry.set(canvasId, chart);
  wireResetOnDoubleClick(canvasId);
  return chart;
}
