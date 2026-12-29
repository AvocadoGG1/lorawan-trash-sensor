"""Capture A02YYUW probe frames straight from a USB-serial adapter (issue #7).

Wire the probe to a 3.3 V USB-serial adapter: probe TX to adapter RX, probe
GND to adapter GND, probe power to 3.3 V. Leave the probe's RX wire
unconnected or tied to the adapter's TX (which idles high): either selects
the probe's processed output, which is what the rev A firmware reads.

  python tools/a02_capture.py COM5 --seconds 30 --out capture.csv
  python tools/bench_log.py frames capture.csv

The CSV has the same columns as firmware/BenchTestRAK3172 in probe mode, so
bench_log.py reads either. board_c and comp_mm stay empty here: note the air
temperature from a thermometer instead.

Needs pyserial (python -m pip install pyserial). Bytes that do not form a
frame are counted and reported, not written.
"""

import argparse
import sys
import time

HEADER = "ms,raw_hex,checksum_ok,dist_mm,board_c,comp_mm"


def checksum_ok(frame):
    return (frame[0] + frame[1] + frame[2]) & 0xFF == frame[3]


class FrameSplitter:
    """Split a byte stream into 4-byte frames that start with 0xFF.
    Frames are returned whether or not the checksum matches, so a capture
    shows bad frames too. After a bad one the search restarts at the next 0xFF
    inside it, because that may be the real start of a frame. Bytes outside a
    frame are counted in .skipped."""

    def __init__(self):
        self.buffer = bytearray()
        self.skipped = 0

    def feed(self, data):
        frames = []
        for byte in data:
            if not self.buffer and byte != 0xFF:
                self.skipped += 1
                continue
            if len(self.buffer) == 1 and byte == 0xFF:
                # A high byte of 0xFF would be over 65 m, so the first 0xFF was
                # the end of another frame and this one may be the start.
                self.skipped += 1
                continue
            self.buffer.append(byte)
            if len(self.buffer) == 4:
                frames.append(bytes(self.buffer))
                restart = -1 if checksum_ok(self.buffer) else self.buffer.find(0xFF, 1)
                del self.buffer[:restart if restart > 0 else 4]
        return frames


def frame_row(ms, frame):
    distance = (frame[1] << 8) | frame[2]
    return f"{ms},{frame.hex(' ').upper()},{int(checksum_ok(frame))},{distance},,"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("port", help="serial port, e.g. COM5 or /dev/ttyUSB0")
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--out", help="CSV file (default: print only)")
    args = parser.parse_args(argv)

    try:
        import serial
    except ImportError:
        print("error: needs pyserial: python -m pip install pyserial", file=sys.stderr)
        return 2

    splitter = FrameSplitter()
    out = None
    count = 0
    try:
        with serial.Serial(args.port, args.baud, timeout=0.2) as port:
            if args.out:
                out = open(args.out, "w", encoding="utf-8", newline="\n")
            print(HEADER)
            if out:
                out.write(HEADER + "\n")
            start = time.monotonic()
            while time.monotonic() - start < args.seconds:
                for frame in splitter.feed(port.read(64)):
                    row = frame_row(int((time.monotonic() - start) * 1000), frame)
                    print(row)
                    if out:
                        out.write(row + "\n")
                    count += 1
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    finally:
        if out:
            out.close()
    print(f"# {count} frames, {splitter.skipped} stray bytes", file=sys.stderr)
    return 0 if count else 1


if __name__ == "__main__":
    sys.exit(main())
