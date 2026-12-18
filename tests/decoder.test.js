const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const decoder = vm.createContext({});
const source = process.argv[2] || path.join(__dirname, "../firmware/ttn_decoder.js");
vm.runInContext(fs.readFileSync(source, "utf8"), decoder);
const decode = (flags, bytes = [0x03, 0x84, 50, 0x0e, 0x74, flags, 0xff, 0x83]) =>
  JSON.parse(JSON.stringify(decoder.decodeUplink({ fPort: 2, bytes }).data));

const booleanFlags = {
  1: "low_battery", 2: "lid_open", 4: "no_echo", 16: "lid_closed", 32: "external_power",
};
for (const mask of [0, 1, 2, 4, 8, 16, 32, 63]) {
  const data = decode(mask);
  for (const [bit, field] of Object.entries(booleanFlags)) {
    assert.equal(data[field], Boolean(mask & Number(bit)), field);
  }
  assert.equal(data.temperature_c, mask & 8 ? -12.5 : null);
  assert.equal(data.distance_mm, 900);
  assert.equal(data.fill_percent, 50);
  assert.equal(data.battery_v, 3.7);
}
const noEcho = [0, 0, 255, 0x0e, 0x74, 4, 0, 0];
assert.equal(decode(4, noEcho).distance_mm, null);
assert.equal(decode(4, noEcho).fill_percent, null);
assert.equal(decoder.Decoder(noEcho, 2).no_echo, true);
assert.deepEqual(decode(0, [0, 100, 95, 0x0e, 0x74]),
  { distance_mm: 100, fill_percent: 95, battery_v: 3.7 });
assert.equal(decoder.decodeUplink({ fPort: 3, bytes: noEcho }).errors.length, 1);
assert.equal(decoder.decodeUplink({ fPort: 2, bytes: [0] }).errors.length, 1);

// Fill 255 means unknown even when there is an echo (rev A lid-closed case).
const lidClosed = decode(0x18, [0x04, 0x4c, 255, 0x0e, 0x74, 0x18, 0x00, 0xd2]);
assert.equal(lidClosed.distance_mm, 1100);
assert.equal(lidClosed.fill_percent, null);
assert.equal(lidClosed.lid_closed, true);
assert.equal(lidClosed.no_echo, false);
assert.equal(lidClosed.temperature_c, 21);
assert.equal(decode(0, [0x03, 0x84, 254, 0x0e, 0x74]).fill_percent, 254);
assert.equal(decode(0, [0x03, 0x84, 0, 0x0e, 0x74]).fill_percent, 0);
assert.equal(decode(0, [0x00, 0x01, 100, 0x0e, 0x74]).distance_mm, 1);
assert.equal(decode(0, [0xff, 0xff, 100, 0xff, 0xff]).distance_mm, 65535);
assert.equal(decode(0, [0xff, 0xff, 100, 0xff, 0xff]).battery_v, 65.535);

// Temperature is a signed 16-bit value in 0.1 C, big-endian.
const temperatures = [
  [0x00, 0x00, 0], [0x00, 0x01, 0.1], [0xff, 0xff, -0.1], [0xff, 0xf6, -1],
  [0xfe, 0x0c, -50], [0x7f, 0xff, 3276.7], [0x80, 0x00, -3276.8], [0x01, 0xf4, 50],
];
for (const [hi, lo, celsius] of temperatures) {
  assert.equal(decode(8, [0x03, 0x84, 50, 0x0e, 0x74, 8, hi, lo]).temperature_c, celsius,
    `temperature bytes ${hi.toString(16)} ${lo.toString(16)}`);
}

// Flags absent in the 5-byte payload: no flag fields at all.
for (const length of [5, 6, 7]) {
  const data = decode(0, [0x03, 0x84, 50, 0x0e, 0x74, 0xff, 0xff].slice(0, length));
  assert.equal("low_battery" in data, false);
  assert.equal("temperature_c" in data, false);
}

// Port 7 settings report (11 bytes, matching encodeSettingsReport in measurement.h).
const decodeSettings = (bytes) =>
  JSON.parse(JSON.stringify(decoder.decodeUplink({ fPort: 7, bytes }).data));

const conflictReport = [0x36, 0x00, 0x0f, 0x00, 0x14, 0x05, 0x78, 0x02, 0xee, 0x02, 0x58];
assert.deepEqual(decodeSettings(conflictReport), {
  last_downlink_result: "conflict",
  last_downlink_result_code: 3,
  last_downlink_port: 6,
  interval_min: 15,
  interval_in_use_min: 20,
  empty_mm: 1400,
  full_mm: 750,
  lid_mm: 600,
});
assert.deepEqual(
  JSON.parse(JSON.stringify(decoder.Decoder(conflictReport, 7))),
  decodeSettings(conflictReport)
);

// After boot/join: no downlink yet, lid check off.
const bootReport = [0x00, 0x00, 0x0f, 0x00, 0x0f, 0x03, 0x84, 0x00, 0x64, 0x00, 0x00];
assert.deepEqual(decodeSettings(bootReport), {
  last_downlink_result: "none",
  last_downlink_result_code: 0,
  last_downlink_port: 0,
  interval_min: 15,
  interval_in_use_min: 15,
  empty_mm: 900,
  full_mm: 100,
  lid_mm: 0,
});

// Every result code and port 15 clamping.
const expectedResults = [
  [0, "none"],
  [1, "accepted"],
  [2, "out_of_range"],
  [3, "conflict"],
  [4, "bad_length"],
  [5, "unknown_port"],
  [6, "unknown"],
  [15, "unknown"],
];
for (const [code, label] of expectedResults) {
  const bytes = [(code << 4) | 4, 0x00, 0x3c, 0x00, 0x3c, 0x05, 0x78, 0x02, 0xee, 0x02, 0x58];
  const decoded = decodeSettings(bytes);
  assert.equal(decoded.last_downlink_result, label);
  assert.equal(decoded.last_downlink_result_code, code);
  assert.equal(decoded.last_downlink_port, 4);
}
const clampedPort = decodeSettings([0x5f, 0x00, 0x0f, 0x00, 0x0f, 0x05, 0x78, 0x02, 0xee, 0x02, 0x58]);
assert.equal(clampedPort.last_downlink_result, "unknown_port");
assert.equal(clampedPort.last_downlink_result_code, 5);
assert.equal(clampedPort.last_downlink_port, 15);

// Wrong length on port 7 returns an error.
for (const bad of [[], conflictReport.slice(0, 10), [...conflictReport, 0]]) {
  assert.equal(decoder.decodeUplink({ fPort: 7, bytes: bad }).errors.length, 1);
}
console.log("decoder tests passed");
