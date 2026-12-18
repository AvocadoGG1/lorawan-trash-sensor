"""Build Rev A calibration payloads without connecting to a network."""

import argparse
import base64


# Keep these bounds aligned with onDownlink() in the Rev A sketch.
SETTINGS = {
    "interval": (3, 1, 1440),
    "empty": (4, 31, 4999),
    "lid": (5, 30, 4500),
    "full": (6, 30, 4998),
}


def encode(setting, value):
    port, minimum, maximum = SETTINGS[setting]
    try:
        number = 0 if setting == "lid" and value == "off" else int(value)
    except ValueError:
        raise ValueError(f"{setting} needs a whole number, got {value!r}") from None
    if not (minimum <= number <= maximum or (setting == "lid" and number == 0)):
        raise ValueError(f"{setting} must be {minimum}–{maximum}")
    return port, number.to_bytes(2, "big")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setting", choices=SETTINGS)
    parser.add_argument("value", help="minutes for interval, mm for distances, or 'off' for lid")
    parser.add_argument("--empty", help="current or intended empty distance when setting full")
    parser.add_argument("--full", help="current or intended full distance when setting empty")
    args = parser.parse_args(argv)
    try:
        port, payload = encode(args.setting, args.value)
        if args.empty is not None and args.setting != "full":
            raise ValueError("--empty is only used with full")
        if args.full is not None and args.setting != "empty":
            raise ValueError("--full is only used with empty")
        if args.empty is not None and payload >= encode("empty", args.empty)[1]:
            raise ValueError("full distance must be smaller than empty distance")
        if args.full is not None and payload <= encode("full", args.full)[1]:
            raise ValueError("full distance must be smaller than empty distance")
    except ValueError as error:
        parser.error(str(error))
    print(f"Port {port}\nHex {payload.hex(' ').upper()}\nBase64 {base64.b64encode(payload).decode()}")


if __name__ == "__main__":
    main()
