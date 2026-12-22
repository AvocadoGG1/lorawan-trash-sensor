# License

Copyright (c) 2026 Andrew Garcia Leopold and contributors

This project uses three licenses, depending on the kind of file. Material listed under [Third-party and excluded material](#third-party-and-excluded-material) keeps its own terms.

| What | License | Files |
| --- | --- | --- |
| Code | [MIT](LICENSES/MIT.txt) | Firmware, server, tests, tools, CI, the board generator in `hardware/gen/`, and every script and web page elsewhere in the repo (such as `.py`, `.c`, `.cpp`, `.h`, `.ino`, `.js`, `.html`, `.sh`, `.cmd`) |
| Hardware designs | [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) | `hardware/kicad/`, `hardware/fab/`, `enclosure/`, `local-display/model/`, and every `.scad` file, except scripts and documentation |
| Documentation and media | [CC-BY-4.0](LICENSES/CC-BY-4.0.txt) | `README.md`, `HANDOFF.md`, `docs/`, all other Markdown files, and pictures and videos, except scripts and `.scad` files |

A file's type decides first, then its folder. For example, `enclosure/v3/export.py` is code, so it is MIT. Anything not covered by a row above, such as test data and configuration files, is MIT.

The hardware design source is at <https://github.com/AvocadoGG1/lorawan-trash-sensor>. For the documentation, credit "LoRaWAN Trash Sensor by Andrew Garcia Leopold and contributors", link to that address and to the license, and say if you changed anything.

The designs have not been built or tested yet. All three licenses provide the work without warranty.

## Contributions

By opening a pull request, you agree to license your contribution under the license that applies to the files you change.

## Third-party and excluded material

### RecyKOOL name and bee artwork: not licensed

The RecyKOOL name, logo and bee are not covered by the licenses above, and no permission to reuse them is given here. This applies to `enclosure/v2/art/bee_lines.svg` and `bee_silhouette.svg`, and to the bee and name wherever they appear, including the v2 and v3 enclosure models, their exported STL and 3MF files, and the pictures and videos.

To make a version without them, set `bee = false` and `side_text = ""` in the enclosure's `.scad` file and export it again.

### Photos of the original sensor: not licensed

The photos in `local-display/recovery/photos/` are kept as evidence for the reconstruction. They are not covered by the licenses above.

### KiCad libraries: CC-BY-SA-4.0 with the KiCad exception

The footprint in `hardware/kicad/trashsense.pretty/` is a modified copy from the [KiCad footprint library](https://gitlab.com/kicad/libraries/kicad-footprints), by the KiCad library contributors. It stays under [CC-BY-SA-4.0](LICENSES/CC-BY-SA-4.0.txt) with this exception:

> To the extent that the creation of electronic designs that use 'Licensed Material' can be considered to be 'Adapted Material', then the copyright holder waives article 3 of the license with respect to these designs and any generated files which use data provided as part of the 'Licensed Material'.

The board and schematic also contain symbols, footprints and 3D models from the KiCad libraries. The exception lets the design and its generated files use this project's license. See [KiCad's library license](https://www.kicad.org/libraries/license/).

### Other

- **README layout:** based on [Best-README-Template](https://github.com/othneildrew/Best-README-Template), released under the Unlicense.
- **Product names and logos:** names, logos and trademarks of other companies, including those visible in photos and badges, belong to their owners.
- **Tools and libraries:** the dependencies the code uses (such as the RAK and Heltec board packages, KiCad's `pcbnew`, Blender's `bpy`, PyMuPDF and potracer) are not included in this repo and have their own licenses. Check those before distributing compiled firmware or a bundled tool.
