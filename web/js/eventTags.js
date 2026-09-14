// Tag number -> human description, ported from the old Data_Tool.py EVENT_DESCRIPTIONS map.
const EVENT_DESCRIPTIONS = {
  37: "Error EMC",
  40: "Monitor Data Skip",
  34: "EMU Fault",
  106: "Max VTHD",
  133: "Device Tamper",
  107: "Delta Earth Fault",
  130: "Over Current",
  161: "Under Power Factor",
  144: "Loss of Phase",
  145: "Partial Voltage Loss",
  38: "MCU Reset",
  129: "No Current Reading",
  105: "Voltage Imbalance",
  132: "Reverse Power Event",
  102: "Voltage Swell",
  99: "Over Voltage",
  101: "Vsag",
  97: "Under Voltage",
  110: "Voltage Recovery",
  103: "Vflicker",
  108: "Upper RVC",
  134: "Power Good",
  195: "Over Frequency",
  139: "Neutral Over Current",
  138: "Max ITHD Warning",
  35: "Comms Lost Alert",
  137: "Current Imbalance Fault",
  109: "Lower RVC",
  193: "Under Frequency",
  167: "Power Outage Fault",
  104: "No Voltage Reading",
  166: "Power Outage Fault",
  168: "True Power Outage",
};

function describeTag(tag) {
  if (tag === null || tag === undefined || tag === "") return "Unknown Event";
  const numeric = Number(tag);
  if (Number.isFinite(numeric) && EVENT_DESCRIPTIONS[numeric]) {
    return EVENT_DESCRIPTIONS[numeric];
  }
  return `Unknown Event ${tag}`;
}
