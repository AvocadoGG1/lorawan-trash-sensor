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
