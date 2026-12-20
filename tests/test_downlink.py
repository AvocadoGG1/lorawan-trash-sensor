import re
import shlex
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
            (("interval", "5"), 3, "00 05", "AAU="),
            (("empty", "1400", "--full", "750", "--lid", "600"), 4, "05 78", "BXg="),
            (("empty", "1400", "--lid", "off"), 4, "05 78", "BXg="),
            (("depths", "1400", "750", "--lid", "600"), 4, "05 78 02 EE", "BXgC7g=="),
            (("depths", "1400", "750", "--lid", "off"), 4, "05 78 02 EE", "BXgC7g=="),
            (("lid", "600", "--empty", "1400"), 5, "02 58", "Alg="),
            (("full", "750", "--empty", "1400"), 6, "02 EE", "Au4="),
            (("lid", "off"), 5, "00 00", "AAA="),
            (("lid", "off", "--empty", "1400"), 5, "00 00", "AAA="),
            (("empty", "4500"), 4, "11 94", "EZQ="),
            (("lid", "4499", "--empty", "4500"), 5, "11 93", "EZM="),
            (("full", "4499", "--empty", "4500"), 6, "11 93", "EZM="),
        ]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f"Port {port}\nHex {hex_payload}\nBase64 {base64_payload}\n")

    def test_every_row_of_the_docs_table(self):
        table = (ROOT / "docs" / "payloads.md").read_text(encoding="utf-8").split("## Downlinks")[1]
        rows = re.findall(
            r"^\| (\d) \| `([0-9A-F ]+)` \|.*\(this example sets (\d+)(?: mm empty and (\d+) mm full)?",
            table,
            re.MULTILINE,
        )
        self.assertEqual([(int(port), bool(second)) for port, _, _, second in rows],
                         [(3, False), (4, False), (4, True), (5, False), (6, False)])
        for port, hex_payload, first, second in rows:
            with self.subTest(port=port, hex=hex_payload):
                cli_args = ("depths", first, second) if second else (TABLE_SETTINGS[int(port)], first)
                result = self.run_cli(*cli_args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"Port {port}\nHex {hex_payload}\n", result.stdout)
        self.assertIn("`00 00` turns the lid check off", table)
        self.assertIn("Hex 00 00\n", self.run_cli("lid", "off").stdout)

    def test_invalid_bounds_and_geometry(self):
        for args in [
            ("interval", "0"), ("interval", "4"), ("interval", "1441"), ("interval", "1.5"),
            ("interval", "abc"), ("interval", "15", "20"),
            ("full", "65536"), ("full", "29"), ("full", "4500"),
            ("empty", "30"), ("empty", "4501"), ("empty", "5000"), ("empty", "-1"), ("empty", "70000"),
            ("lid", "29"), ("lid", "4500"), ("lid", "4501"),
            ("full", "900", "--empty", "900"), ("empty", "800", "--full", "900"),
            ("full", "800", "--empty", "70000"),
            ("lid", "1400", "--empty", "1400"), ("lid", "1500", "--empty", "1400"),
            ("empty", "600", "--lid", "600"), ("empty", "500", "--lid", "600"),
            ("depths", "1400"), ("depths", "1400", "750", "600"),
            ("depths", "750", "1400"), ("depths", "1400", "1400"),
            ("depths", "4501", "750"), ("depths", "1400", "29"),
            ("depths", "1400", "750", "--lid", "1400"), ("depths", "1400", "750", "--lid", "1500"),
            ("lid", "off", "--full", "100"), ("interval", "15", "--empty", "1400"),
            ("interval", "15", "--lid", "600"), ("full", "750", "--lid", "600"),
            ("depths", "1400", "750", "--empty", "1400"), ("depths", "1400", "750", "--full", "750"),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args).returncode, 2)

    def test_every_doc_command_exits_zero(self):
        commands = []
        inline_re = re.compile(r"`python\s+server/downlink\.py\s+([^`]+)`")
        fence_re = re.compile(r"^\s*python\s+server/downlink\.py\s+(.+)$")
        for doc in sorted((ROOT / "docs").rglob("*.md")):
            rel = doc.relative_to(ROOT).as_posix()
            in_fence = False
            for lineno, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
                if line.lstrip().startswith("```"):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    match = fence_re.match(line)
                    matches = [match.group(1)] if match else []
                else:
                    matches = inline_re.findall(line)
                for raw in matches:
                    arg_str = raw.split("#", 1)[0].strip()
                    if not arg_str or ("<" in arg_str and ">" in arg_str):
                        continue
                    commands.append((rel, lineno, tuple(shlex.split(arg_str))))

        sources = {rel for rel, _, _ in commands}
        self.assertIn("docs/rev-a-board.md", sources)
        self.assertIn("docs/test-procedures/bench-bring-up.md", sources)
        self.assertIn("docs/test-procedures/site-and-coverage.md", sources)
        for rel, lineno, args in commands:
            with self.subTest(doc=f"{rel}:{lineno}", args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
