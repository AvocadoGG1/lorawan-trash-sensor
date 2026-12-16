# Search for the original project

Research date: 2026-09-27. This continues the original-design recovery effort using public project documentation. No public project has been verified as the source of the photographed unit.

## Closest source-code lead: jfehre/IoT-LoRa-Ultrasonic

Repository: [IoT-LoRa-Ultrasonic](https://github.com/jfehre/IoT-LoRa-Ultrasonic).
Inspected revision: `3d7782e1594c9fd59ed78cfb4d49e2884f56eb69`.

The project supports ultrasonic measurements using CubeCell and sends data through The Things Network to OpenSenseMap. That makes it a useful provenance lead, but the shared function alone does not connect it to these photographs.

| Evidence inspected | Finding | Consequence for reconstruction |
|---|---|---|
| [CubeCell README at inspected revision](https://github.com/jfehre/IoT-LoRa-Ultrasonic/blob/3d7782e1594c9fd59ed78cfb4d49e2884f56eb69/Heltec-CubeCell-Ultrasonic/README.md) | Explicitly targets AB01, with Trig GPIO5 and Echo GPIO4 | Different board from the pictured AB02; these pins are not evidence of our wiring |
| [CubeCell sketch](https://github.com/jfehre/IoT-LoRa-Ultrasonic/blob/3d7782e1594c9fd59ed78cfb4d49e2884f56eb69/Heltec-CubeCell-Ultrasonic/Heltec-CubeCell-Ultrasonic.ino) | Encodes distance using Cayenne LPP luminosity channel 1, on application port 2 | A distinctive fingerprint to compare if original logs ever become available; not our recovered payload |
| [Configuration template](https://github.com/jfehre/IoT-LoRa-Ultrasonic/blob/3d7782e1594c9fd59ed78cfb4d49e2884f56eb69/Heltec-CubeCell-Ultrasonic/config.h.template) | Still contains TTGO/LMIC definitions and numeric Trig/Echo 13/12, inconsistent with the CubeCell README | Do not copy this template into an AB02 build as a verified configuration |
| CubeCell folder and image inventory | Sketch, README, configuration template, board pinout and IDE-settings screenshots | No matching enclosure or assembled-device photograph found in that folder |

**Assessment:** related implementation, unverified provenance. It could inspire a replacement, but importing it would not recover this device's original firmware. No code from this repository was copied into our reference sketch.

## Related AB02 + boost design: Digital Concepts 10068-BHCP

The creator documents an [AB02 carrier board with boost-converter provisions](https://www.digitalconcepts.net.au/arduino/?op=10068-BHCP). Its custom carrier PCB, expansion connectors and optional subsystems differ from the compact, individually wired modules visible in our photos.

**Assessment:** useful architectural comparison; not a demonstrated match. In particular, that project's configurable VDD/Vext supply cannot establish which rail powers the photographed converter.

## Other search leads

- [CubeCell AB01 / HC-SR04 issue #298](https://github.com/HelTecAutomation/CubeCell-Arduino/issues/298) asks for implementation help. The inspected issue page supplies neither a matching case nor an original program.
- [Cases for HTCC-AB02, Thingiverse 7205408](https://www.thingiverse.com/thing:7205408) appeared in search results, but the primary page did not expose inspectable model content through the web reader. Its geometry is **unverified**, not rejected or adopted as the original.

Queries included combinations of `CubeCell`, `HTCC-AB02`, `HC-SR04`, `MT3608`, `trash`, `garbage`, `smart bin`, `ultrasonic`, `case`, `enclosure`, and `github`. Search indexing is incomplete: failure to find a match does not prove the design is private or unpublished.

## Additional test concern discovered

[Vendor issue #287](https://github.com/HelTecAutomation/CubeCell-Arduino/issues/287) reports occasional backward `micros()` readings. This is a user report, not a confirmed diagnosis of this unit or the installed core version. Our bench reference uses `micros()` and has not run on a physical board. Its bounded waits avoid the previously identified unbounded Echo wait, but do not prove timer accuracy.

Before trusting ranging, hold a target fixed for an extended capture, record invalid readings and distance outliers, and compare Echo width on an independent instrument. Include millisecond-boundary crossings and long-running operation. An actual timer regression could produce rejected readings or distance error. Do not treat successful compilation as proof that this concern is resolved.

## Next evidence with the highest value

A seller/product link, maker name, school/company, or original photo-post URL could sharply narrow the provenance search. To confirm a candidate, look for the same AB02 board, HC-SR04, converter placement, MakerFocus cell, RF bulkhead, cover retention and port arrangement. Then compare documented wiring and firmware behavior. Matching generic components or a LoRa logo alone is insufficient.

Current conclusion: no new original GPIO assignment, firmware, RF setting or exact enclosure dimension is justified by these leads. The original-design gaps remain open; the evidence now rules out treating the closest discovered code as a drop-in recovered source.
