// Shared date/number helpers used by the summary and delay-analysis modules.

function parseDate(value) {
  if (value === null || value === undefined || value === "") return null;
  if (value instanceof Date) return isNaN(value.getTime()) ? null : value;
  if (typeof value === "number") {
    // Excel serial date (days since 1899-12-30) vs. epoch seconds vs. epoch ms.
    if (value > 1e12) return new Date(value);
    if (value > 1e9) return new Date(value * 1000);
    if (value > 0 && value < 100000) {
      const epochMs = Math.round((value - 25569) * 86400 * 1000);
      return new Date(epochMs);
    }
    return null;
  }
  const parsed = new Date(value);
  return isNaN(parsed.getTime()) ? null : parsed;
}

function toEpochSeconds(value) {
  const date = parseDate(value);
  return date ? date.getTime() / 1000 : null;
}

function round2(value) {
  if (value === null || value === undefined || !Number.isFinite(value)) return null;
  return Math.round(value * 100) / 100;
}

function mean(arr) {
  if (!arr.length) return null;
  return arr.reduce((a, b) => a + b, 0) / arr.length;
}

function median(arr) {
  if (!arr.length) return null;
  const sorted = [...arr].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function formatDuration(totalSeconds) {
  totalSeconds = Math.max(Number(totalSeconds) || 0, 0);
  const totalMinutes = Math.floor(Math.round(totalSeconds) / 60);
  const seconds = Math.round(totalSeconds) % 60;
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours) return `${hours}h ${minutes}m ${seconds}s`;
  if (minutes) return `${minutes}m ${seconds}s`;
  return `${seconds}s`;
}

function formatTimestamp(date) {
  if (!date) return "-";
  const pad = (n, len = 2) => String(n).padStart(len, "0");
  return (
    `${date.getUTCFullYear()}-${pad(date.getUTCMonth() + 1)}-${pad(date.getUTCDate())} ` +
    `${pad(date.getUTCHours())}:${pad(date.getUTCMinutes())}:${pad(date.getUTCSeconds())} UTC`
  );
}

function formatShort(date) {
  if (!date) return "-";
  const pad = (n) => String(n).padStart(2, "0");
  return `${pad(date.getUTCMonth() + 1)}-${pad(date.getUTCDate())} ${pad(date.getUTCHours())}:${pad(date.getUTCMinutes())}`;
}
