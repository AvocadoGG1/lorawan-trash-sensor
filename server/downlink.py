"""Build Rev A and kit calibration payloads without connecting to a network."""

import argparse
import base64


# Keep these bounds aligned with measurement.h in the firmware.
MIN_INTERVAL_MIN = 5
MAX_INTERVAL_MIN = 1440
SENSOR_MIN_MM = 30
SENSOR_MAX_MM = 4500

SETTINGS = {
    "interval": (3, MIN_INTERVAL_MIN, MAX_INTERVAL_MIN),
    "empty": (4, SENSOR_MIN_MM + 1, SENSOR_MAX_MM),
    "lid": (5, SENSOR_MIN_MM, SENSOR_MAX_MM - 1),
    "full": (6, SENSOR_MIN_MM, SENSOR_MAX_MM - 1),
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


def encode_depths(empty, full):
    _, empty_bytes = encode("empty", empty)
    _, full_bytes = encode("full", full)
    if full_bytes >= empty_bytes:
        raise ValueError("full distance must be smaller than empty distance")
    return 4, empty_bytes + full_bytes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setting", choices=(*SETTINGS, "depths"))
    parser.add_argument(
        "values",
        nargs="+",
        help="minutes for interval, mm for distances ('off' for lid), or empty then full for depths",
    )
    parser.add_argument("--empty", help="current or intended empty distance when setting full or lid")
    parser.add_argument("--full", help="current or intended full distance when setting empty")
    parser.add_argument("--lid", help="current or intended lid distance when setting empty or depths")
    args = parser.parse_args(argv)
    try:
        if args.setting == "depths":
            if len(args.values) != 2:
                raise ValueError("depths needs two values: empty and full")
            port, payload = encode_depths(args.values[0], args.values[1])
            empty_bytes = payload[:2]
        else:
            if len(args.values) != 1:
                raise ValueError(f"{args.setting} takes one value")
            port, payload = encode(args.setting, args.values[0])
            empty_bytes = payload if args.setting == "empty" else None
        if args.empty is not None and args.setting not in ("full", "lid"):
            raise ValueError("--empty is only used with full or lid")
        if args.full is not None and args.setting != "empty":
            raise ValueError("--full is only used with empty")
        if args.lid is not None and args.setting not in ("empty", "depths"):
            raise ValueError("--lid is only used with empty or depths")
        if args.empty is not None:
            other_empty = encode("empty", args.empty)[1]
            if args.setting == "full" and payload >= other_empty:
                raise ValueError("full distance must be smaller than empty distance")
            if args.setting == "lid" and payload != b"\x00\x00" and payload >= other_empty:
                raise ValueError("lid distance must be smaller than empty distance")
        if args.full is not None and payload <= encode("full", args.full)[1]:
            raise ValueError("full distance must be smaller than empty distance")
        if args.lid is not None:
            other_lid = encode("lid", args.lid)[1]
            if other_lid != b"\x00\x00" and other_lid >= empty_bytes:
                raise ValueError("lid distance must be smaller than empty distance")
    except ValueError as error:
        parser.error(str(error))
    print(f"Port {port}\nHex {payload.hex(' ').upper()}\nBase64 {base64.b64encode(payload).decode()}")


if __name__ == "__main__":
    main()
