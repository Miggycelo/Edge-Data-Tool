// Port of excel_delay_analysis.py: takes the Monitor/Event rows of a converted workbook and
// finds delay instances (record delayed past a threshold) and missing-data windows (gaps larger
// than the typical recording interval), with nearby events attached to each missing window.

function readMonitorRow(row) {
  const recordTime = parseDate(row.record_time);
  const received = parseDate(row.received);
  if (!recordTime || !received) return null;
  const recordEpoch =
    row.record_time_epoch !== undefined && row.record_time_epoch !== null && row.record_time_epoch !== ""
      ? Number(row.record_time_epoch)
      : recordTime.getTime() / 1000;
  return { record_time: recordTime, received, record_time_epoch: recordEpoch };
}

function readEventRow(row) {
  const recordTime = parseDate(row.record_time);
  if (!recordTime) return null;
  const recordEpoch =
    row.record_time_epoch !== undefined && row.record_time_epoch !== null && row.record_time_epoch !== ""
      ? Number(row.record_time_epoch)
      : recordTime.getTime() / 1000;
  return {
    record_time: recordTime,
    received: parseDate(row.received),
    tag: row.tag !== undefined ? row.tag : null,
    type: row.type !== undefined ? row.type : null,
    data: row.data !== undefined ? row.data : null,
    record_time_epoch: recordEpoch,
  };
}

