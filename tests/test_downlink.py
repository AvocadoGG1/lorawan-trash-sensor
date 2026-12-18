import re
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "server" / "downlink.py"
TABLE_SETTINGS = {3: "interval", 4: "empty", 5: "lid", 6: "full"}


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

    def test_every_row_of_the_docs_table(self):
        table = (ROOT / "docs" / "payloads.md").read_text(encoding="utf-8").split("## Downlinks")[1]
        rows = re.findall(r"^\| (\d) \| `([0-9A-F ]+)` \|.*\(this example sets (\d+)", table, re.MULTILINE)
        self.assertEqual([int(port) for port, _, _ in rows], [3, 4, 5, 6])
        for port, hex_payload, value in rows:
            with self.subTest(port=port):
                result = self.run_cli(TABLE_SETTINGS[int(port)], value)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"Port {port}\nHex {hex_payload}\n", result.stdout)
        self.assertIn("`00 00` turns the lid check off", table)
        self.assertIn("Hex 00 00\n", self.run_cli("lid", "off").stdout)

    def test_invalid_bounds_and_geometry(self):
        for args in [
            ("interval", "0"), ("interval", "1441"), ("interval", "1.5"),
            ("full", "65536"), ("full", "29"), ("empty", "5000"),
            ("empty", "-1"), ("lid", "4501"), ("full", "900", "--empty", "900"),
            ("empty", "800", "--full", "900"), ("lid", "off", "--full", "100"),
            ("empty", "70000"), ("interval", "abc"), ("full", "800", "--empty", "70000"),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args).returncode, 2)
