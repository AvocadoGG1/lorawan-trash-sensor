# Verification and limits

## Current local-display implementation

Scope updated by the user: functional similarity, local display only. The new [build guide](LOCAL_BUILD_GUIDE.md) no longer requires original firmware, network configuration or exact case geometry.

- `firmware/LocalFillSensor` compiles against CubeCell 1.5.0 / AB02: **76,048 bytes (58%)** of reported program space.
- Host tests execute the same headers used in the sketch. PASS, sensor logic: pulse limits, too-close detection, bounded waits, 32-bit wrap, backward/spiking/stuck clock, median filtering, calibration limits, fill clamping, alert hysteresis and hold. PASS, device logic: button debounce and short/long press, sleep schedule, calibration flow with cancel and timeout, and blank, corrupt or partly written flash records.
- Lid mesh checks confirm the display window and USER-button slot are open through the lid (`model/mesh_validation.json`). Their positions are estimates; no fit has been tested.
- Run the host tests with `sh tests/run_local_tests.sh` (g++ or `CXX=clang++`, the same `-std=c++11 -Wall -Wextra -Werror` flags CI uses; works on Linux, macOS and MSYS2) or `tests/run_local_tests.cmd` with existing Microsoft C++ Build Tools, then compile with `arduino-cli compile --fqbn CubeCell:CubeCell:CubeCell-BoardPlus --build-path build/LocalFillSensor firmware/LocalFillSensor`. CI (`.github/workflows/sensor-ci.yml`) runs both host tests and compiles `LocalFillSensor` and `PhotoReference` for `CubeCell:CubeCell:CubeCell-BoardPlus` with core 1.5.0 on every push.
- Runtime display, battery behavior, voltage levels, real clock timing and acoustic accuracy still require the physical acceptance checks in the guide. Host simulation does not establish physical performance or battery life.
- New design choices: Vext-powered boost, AHCT trigger buffer, Echo divider, deep sleep with Vext off between ten-minute readings, screen on demand, and button calibration stored in flash. Radio is unused. Sleep current, button wake, flash storage and battery life have not been measured or tested on a board.

## Earlier original-recovery work

The following records the earlier, stricter request. Its original-recovery limitations do not block the functionally similar local-display deliverable above.

Date: 2026-09-27. Physical access: none; only six supplied photos. The user confirmed a preference for original-design recovery and that only the photos are available.

## Completed checks

| Check | Result | What this establishes |
|---|---|---|
| Review six evidence photos and earlier notes | Components identified; external netlist incomplete | Visual evidence only |
| Official AB02 datasheet, pin map, schematic and resource directory | Located and reviewed | Board documentation exists; does not prove unseen wiring |
| Installed CubeCell core | 1.5.0 | Reproducible compile target |
| Arduino CLI | 1.5.1 | Local build tool version |
| Reference sketch compile | PASS; 50,668 bytes, reported 38% of 131,072-byte flash | Target compilation and link succeed |
| ASR650x upload artifact | Nonempty `.cyacd`, 88,550 bytes, generated in explicit build path | Required upload-file format is produced; upload itself not tested |
| USB device inventory | `arduino-cli board list`: no boards found | No hardware test was possible |
| STL topology / bounds | See `model/mesh_validation.json` | Mesh checks only; no fit proof |

Compile command from repository root:

```powershell
arduino-cli compile --fqbn CubeCell:CubeCell:CubeCell-BoardPlus --build-path build/PhotoReference firmware/PhotoReference
```

The initial sketch used `static_assert`, unsupported by this package's default C++ dialect. It was replaced with compile-time array-size checks; the subsequent compile passed. No installed board-package files were edited. No firmware was uploaded.

The first compile exported only ELF/HEX/MAP via `--output-dir`. The guide was corrected to use `--build-path`, then rebuilt successfully and checked for the `.cyacd` file. The default region in that filename is unrelated to recovery of the original radio settings.

Installed vendor source inspected under `%LOCALAPPDATA%/Arduino15/packages/CubeCell/hardware/CubeCell/1.5.0/`:

- `variants/CubeCell-BoardPlus/pins_arduino.h`: GPIO5 = P3_4; GPIO6 = P3_6; Vext = P3_2; display reset GPIO10 = P7_2.
- `libraries/DISPLAY/examples/OLED/OnBoardOLED_AB02(SH1107_I2C)/SimpleDemo/SimpleDemo.ino`: SH1107 display initialization and Vext usage.
- `cores/asr650x/WMath.cpp`: `pulseIn()` configures a pull-down/up mode and lacks a timeout on its final wait. The new sketch instead keeps the pin in input mode and bounds all three wait phases.
- `platform.txt`: ASR650x upload uses CubeCellflash and `.cyacd`; no verified readback recipe was established.

## Not verified

- Reference firmware has not run on a physical board; timing, display, logic voltage compatibility and readings require bench tests.
- A public report of non-monotonic `micros()` readings adds a timing-validation requirement; it is not yet reproduced or resolved for this board/core. See `recovery/SOURCE_SEARCH.md`.
- No original binary, source, serial logs, gateway records or RF captures were supplied.
- No original Trig/Echo GPIOs or battery/boost routing are confirmed.
- No battery charging, current, converter voltage, range, packet, environmental or physical-fit test has been performed.
- The old enclosure draft's screw closure and dimensions do not duplicate the photographed case exactly.
- Original backend compatibility and exact reproduction cannot be claimed.

## Work ledger

1. Inspected the existing project and photos; established the user's goal of closest original recovery.
2. Located manufacturer schematic/CAD references and checked the installed AB02 framework; found the appropriate display driver and a timing-helper limitation.
3. Wrote the reconstruction guide and blank measurement worksheet, keeping inferred wiring distinct from the explicit bench substitute.
4. Compiled the new measurement sketch, repaired the dialect mismatch, and verified the final target build.
5. Rechecked existing meshes, checked local Markdown links, hashed the photos, and packaged the files.
6. On the user's request to continue, searched for a public original design. Inspected a related repository at a recorded revision; its AB01 target and configuration inconsistencies do not support adopting it as this device's original code. Added candidate comparisons and an additional timer-accuracy validation gate.

**Historical blocking condition for exact recovery:** only photographs are available. Original netlist, firmware/protocol and measured case recovery require additional evidence. Exact original recovery remains incomplete; the user subsequently accepted functional similarity and selected local display only.

## Completion audit for the accepted scope

| Requirement | Delivered evidence |
|---|---|
| Identify the photographed sensor's main components | `REVERSE_ENGINEERING.md`, original photos and evidence manifest |
| Provide a functionally similar local-display design | `LOCAL_BUILD_GUIDE.md`: parts, power circuit, complete signal wiring and enclosure guidance |
| Supply firmware and reproducible setup | `firmware/LocalFillSensor`, pinned board package and compile/upload commands in the guide; successful target compile recorded above |
| Explain calibration and operation step by step | Guide covers empty/full calibration, displayed distance and fill, alert behavior and troubleshooting |
| Check measurement and fill logic | Passing host tests use the firmware's actual `SensorLogic.h`; hardware acceptance procedure is supplied separately |
| Deliver a coherent recreation package | `recreation_package.zip`, generated with Markdown-link checks, photo hashes and ZIP CRC verification |

The design, firmware and step-by-step instructions satisfy the revised deliverable. No physical prototype has been assembled or tested here. The guide's electrical, acoustic, battery and enclosure acceptance checks must be performed on the user's build before treating its performance as verified.
