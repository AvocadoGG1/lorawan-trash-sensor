// The Things Network v3 uplink payload formatter (Custom JavaScript).
// Paste into: Application -> Payload formatters -> Uplink.
function decodeUplink(input) {
  var b = input.bytes;
  if (input.fPort !== 2 || b.length < 5) {
    return { errors: ["unexpected port/length"] };
  }
  var dist = (b[0] << 8) | b[1];
  var fill = b[2];
  var batt = (b[3] << 8) | b[4];
  return {
    data: {
      distance_mm: dist === 0 ? null : dist,
      fill_percent: fill === 255 ? null : fill,
      battery_v: batt / 1000,
    },
  };
}
