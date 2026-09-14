// Port of summary_tool.py: per-file delay/missing-data stats straight off the raw JSON export,
// used by the "Convert & Summary" tab before anything is written to Excel.

function summarizeJson(packets, { startEpoch, endEpoch } = {}) {
  let rows = packets
    .filter((p) => p && p.record_time != null && p.received != null)
    .map((p) => ({
      record_time: parseDate(p.record_time),
      received: parseDate(p.received),
      received_epoch: p.received_epoch != null ? Number(p.received_epoch) : null,
    }))
    .filter((r) => r.record_time && r.received);

  if (startEpoch !== null && startEpoch !== undefined) {
    rows = rows.filter((r) => r.received_epoch === null || r.received_epoch >= startEpoch);
  }
  if (endEpoch !== null && endEpoch !== undefined) {
    rows = rows.filter((r) => r.received_epoch === null || r.received_epoch <= endEpoch);
  }

  rows.sort((a, b) => a.record_time - b.record_time);

  const delays = new Array(rows.length).fill(null);
  const gapsSeconds = new Array(rows.length).fill(null);

  for (let i = 0; i < rows.length; i++) {
    delays[i] = (rows[i].received - rows[i].record_time) / 1000 / 60; // minutes
    if (i > 0) gapsSeconds[i] = (rows[i].record_time - rows[i - 1].record_time) / 1000;
  }

  // A gap of more than 60s before a record makes its delay value unreliable for stats/plotting.
  for (let i = 0; i < rows.length; i++) {
    if (gapsSeconds[i] !== null && gapsSeconds[i] > 60) delays[i] = null;
  }

  const validDelays = delays.filter((d) => d !== null && Number.isFinite(d));
  const avgDelayMin = validDelays.length ? mean(validDelays) : null;
  const maxDelayMin = validDelays.length ? Math.max(...validDelays) : null;

  let missing1min = 0;
  let sumMissingMinutes = 0;
  for (let i = 0; i < rows.length; i++) {
    if (gapsSeconds[i] === null) continue;
    const gapMinutes = gapsSeconds[i] / 60;
    if (gapMinutes > 1) {
      missing1min += 1;
      sumMissingMinutes += gapMinutes;
    }
  }

  const summary = {
    missing_1min: missing1min,
    sum_missing: Math.round(sumMissingMinutes),
    avg_delay_min: round2(avgDelayMin),
    max_delay_min: round2(maxDelayMin),
    avg_delay_s: avgDelayMin !== null ? round2(avgDelayMin * 60) : null,
    max_delay_s: maxDelayMin !== null ? round2(maxDelayMin * 60) : null,
  };

  const series = rows.map((r, i) => ({ record_time: r.record_time, delay_min: delays[i] }));

  return { summary, series };
}
