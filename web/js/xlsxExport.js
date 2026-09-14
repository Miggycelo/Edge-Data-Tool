// Port of json_to_excel.py: turns the raw Edge JSON export (an array of RAW_DATA/EVENT/STATUS
// packets) into a Monitor/Event/Status workbook, using SheetJS instead of xlsxwriter.

const STANDARD_HEADERS = [
  "serial_id",
  "device_id",
  "product_type",
  "record_time",
  "received",
  "record_time_epoch",
  "received_epoch",
  "type",
  "tag",
];

function normalizeScalar(header, rawValue) {
  if (rawValue === null || rawValue === undefined) return "";

  if (typeof rawValue === "number" && Number.isFinite(rawValue)) return rawValue;

  if (typeof rawValue === "string") {
    const trimmed = rawValue.trim();
    if (trimmed !== "" && /^-?\d+(\.\d+)?$/.test(trimmed)) {
      const asNumber = Number(trimmed);
      if (Number.isFinite(asNumber)) return asNumber;
    }
  }

  if (typeof rawValue === "boolean") return rawValue ? 1 : 0;

  let value = rawValue;
  if (header === "data" && value && typeof value === "object" && "value" in value) {
    try {
      value = JSON.parse(value.value);
    } catch (e) {
      value = value.value;
    }
  }

  try {
    let text = JSON.stringify(value);
    if (text.startsWith('"') && text.endsWith('"')) text = text.slice(1, -1);
    return text;
  } catch (e) {
    return String(value);
  }
}

// RAW_DATA packets carry their per-second samples as data.value = [ {...}, {...} ] (an array of
// measurement objects). Handles that shape, a bare array, or either wrapped in a JSON string.
function extractDataArray(rawData) {
  let value = rawData;
  if (typeof value === "string") {
    try {
      value = JSON.parse(value);
    } catch (e) {
      return null;
    }
  }
  if (value && typeof value === "object" && !Array.isArray(value) && "value" in value) {
    value = value.value;
    if (typeof value === "string") {
      try {
        value = JSON.parse(value);
      } catch (e) {
        /* leave as-is; will fail the Array.isArray check below */
      }
    }
  }
  return Array.isArray(value) ? value : null;
}

// Builds the {headers, rows} table for one sheet type ("RAW_DATA", "EVENT", or "STATUS").
function buildSheetRows(packets, packetType, lastHeaderName) {
  const dynamicHeaders = [];
  const rows = [];
  let assumedSerial = null;

  for (const packet of packets) {
    if (packet.type !== packetType) continue;

    const base = {};
    for (const header of STANDARD_HEADERS) {
      base[header] = normalizeScalar(header, packet[header]);
    }
    if (base.serial_id !== "" && assumedSerial === null) assumedSerial = base.serial_id;

    if (packetType === "RAW_DATA") {
      const subObjects = extractDataArray(packet.data);

      if (subObjects && subObjects.length) {
        for (const obj of subObjects) {
          const row = { ...base };
          for (const [key, value] of Object.entries(obj)) {
            if (!dynamicHeaders.includes(key)) dynamicHeaders.push(key);
            row[key] = normalizeScalar(key, value);
          }
          rows.push(row);
        }
        continue;
      }

      rows.push({ ...base, [lastHeaderName]: normalizeScalar(lastHeaderName, packet.data) });
    } else {
      rows.push({ ...base, [lastHeaderName]: normalizeScalar(lastHeaderName, packet[lastHeaderName]) });
    }
  }

  const headers =
    packetType === "RAW_DATA" && dynamicHeaders.length
      ? [...STANDARD_HEADERS, ...dynamicHeaders]
      : [...STANDARD_HEADERS, lastHeaderName];

  return { headers, rows, assumedSerial };
}

function sheetFromRows(headers, rows) {
  const aoa = [headers, ...rows.map((row) => headers.map((h) => (row[h] !== undefined ? row[h] : "")))];
  return XLSX.utils.aoa_to_sheet(aoa);
}

// Builds the workbook and returns { workbook, filenameHint }. Caller decides how to save it.
function buildWorkbookFromPackets(packets) {
  const workbook = XLSX.utils.book_new();
  let assumedSerial = null;

  const monitor = buildSheetRows(packets, "RAW_DATA", "data");
  const event = buildSheetRows(packets, "EVENT", "data");
  const status = buildSheetRows(packets, "STATUS", "value");

  assumedSerial = monitor.assumedSerial || event.assumedSerial || status.assumedSerial;

  XLSX.utils.book_append_sheet(workbook, sheetFromRows(monitor.headers, monitor.rows), "Monitor");
  XLSX.utils.book_append_sheet(workbook, sheetFromRows(event.headers, event.rows), "Event");
  XLSX.utils.book_append_sheet(workbook, sheetFromRows(status.headers, status.rows), "Status");

  const filenameHint = assumedSerial
    ? `${assumedSerial}_monitor_load_${cryptoRandomId()}.xlsx`
    : `monitor_load_${cryptoRandomId()}.xlsx`;

  return { workbook, filenameHint };
}

function cryptoRandomId() {
  if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID();
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function downloadWorkbook(workbook, filename) {
  XLSX.writeFile(workbook, filename);
}
