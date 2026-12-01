import subprocess
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "server" / "downlink.py"


class DownlinkTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args],
                              capture_output=True, text=True)

    def test_readme_examples(self):
        for args, port, hex_payload, base64_payload in [
            (("interval", "15"), 3, "00 0F", "AA8="),
            (("empty", "900", "--full", "800"), 4, "03 84", "A4Q="),
            (("lid", "1100"), 5, "04 4C", "BEw="),
            (("full", "800", "--empty", "900"), 6, "03 20", "AyA="),
            (("lid", "off"), 5, "00 00", "AAA="),
        ]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f"Port {port}\nHex {hex_payload}\nBase64 {base64_payload}\n")

    def test_invalid_bounds_and_geometry(self):
        for args in [
            ("interval", "0"), ("interval", "1441"), ("interval", "1.5"),
            ("full", "65536"), ("full", "29"), ("empty", "5000"),
            ("empty", "-1"), ("lid", "4501"), ("full", "900", "--empty", "900"),
            ("empty", "800", "--full", "900"), ("lid", "off", "--full", "100"),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args).returncode, 2)
