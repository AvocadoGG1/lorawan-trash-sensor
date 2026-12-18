// LoRaWAN uplink payload decoder (TTN v3 / Helium console "Custom Script").
// Paste into: TTN Application -> Payload formatters -> Uplink,
//         or: Helium console -> Functions -> Decoder (Custom Script).
var DOWNLINK_RESULTS = [
  "none",
  "accepted",
  "out_of_range",
  "conflict",
  "bad_length",
  "unknown_port",
];

function decodeSettingsReport(b) {
  if (b.length !== 11) {
    return { errors: ["settings report must be 11 bytes"] };
  }
  var resultCode = b[0] >> 4;
  return {
    data: {
      last_downlink_result: DOWNLINK_RESULTS[resultCode] || "unknown",
      last_downlink_result_code: resultCode,
      last_downlink_port: b[0] & 0x0f,
      interval_min: (b[1] << 8) | b[2],
      interval_in_use_min: (b[3] << 8) | b[4],
      empty_mm: (b[5] << 8) | b[6],
      full_mm: (b[7] << 8) | b[8],
      lid_mm: (b[9] << 8) | b[10],
    },
  };
}

function decodeUplink(input) {
  var b = input.bytes;
  if (input.fPort === 7) {
    return decodeSettingsReport(b);
  }
  if (input.fPort !== 2 || b.length < 5) {
    return { errors: ["unexpected port/length"] };
  }
  var dist = (b[0] << 8) | b[1];
  var fill = b[2];
  var batt = (b[3] << 8) | b[4];
  var data = {
    distance_mm: dist === 0 ? null : dist,
    fill_percent: fill === 255 ? null : fill,
    battery_v: batt / 1000,
  };
  if (b.length >= 8) {
    var flags = b[5];
    var t = (b[6] << 8) | b[7];
    if (t & 0x8000) t -= 0x10000;
    data.low_battery = !!(flags & 0x01);
    data.lid_open = !!(flags & 0x02);
    data.no_echo = !!(flags & 0x04);
    data.temperature_c = flags & 0x08 ? t / 10 : null;
    // Rev A and kit prototype; the original CubeCell prototype leaves this bit clear.
    data.lid_closed = !!(flags & 0x10);
    data.external_power = !!(flags & 0x20);
  }
  return { data: data };
}

// Helium's console calls Decoder(bytes, port) instead.
function Decoder(bytes, port) {
  return decodeUplink({ bytes: bytes, fPort: port }).data;
}
