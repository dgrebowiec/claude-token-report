"""The what's-new notice: when it shows, for how long, when it is marked as seen."""
import contextlib
import io
import os
import tempfile
import time
import unittest
from unittest import mock

from token_report import i18n, news
from token_report.cli import main
from tests.test_end_to_end import make_transcripts


class _Tty(io.StringIO):
    def isatty(self):
        return True


class NewsTest(unittest.TestCase):
    def setUp(self):
        i18n.set_lang("en")
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "projects")
        make_transcripts(self.root)
        self.marker = os.path.join(self.tmp.name, "news.json")
        self._env = mock.patch.dict(os.environ, {
            "CLAUDE_TOKEN_REPORT_CONFIG": os.path.join(self.tmp.name, "settings.json"),
            "CLAUDE_TOKEN_REPORT_NEWS": self.marker})
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def run_cli(self, *args, tty=False):
        out = _Tty() if tty else io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["--dir", self.root, "--all", *args])
        return out.getvalue()

    def html(self, *args):
        path = os.path.join(self.tmp.name, "r.html")
        self.run_cli("--html", path, *args)
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_text_on_tty_shows_at_top_for_a_week(self):
        first = self.run_cli(tty=True)
        self.assertIn("╭", first.splitlines()[0])
        self.assertIn("New: interactive dashboard", first.splitlines()[1])
        self.assertIn("claude-token-report dashboard", first.splitlines()[1])
        self.assertIn("claude-token-dashboard", first.splitlines()[2])
        self.assertIn("/token:dashboard", first.splitlines()[3])
        self.assertIn("/plugin install token@claude-token-report", first)
        self.assertIn("claude-token-report install-skills", first)
        self.assertIn("--no-news", first.splitlines()[8])
        self.assertTrue(os.path.isfile(self.marker))
        self.assertIn("New: interactive dashboard", self.run_cli(tty=True))  # still within the week
        now = time.time()
        self.assertTrue(news.is_due("text", now + 6 * 86400))
        self.assertFalse(news.is_due("text", now + 8 * 86400))

    def test_first_time_is_kept(self):
        news.mark_seen("text", 1000.0)
        news.mark_seen("text", 5000.0)
        self.assertTrue(news.is_due("text", 1000.0 + 6 * 86400))
        self.assertFalse(news.is_due("text", 1000.0 + 7 * 86400))

    def test_old_marker_without_times_is_due(self):
        with open(self.marker, "w", encoding="utf-8") as f:
            f.write('{"announced": "%s", "version": "1.4.0"}' % news.NEWS_ID)
        self.assertTrue(news.is_due("text"))
        self.assertTrue(news.is_due("html"))

    def test_other_news_id_restarts(self):
        with open(self.marker, "w", encoding="utf-8") as f:
            f.write('{"announced": "old", "text": 1, "html": 1}')
        self.assertTrue(news.is_due("text"))

    def test_polish(self):
        i18n.set_lang("pl")
        self.assertIn("Nowe: interaktywny dashboard", self.run_cli("-l", "pl", tty=True).splitlines()[1])

    def test_box_is_framed_and_coloured(self):
        lines = news.text_box().splitlines()
        self.assertEqual(len({len(l) for l in lines}), 1)  # all rows equally wide
        self.assertIn("\033[1;33m", news.text_box(color=True))
        self.assertNotIn("\033[", news.text_box())

    def test_text_not_shown_or_marked_without_tty(self):
        self.assertNotIn("New: interactive", self.run_cli())
        self.assertFalse(os.path.exists(self.marker))

    def test_no_news_and_dry_run(self):
        self.assertNotIn("New: interactive", self.run_cli("--no-news", tty=True))
        self.assertNotIn("New: interactive", self.run_cli("--dry-run", tty=True))
        self.assertNotIn("<p class=news>", self.html("--no-news"))
        self.assertFalse(os.path.exists(self.marker))

    def test_html_banner_for_a_day(self):
        first = self.html()
        self.assertIn("<p class=news>", first)
        self.assertLess(first.index("<p class=news>"), first.index("<h1>"))
        self.assertIn("<code>claude-token-report dashboard</code>", first)
        self.assertIn("<p class=news>", self.html())  # same day
        now = time.time()
        self.assertTrue(news.is_due("html", now + 20 * 3600))
        self.assertFalse(news.is_due("html", now + 25 * 3600))

    def test_text_and_html_are_counted_separately(self):
        news.mark_seen("html", 1000.0)
        self.assertFalse(news.is_due("html", 1000.0 + 2 * 86400))
        self.assertTrue(news.is_due("text", 1000.0 + 2 * 86400))
        self.assertIn("New: interactive", self.run_cli(tty=True))

    def test_marker_write_failure_does_not_crash(self):
        blocker = os.path.join(self.tmp.name, "file")
        open(blocker, "w", encoding="utf-8").close()
        with mock.patch.dict(os.environ, {"CLAUDE_TOKEN_REPORT_NEWS": os.path.join(blocker, "x.json")}):
            self.assertIn("<p class=news>", self.html())
            news.mark_seen("html")  # no exception
            self.assertTrue(news.is_due("html"))

    def test_marker_stores_version(self):
        news.mark_seen()
        with open(self.marker, encoding="utf-8") as f:
            self.assertIn(news.NEWS_ID, f.read())


if __name__ == "__main__":
    unittest.main()
