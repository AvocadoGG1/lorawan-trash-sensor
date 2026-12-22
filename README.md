<a id="readme-top"></a>

<div align="center">

# LoRaWAN Trash Sensor

**A battery-powered sensor that reports how full a trash bin is.**

[![Sensor CI][ci-badge]][ci-url]

[Getting started](#getting-started) · [How it works](#how-it-works) · [Docs](#docs) · [Report a bug](https://github.com/AvocadoGG1/lorawan-trash-sensor/issues/new)

</div>

![The rev A sensor: case drawing, board layout and firmware feed an exploded assembly, which becomes the finished device on its pole](docs/overview/overview.png)

*Drawn from the design files, not a photo. The probe's shape, the pole, the hose clamps and the battery pack are stand-ins.*

> [!WARNING]
> The current designs haven't been built yet. The firmware compiles and its logic passes tests on a PC, but it hasn't run on a board. Read [what isn't verified](docs/rev-a-board.md#not-yet-verified) before ordering parts.

<details>
<summary>Table of contents</summary>

1. [About the project](#about-the-project)
2. [Built with](#built-with)
3. [Versions](#versions)
4. [How it works](#how-it-works)
5. [Getting started](#getting-started)
6. [Run the tests](#run-the-tests)
7. [Docs](#docs)
8. [Contributing](#contributing)
9. [License](#license)
10. [Contact](#contact)
11. [Acknowledgments](#acknowledgments)

</details>

## About the project

The sensor is for the shared trash containers at an apartment complex. It hangs from a pole or wall above the bins, looks down, and measures the distance to the trash with an ultrasonic sensor.

- **Nothing touches the bin:** the waste hauler doesn't allow anything inside or attached to its containers, so the sensor mounts outside them
- **Knows when the lid is closed:** it reports "lid closed" instead of mistaking the lid for trash
- **Made to run on a battery:** it sends a reading every 15 minutes and sleeps in between
- **Reports more when it matters:** every 5 minutes once a bin is 80% full
- **Adjustable over the air:** change the report interval and bin depths without taking it down

A rev A sensor costs roughly $95 in parts. Most of those prices are estimates, so see the [cost breakdown](docs/rev-a-board.md#cost).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Built with

[![Arduino][arduino-badge]][arduino-url]
[![C++][cpp-badge]][cpp-url]
[![Python][python-badge]][python-url]
[![KiCad][kicad-badge]][kicad-url]
[![OpenSCAD][openscad-badge]][openscad-url]
[![The Things Network][ttn-badge]][ttn-url]
[![MQTT][mqtt-badge]][mqtt-url]
[![SQLite][sqlite-badge]][sqlite-url]

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Versions

| Version | What it is | Status |
| --- | --- | --- |
| [Custom board (Rev A)](docs/rev-a-board.md) | A custom board around a RAK3172 radio, in a printed case | Designed, not ordered |
| [Kit prototype](firmware/TrashSensorHeltec/README.md) | A Heltec CubeCell AB02S with an HC-SR04 sensor | Compiles, not run on hardware |
| [CubeCell prototype](docs/cubecell-prototype.md) | A rebuild of the original sensor that sat under a bin lid | Earlier version; the original's distance sensor was tested |
| [Local display](local-display/README.md) | Shows the fill level on its own screen, with no radio | Compiles, not run on hardware |

The first three send the same 8-byte message, so one decoder and one listener work with all of them.

![Animation: the board and battery drop into the box, the antenna and probe go on, the lid and mount follow, and the unit ends up on a pole](docs/overview/assembly.gif)

*How the rev A parts stack together. There is also a [22-second video](docs/overview/promo.mp4).*

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## How it works

```mermaid
flowchart TD
    A["Sensor measures the distance"] --> B["Firmware works out the fill level"]
    B -->|LoRaWAN| C["Gateway and network server"]
    C -->|MQTT| D["Python listener"]
    D --> E[("SQLite history")]
    D --> F["Alerts: full, low battery, missed reports"]
```

The sensor needs to know three distances: to the closed lid, to the bottom of the empty bin, and to the point where the bin counts as full. You [set them after mounting it](docs/rev-a-board.md#setting-it-up-on-site) by sending downlinks. [`server/downlink.py`](server/downlink.py) turns each distance into the port, hex and base64 to paste into the network console, for example `python server/downlink.py empty 900`.

**Known problem:** a bin heaped exactly to lid height is misread as closed. [Closed lid or full to the lid?](docs/lid-vs-full.md) compares fixes and has a server-side prototype.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Getting started

You can try the listener with a sample message. It needs Python 3.12 or later, but no sensor.

1. Get the code:
   ```sh
   git clone https://github.com/AvocadoGG1/lorawan-trash-sensor.git
   cd lorawan-trash-sensor
   ```
2. Replay the sample:
   ```sh
   python server/ttn_listener.py --source chirpstack --replay tests/fixtures/chirpstack.json
   ```

The same command replays `tests/fixtures/ttn.json` with `--source ttn` and `tests/fixtures/helium.json` with `--source helium`. To connect it to a live network (The Things Network by default, ChirpStack, or Helium), set the MQTT host, topic and credentials as described in [Seeing the data](docs/data-listener.md). Add `--db` to save readings and print fill, battery and missed-report alerts.

**To build a sensor,** start with the [kit prototype guide](firmware/TrashSensorHeltec/README.md). It uses ready-made parts. You also need a LoRaWAN gateway in range, so see [network setup](docs/network-setup.md).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Run the tests

You need Node, Python and a C++ compiler. Run these from the repository root:

```sh
node tests/decoder.test.js
g++ -std=c++11 -Wall -Wextra -Werror tests/measurement_test.cpp -o measurement_test
./measurement_test
g++ -std=c++11 -Wall -Wextra -Werror tests/hcsr04_test.cpp -o hcsr04_test
./hcsr04_test
g++ -std=c++11 -Wall -Wextra -Werror tests/link_battery_test.cpp -o link_battery_test
./link_battery_test
g++ -std=c++11 -Wall -Wextra -Werror local-display/tests/local_sensor_test.cpp -o local_sensor_test
./local_sensor_test
g++ -std=c++11 -Wall -Wextra -Werror local-display/tests/device_logic_test.cpp -o device_logic_test
./device_logic_test
python -m pip install matplotlib
python -m unittest discover -s tests
python tools/check_fab.py
```

GitHub Actions runs the same tests and compiles the rev A and kit firmware.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Docs

| Guide | What's in it |
| --- | --- |
| [Custom board (Rev A)](docs/rev-a-board.md) | Parts, cost, wiring, flashing, on-site setup and what isn't verified |
| [Kit prototype](firmware/TrashSensorHeltec/README.md) | Wiring, flashing and setup for the kit version |
| [CubeCell prototype](docs/cubecell-prototype.md) | What was in the original sensor and how to rebuild it |
| [Enclosure](docs/enclosure.md) | Printing, hardware and assembly for the cases |
| [Network setup](docs/network-setup.md) | Connecting a gateway and sensor to The Things Stack |
| [Uplink and downlinks](docs/payloads.md) | The message format and remote settings |
| [Seeing the data](docs/data-listener.md) | Running the listener, saving history and alerts |
| [Pilot review](docs/pilot-review.md) | Open problems and test checklists |
| [Closed lid or full](docs/lid-vs-full.md) | Telling a closed lid from trash at lid height: options, recommendation, bench tests |
| [Test procedures](docs/test-procedures/README.md) | Step-by-step runbooks and results tables for the hardware tests |
| [Handoff notes](HANDOFF.md) | Design decisions and how the board files are generated |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contributing

A review of the rev A board would help most. A script placed and routed it, and nobody has reviewed the layout yet. Start with the [schematic](hardware/fab/trash-sensor-node-revA-schematic.pdf) and the [pilot review](docs/pilot-review.md).

To change something:

1. Create a branch: `git checkout -b feature/your-change`
2. Commit your change: `git commit -m "Describe your change"`
3. Push it: `git push origin feature/your-change`
4. Open a pull request into `main`

To change the board, edit `hardware/gen/design.py`, never the KiCad files. They are generated from it.

By opening a pull request, you agree to license your contribution under the [project's licenses](LICENSE.md).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## License

| Part | License |
| --- | --- |
| Code | [MIT](LICENSES/MIT.txt) |
| Board and enclosure designs | [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) |
| Docs, pictures and videos | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |

The RecyKOOL name and bee artwork, the photos of the original sensor and the KiCad library parts are not covered by these. [LICENSE.md](LICENSE.md) says which license applies to each file and lists the exceptions.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contact

Andrew Garcia Leopold - [@AvocadoGG1](https://github.com/AvocadoGG1) - [andrewleopold.com](https://andrewleopold.com)

Project link: [github.com/AvocadoGG1/lorawan-trash-sensor](https://github.com/AvocadoGG1/lorawan-trash-sensor)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Acknowledgments

- [Best-README-Template](https://github.com/othneildrew/Best-README-Template)
- [Shields.io](https://shields.io)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- Badge images and links -->
[ci-badge]: https://github.com/AvocadoGG1/lorawan-trash-sensor/actions/workflows/sensor-ci.yml/badge.svg?branch=main
[ci-url]: https://github.com/AvocadoGG1/lorawan-trash-sensor/actions/workflows/sensor-ci.yml
[arduino-badge]: https://img.shields.io/badge/Arduino-00878F?style=for-the-badge&logo=arduino&logoColor=white
[arduino-url]: https://www.arduino.cc
[cpp-badge]: https://img.shields.io/badge/C++-00599C?style=for-the-badge&logo=cplusplus&logoColor=white
[cpp-url]: https://isocpp.org
[python-badge]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org
[kicad-badge]: https://img.shields.io/badge/KiCad-314CB0?style=for-the-badge&logo=kicad&logoColor=white
[kicad-url]: https://www.kicad.org
[openscad-badge]: https://img.shields.io/badge/OpenSCAD-F9D72C?style=for-the-badge&logo=openscad&logoColor=black
[openscad-url]: https://openscad.org
[ttn-badge]: https://img.shields.io/badge/The_Things_Network-0D83D0?style=for-the-badge&logo=thethingsnetwork&logoColor=white
[ttn-url]: https://www.thethingsnetwork.org
[mqtt-badge]: https://img.shields.io/badge/MQTT-660066?style=for-the-badge&logo=mqtt&logoColor=white
[mqtt-url]: https://mqtt.org
[sqlite-badge]: https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white
[sqlite-url]: https://sqlite.org