function analyzeExcelDelay(
  monitorSheetRows,
  eventSheetRows,
  {
    delayThresholdSeconds = 60,
    expectedIntervalSeconds = null,
    eventContextSeconds = 900,
    startEpoch = null,
    endEpoch = null,
    sourceFileName = "",
  } = {}
) {
  let monitor = monitorSheetRows.map(readMonitorRow).filter(Boolean);
  if (!monitor.length) throw new Error("The 'Monitor' sheet has no valid record_time/received rows.");

  if (startEpoch !== null) monitor = monitor.filter((r) => r.record_time_epoch >= startEpoch);
  if (endEpoch !== null) monitor = monitor.filter((r) => r.record_time_epoch <= endEpoch);
  if (!monitor.length) throw new Error("No rows remain after applying the epoch filter.");

  // Group by exact record_time (matches the pandas groupby("record_time") behaviour).
  const groupMap = new Map();
  for (const row of monitor) {
    const key = row.record_time.getTime();
    const existing = groupMap.get(key);
    if (!existing) {
      groupMap.set(key, { record_time: row.record_time, received: row.received, row_count: 1 });
    } else {
      existing.row_count += 1;
      if (row.received > existing.received) existing.received = row.received;
    }
  }
  const grouped = [...groupMap.values()].sort((a, b) => a.record_time - b.record_time);

  for (let i = 0; i < grouped.length; i++) {
    const g = grouped[i];
    g.delay_seconds = (g.received - g.record_time) / 1000;
    g.delay_minutes = g.delay_seconds / 60;
    g.record_gap_seconds = i > 0 ? (g.record_time - grouped[i - 1].record_time) / 1000 : null;
  }

  const positiveGaps = grouped.map((g) => g.record_gap_seconds).filter((g) => g !== null);
  let expectedInterval = expectedIntervalSeconds;
  if (expectedInterval === null) {
    const med = median(positiveGaps);
    expectedInterval = med && med > 0 ? Math.round(med) : 60;
  }

  for (const g of grouped) {
    g.missing_intervals = 0;
    g.missing_seconds = 0;
    if (g.record_gap_seconds !== null && g.record_gap_seconds > expectedInterval) {
      const intervals = Math.max(Math.round(g.record_gap_seconds / expectedInterval) - 1, 0);
      g.missing_intervals = intervals;
      g.missing_seconds = intervals * expectedInterval;
    }
    g.is_delayed = g.delay_seconds > delayThresholdSeconds;
  }

  let previousDelayed = false;
  let groupCounter = 0;
  for (const g of grouped) {
    let breaksHere = false;
    if (g.is_delayed) {
      const gapBroke = g.record_gap_seconds !== null && g.record_gap_seconds > expectedInterval;
      breaksHere = !previousDelayed || gapBroke;
      if (breaksHere) groupCounter += 1;
      g.delay_group = groupCounter;
    } else {
      g.delay_group = null;
    }
    previousDelayed = g.is_delayed;
  }

  let events = eventSheetRows.map(readEventRow).filter(Boolean);
  if (startEpoch !== null) events = events.filter((e) => e.record_time_epoch >= startEpoch);
  if (endEpoch !== null) events = events.filter((e) => e.record_time_epoch <= endEpoch);
  events.sort((a, b) => a.record_time - b.record_time);

  const instances = [];
  const delayedRows = grouped.filter((g) => g.is_delayed);
  const byGroup = new Map();
  for (const row of delayedRows) {
    if (!byGroup.has(row.delay_group)) byGroup.set(row.delay_group, []);
    byGroup.get(row.delay_group).push(row);
  }
  for (const chunk of byGroup.values()) {
    if (!chunk.length) continue;
    const first = chunk[0];
    const last = chunk[chunk.length - 1];
    instances.push({
      start_record_time: first.record_time,
      end_record_time: last.record_time,
      start_received_time: first.received,
      end_received_time: last.received,
      duration_seconds: (last.record_time - first.record_time) / 1000 + expectedInterval,
      peak_delay_seconds: Math.max(...chunk.map((r) => r.delay_seconds)),
      record_count: chunk.length,
    });
  }
  instances.sort((a, b) => a.start_record_time - b.start_record_time);

  const missingWindows = [];
  for (const row of grouped) {
    if (row.missing_intervals <= 0) continue;
    const previousRecordTime = new Date(row.record_time.getTime() - row.record_gap_seconds * 1000);
    const missingStart = new Date(previousRecordTime.getTime() + expectedInterval * 1000);
    const missingEnd = new Date(row.record_time.getTime() - expectedInterval * 1000);
    const contextStart = new Date(missingStart.getTime() - eventContextSeconds * 1000);
    const contextEnd = new Date(row.record_time.getTime() + eventContextSeconds * 1000);

    const nearbyEvents = events
      .filter((e) => e.record_time >= contextStart && e.record_time <= contextEnd)
      .map((e) => ({ record_time: e.record_time, received: e.received, tag: e.tag, type: e.type, data: e.data }));

    missingWindows.push({
      previous_record_time: previousRecordTime,
      missing_start_time: missingStart,
      missing_end_time: missingEnd,
      next_record_time: row.record_time,
      missing_intervals: row.missing_intervals,
      duration_seconds: row.missing_seconds,
      nearby_events: nearbyEvents,
    });
  }

  const totalMissingSeconds = grouped.reduce((sum, g) => sum + g.missing_seconds, 0);
  const totalMissingRecords = grouped.reduce((sum, g) => sum + g.missing_intervals, 0);
  const totalDelayedRecordSeconds = delayedRows.length * expectedInterval;
  const totalDelayedSpanSeconds = instances.reduce((sum, i) => sum + i.duration_seconds, 0);
  const delaySeconds = grouped.map((g) => g.delay_seconds);
  const maxDelaySeconds = delaySeconds.length ? Math.max(...delaySeconds) : 0;
  const avgDelaySeconds = delaySeconds.length ? mean(delaySeconds) : 0;

  const summary = {
    source_file: sourceFileName,
    start_epoch: startEpoch,
    end_epoch: endEpoch,
    expected_interval_seconds: expectedInterval,
    delay_threshold_seconds: delayThresholdSeconds,
    total_records: grouped.length,
    delayed_record_count: delayedRows.length,
    delay_instance_count: instances.length,
    total_delayed_record_seconds: totalDelayedRecordSeconds,
    total_delayed_record_display: formatDuration(totalDelayedRecordSeconds),
    total_delayed_span_seconds: totalDelayedSpanSeconds,
    total_delayed_span_display: formatDuration(totalDelayedSpanSeconds),
    max_delay_seconds: maxDelaySeconds,
    max_delay_display: formatDuration(maxDelaySeconds),
    avg_delay_seconds: avgDelaySeconds,
    avg_delay_display: formatDuration(avgDelaySeconds),
    total_missing_records: totalMissingRecords,
    total_missing_seconds: totalMissingSeconds,
    total_missing_display: formatDuration(totalMissingSeconds),
    missing_data_instance_count: missingWindows.length,
    event_count_loaded: events.length,
    instances,
    missing_windows: missingWindows,
    events,
  };

  return { summary, data: grouped };
}
