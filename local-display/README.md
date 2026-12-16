# Bin-fill sensor: local display build

Start with **[the local-display build guide](LOCAL_BUILD_GUIDE.md)**.

Current scope: a functionally similar, battery-powered sensor with a local screen. Exact original recovery and radio connectivity are not required for this version. The guide gives explicit power and signal wiring, firmware upload, calibration and enclosure instructions. Target compilation and host logic tests pass; physical hardware testing remains to be performed.

- [LocalFillSensor firmware](firmware/LocalFillSensor/LocalFillSensor.ino)
- [Calibration settings](firmware/LocalFillSensor/Config.h)
- [Shared logic tests](tests/local_sensor_test.cpp)

Earlier photo investigation is retained for reference:

- [Photo evidence and component identification](REVERSE_ENGINEERING.md)
- [Public-source search and candidate comparison](recovery/SOURCE_SEARCH.md)
- [Original-device measurement worksheet](recovery/MEASUREMENT_SHEET.md)
- [Evidence file hashes](recovery/EVIDENCE_MANIFEST.json)
- [New bench-reference sketch](firmware/PhotoReference/PhotoReference.ino), compiled for AB02; not original firmware
- [Enclosure draft and optional USB-C conversion](model/README.md)
- [Validation results and remaining gaps](VALIDATION.md)
- [Earlier exact-recovery guide](RECREATE_GUIDE.md)

`recreation_package.zip` contains the guide, source, worksheet, evidence photos and existing enclosure files. It excludes compiled firmware and external board libraries. Run `python tools/package_reconstruction.py` to regenerate it and the photo manifest.
