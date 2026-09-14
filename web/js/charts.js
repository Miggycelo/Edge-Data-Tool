// Chart.js rendering for both tabs. Pan/zoom with the mouse wheel or drag; double-click resets.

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
      title: { display: true, text: "Record Time" },
    },
    y: {
      title: { display: true, text: yLabel },
      beginAtZero: true,
      suggestedMax: yMax,
    },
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
      backgroundColor: "red",
      radius: 4,
    };
    annotations[`label-${idx}`] = {
      type: "label",
      xValue: ev.record_time,
      yValue: y,
      content: [`Tag ${ev.tag}`, ev.description],
      font: { size: 10 },
      color: "#b00020",
      backgroundColor: "rgba(255,255,255,0.9)",
      borderColor: "red",
      borderWidth: 1,
      padding: 4,
      yAdjust: -34,
      callout: { display: true, side: 6 },
    };
  });

  const chart = new Chart(canvas, {
    type: "line",
    data: {
      datasets: [
        {
          label: "Delay (minutes)",
          data: points,
          borderColor: "teal",
          backgroundColor: "teal",
          borderWidth: 1.5,
          pointRadius: 0,
          spanGaps: false,
          tension: 0.05,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: baseScales("Delay (minutes)"),
      plugins: {
        title: { display: true, text: fileLabel },
        legend: { display: false },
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
    annotations[`delay-box-${idx}`] = {
      type: "box",
      xMin: instance.start_record_time,
      xMax: instance.end_record_time,
      backgroundColor: "rgba(255, 99, 71, 0.18)",
      borderWidth: 0,
    };
    annotations[`delay-label-${idx}`] = {
      type: "label",
      xValue: instance.start_record_time,
      yValue: instance.peak_delay_seconds / 60,
      content: [
        `Delay #${idx + 1}`,
        `Start: ${formatShort(instance.start_record_time)}`,
        `End: ${formatShort(instance.end_record_time)}`,
      ],
      font: { size: 9 },
      color: "#b23b1a",
      backgroundColor: "rgba(255,255,255,0.92)",
      borderColor: "tomato",
      borderWidth: 1,
      padding: 4,
      yAdjust: -55,
      callout: { display: true, side: 6 },
    };
  });

  if (showMissing) summary.missing_windows.forEach((win, idx) => {
    annotations[`missing-box-${idx}`] = {
      type: "box",
      xMin: win.missing_start_time,
      xMax: win.next_record_time,
      backgroundColor: "rgba(255, 215, 0, 0.18)",
      borderWidth: 0,
    };
    annotations[`missing-label-${idx}`] = {
      type: "label",
      xValue: win.next_record_time,
      yValue: 0,
      content: [
        `Missing #${idx + 1}`,
        `Start: ${formatShort(win.missing_start_time)}`,
        `End: ${formatShort(win.missing_end_time)}`,
        `Duration: ${(win.duration_seconds / 60).toFixed(1)} min`,
      ],
      font: { size: 9 },
      color: "#a15c00",
      backgroundColor: "rgba(255,255,255,0.92)",
      borderColor: "goldenrod",
      borderWidth: 1,
      padding: 4,
      yAdjust: -70,
      xAdjust: 40,
      callout: { display: true, side: 6 },
    };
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
        backgroundColor: "purple",
        radius: 4,
      };
      annotations[`event-label-${n}`] = {
        type: "label",
        xValue: event.record_time,
        yValue: y,
        content: [`${event.type || "Event"} ${event.tag}`, describeTag(event.tag), formatShort(event.record_time)],
        font: { size: 9 },
        color: "#5a1a8a",
        backgroundColor: "rgba(240,230,255,0.95)",
        borderColor: "purple",
        borderWidth: 1,
        padding: 4,
        yAdjust: 34,
        callout: { display: true, side: 6 },
      };
      n += 1;
    }
  }

  const chart = new Chart(canvas, {
    type: "line",
    data: {
      datasets: [
        {
          label: "Delay (minutes)",
          data: points,
          borderColor: "teal",
          backgroundColor: "teal",
          borderWidth: 1.5,
          pointRadius: 0,
          tension: 0.05,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: baseScales("Delay (minutes)", yMax),
      plugins: {
        title: { display: true, text: `Delay Analysis - ${summary.source_file}` },
        legend: { display: false },
        annotation: { annotations },
        zoom: zoomPluginOptions(),
      },
    },
  });

  chartRegistry.set(canvasId, chart);
  wireResetOnDoubleClick(canvasId);
  return chart;
}
