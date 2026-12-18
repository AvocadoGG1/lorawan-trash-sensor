# Hardware test procedures

[Back to the README](../../README.md)

One runbook per open hardware issue. Each has an equipment list, numbered steps, pass/fail criteria and a results table to copy into the issue. The [pilot review](../pilot-review.md) has the background and the reasoning behind the criteria; the runbooks do not repeat it.

| Issue | Runbook | Can start now? | Waits for |
|---|---|---|---|
| [#7 Probe wiring and temperature compensation][7] | [probe-temperature.md](probe-temperature.md) | Yes: probe, USB-serial adapter, thermometer | Nothing |
| [#1 Enclosure fit check][1] | [enclosure-fit.md](enclosure-fit.md) | Yes: printer, probe, board mock-up | Nothing (repeat board checks on a real board after #4) |
| [#13 Enclosure spray test][13] | [spray-test.md](spray-test.md) | Yes: printed box, gland, SMA or plug | A printed box from #1 |
| [#14 Enclosure temperature in sun][14] | [sun-temperature.md](sun-temperature.md) | Yes: printed box, two loggers, a warm day | A printed box from #1 |
| [#3 Pilot location and LoRaWAN coverage][3] | [site-and-coverage.md](site-and-coverage.md) | Yes: site visit, any compatible LoRaWAN device | Property permission for anything installed |
| [#4 Order a Rev A batch][4] | [prototype-order.md](prototype-order.md) | File checks yes, ordering no | Review sign-off in [#2][2], owner approval |
| [#5 Bench bring-up][5] | [bench-bring-up.md](bench-bring-up.md) | No | Boards from #4 |
| [#6 One-sensor field pilot][6] | [field-pilot.md](field-pilot.md) | No | #1, #3, #5 and permission to install |

## Tools in this repository

| Tool | Used in | What it does |
|---|---|---|
| [`tools/a02_capture.py`](../../tools/a02_capture.py) | #7 | Logs A02YYUW frames from a USB-serial adapter to CSV. Needs `python -m pip install pyserial`. |
| [`firmware/BenchTestRAK3172/`](../../firmware/BenchTestRAK3172/BenchTestRAK3172.ino) | #5, #7, #14 | Serial logging sketch for the rev A board: probe frames with raw and temperature-corrected distance, or a temperature and battery log. No LoRaWAN. The production firmware is not changed. |
| [`tools/bench_log.py`](../../tools/bench_log.py) | #5, #6, #7, #14 | Turns those logs into summaries: `frames` (probe capture), `tempcomp` (is temperature correction needed), `temp` (peak, minutes above 50 °C, inside-minus-air gap, `--plot` chart), `pilot` (uplinks received and missed from the listener database). |
| [`tools/check_fab.py`](../../tools/check_fab.py) | #4 | Checks that the Gerber zip, placement file and BOM in `hardware/fab/` agree. |
| [`server/downlink.py`](../../server/downlink.py) | #3, #5, #6 | Builds the calibration downlinks. |
| [`server/ttn_listener.py`](../../server/ttn_listener.py) | #3, #5, #6 | Receives uplinks and saves them with `--db`. See [Seeing the data](../data-listener.md). |

Run `python tools/bench_log.py <command> --help` for the options.

## Recording results

- Put a header on every result: date, tester, repository commit (`git rev-parse --short HEAD`), board revision and serial number if any, firmware and tool versions.
- Paste the filled table into the issue as a comment, with photos and raw logs attached. Keep LoRaWAN keys, broker passwords, the site address and contact details out of the issue and the repository.
- Mark each row **pass**, **fail** or **blocked**, and say why for anything other than pass.
- Criteria marked *proposed* come from the pilot review or this folder, not from a datasheet. If the team changes one, note the new value in the issue.
- Comment with "Refs #N" in commits and pull requests. None of these issues can close until the hardware result is in.

[1]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/1
[2]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/2
[3]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/3
[4]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/4
[5]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/5
[6]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/6
[7]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/7
[13]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/13
[14]: https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/14
