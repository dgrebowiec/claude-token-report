"""charts.js number formatting, run under node with a stub window/document (skipped without node)."""
import json
import re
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


VIEWS = CHARTS.parent / "views.js"


class ScoreHintTest(unittest.TestCase):
    def test_score_hints_give_the_formula(self):
        """every "?" next to the habit score, PL and EN, gives the formula, 4% and the example"""
        import re
        src = VIEWS.read_text(encoding="utf-8")
        for key in ("h_score_hint", "ot_score_hint", "tr_score_hint"):
            texts = re.findall(key + r": '([^']*)'", src)
            self.assertEqual(len(texts), 2, key)  # pl and en
            for text in texts:
                self.assertIn("100 · e^(−S/25)", text, key)
                self.assertIn("4%", text, key)
                self.assertRegex(text, r"22% → (ok\.|about) 41", key)


DASH = CHARTS.parent / "dashboard.js"


class RawTokensTest(unittest.TestCase):
    def test_no_raw_switch(self):
        """no "raw" switch in the header: both numbers are always shown"""
        src = DASH.read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"\braw_short: '", src)), 2)
        for gone in ("raw_on", "raw_off", "ctr-raw", "toggleRaw", "rawOn", "raw-btn"):
            self.assertNotIn(gone, src)
        self.assertNotIn("raw-btn", (DASH.parent / "dashboard.css").read_text(encoding="utf-8"))

    def test_views_show_weighted_and_raw_side_by_side(self):
        """every token table has both columns, every cost "per something" both numbers"""
        src = VIEWS.read_text(encoding="utf-8")
        self.assertIn("{ key: wk || 'weighted', label: t('col_weighted')", src)
        self.assertIn("{ key: rk || 'raw', label: t('col_raw')", src)
        self.assertNotRegex(src, r"key: 'weighted', label[^}]*fmt: tok[^}]*}")  # only through wrCols()
        for col in ("result_cost', label: t('col_cost')", "per_run', label", "per_load', label"):
            for found in re.findall(r"key: '" + re.escape(col) + r"[^}]*}", src):
                self.assertIn("pairFmt(", found)

    def test_views_start_after_they_are_registered(self):
        """views.js loads after dashboard.js: an earlier start draws the "coming soon" placeholder"""
        self.assertIn("document.addEventListener('DOMContentLoaded', start)", DASH.read_text(encoding="utf-8"))


class CacheTextsTest(unittest.TestCase):
    def test_new_cache_texts_in_both_languages(self):
        src = VIEWS.read_text(encoding="utf-8")
        self.assertEqual(src.count("k_waste_avoid:"), 2)
        for text in ("osobno pokazuje je wykres przyczyn", "Here subagent pauses are counted together",
                     "jego kosztu tu nie liczymy", "its cost is not counted here", "Dla subagentów zwykle się nie opłaca",
                     "For subagents it usually does not pay", "czekanie na zadanie w tle",
                     "waiting for a background task"):
            self.assertIn(text, src)


class CompactTextsTest(unittest.TestCase):
    def test_compact_advice_and_rating_texts_in_both_languages(self):
        src = VIEWS.read_text(encoding="utf-8")
        self.assertNotIn("jeden pełny odczyt", src)
        self.assertNotIn("one full read", src)
        for key in ("k_gap_hint", "s_cmp_cold", "s_cmp_warm", "c_cmp_extra", "s_l_cmpc"):
            self.assertEqual(len(re.findall(key + r":", src)), 2, key)
        for text in ("ile i tak zapłaciłbyś za pierwszą wiadomość", "what you would pay for the first message anyway",
                     "w dobrym momencie (cache żył)", "good timing (cache alive)"):
            self.assertIn(text, src)
        charts = CHARTS.read_text(encoding="utf-8")
        self.assertIn("mk.cold", charts)


class ComparisonTextsTest(unittest.TestCase):
    def test_indicative_texts_in_both_languages(self):
        src = VIEWS.read_text(encoding="utf-8")
        for key in ("tr_cmp_indicative", "w_today_out", "w_short"):
            self.assertEqual(len(re.findall(key + r":", src)), 2, key)
        for text in ("jeden tydzień — orientacyjnie", "one week — indicative", "dzisiejsze zadania pominięte",
                     "today's tasks left out", "{n|dzień|dni|dni}", "an indicative comparison"):
            self.assertIn(text, src)


class StepTwelveTextsTest(unittest.TestCase):
    def test_polish_plurals_and_unused_skills_per_conversation(self):
        dash = (VIEWS.parent / "dashboard.js").read_text(encoding="utf-8")
        for text in ("calls_n: '{n} {n|wywołanie|wywołania|wywołań}'", "{n|subagent|subagenty|subagentów}"):
            self.assertIn(text, dash)
        views = VIEWS.read_text(encoding="utf-8")
        self.assertIn("d.skills.mean_unused_tokens", views)
        self.assertNotIn("d.skills.unused_tokens", views)
        self.assertIn("na główną rozmowę)", views)
        self.assertIn("per main conversation)", views)
        self.assertNotIn("Poniżej ok. 5%", views)
        from token_report.tooltips import HELP
        for lang_text in (HELP["weighted"][0], HELP["weight"][0], HELP["mweight"][0]):
            self.assertNotRegex(lang_text, r"x0\.|2\.5")
