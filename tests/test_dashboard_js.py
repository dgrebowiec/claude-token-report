"""charts.js number formatting, run under node with a stub window/document (skipped without node)."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

CHARTS = Path(__file__).resolve().parent.parent / "token_report" / "assets" / "dashboard" / "charts.js"


def fmt_tok_js(values, lang="en"):
    script = (
        "const fs = require('fs');\n"
        f"global.window = {{}}; global.addEventListener = () => {{}}; global.document = {{ documentElement: {{ lang: {json.dumps(lang)} }} }};\n"
        f"eval(fs.readFileSync({json.dumps(str(CHARTS))}, 'utf8'));\n"
        f"console.log(JSON.stringify({json.dumps(values)}.map(v => window.Charts.fmtTok(v))));\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class FmtTokTest(unittest.TestCase):
    def test_unit_boundaries(self):
        got = fmt_tok_js([0, 999, 999.6, 12_345, 999_600, 3_400_000, 999_960_000, 2_500_000_000])
        self.assertEqual(got, ["0", "999", "1k", "12k", "1.0M", "3.4M", "1.00B", "2.50B"])

    def test_polish_decimal_comma(self):
        got = fmt_tok_js([999_600, 3_400_000, 999_960_000, 12_345], lang="pl")
        self.assertEqual(got, ["1,0M", "3,4M", "1,00B", "12k"])
