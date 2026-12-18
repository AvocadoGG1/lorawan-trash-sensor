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
console.log("decoder tests passed");
