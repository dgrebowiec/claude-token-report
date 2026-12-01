"""the optional Claude Code skills: install-skills command, plugin files, SKILL.md frontmatter"""
import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from token_report import habits as habits_module
from token_report import install_skills as ins
from token_report.cli import main

REPO = Path(__file__).resolve().parent.parent
ASSETS = REPO / "token_report" / "assets" / "skills"


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, "no frontmatter"
    return m.group(1)


class _Tty(io.StringIO):
    def isatty(self):
        return True


class InstallSkillsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        patcher = mock.patch.dict(os.environ, {"HOME": self.tmp.name, "USERPROFILE": self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.base = self.home / ".claude" / "skills"

    def run_cmd(self, *args, tty=False, answers=()):
        out = io.StringIO()
        stdin = _Tty() if tty else io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                mock.patch("sys.stdin", stdin), mock.patch("builtins.input", side_effect=list(answers)):
            try:
                main(["install-skills", *args])
                code = 0
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()

    def test_dry_run_lists_files_and_writes_nothing(self):
        code, out = self.run_cmd("--dry-run")
        self.assertEqual(code, 0)
        for name in ins.SKILLS:
            self.assertIn(str(self.base / name / "SKILL.md"), out)
        self.assertFalse(self.base.exists())

    def test_non_tty_refuses_without_yes(self):
        code, out = self.run_cmd()
        self.assertEqual(code, 1)
        self.assertFalse(self.base.exists())

    def test_yes_installs_the_packaged_files(self):
        code, _ = self.run_cmd("--yes")
        self.assertEqual(code, 0)
        for name in ins.SKILLS:
            self.assertEqual((self.base / name / "SKILL.md").read_text(), (ASSETS / name / "SKILL.md").read_text())

    def test_prompt_no_writes_nothing_yes_writes(self):
        self.run_cmd(tty=True, answers=["n"])
        self.assertFalse(self.base.exists())
        self.run_cmd(tty=True, answers=["y"])
        self.assertTrue((self.base / "token-session" / "SKILL.md").is_file())

    def test_foreign_skill_is_never_overwritten_by_yes(self):
        path = self.base / "token-session" / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text("---\nname: token-session\ndescription: mine\n---\nmy own\n")
        code, out = self.run_cmd("--yes")
        self.assertEqual(code, 0)
        self.assertIn("my own", path.read_text())
        self.assertIn("Skipping", out)
        self.assertTrue((self.base / "token-dashboard" / "SKILL.md").is_file())

    def test_foreign_skill_overwritten_only_after_its_own_yes(self):
        path = self.base / "token-session" / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text("my own\n")
        self.run_cmd(tty=True, answers=["y", "n"])  # write the others, keep the foreign one
        self.assertEqual(path.read_text(), "my own\n")
        self.run_cmd(tty=True, answers=["y"])  # nothing new left: only the foreign question remains
        self.assertIn("token-session", path.read_text())

    def test_uninstall_removes_only_our_files(self):
        self.run_cmd("--yes")
        foreign = self.base / "token-session" / "SKILL.md"
        foreign.write_text("my own now\n")  # no marker: not ours any more
        extra = self.base / "token-dashboard" / "notes.txt"
        extra.write_text("keep me")
        other = self.base / "something-else" / "SKILL.md"
        other.parent.mkdir()
        other.write_text("x")
        code, _ = self.run_cmd("--uninstall", "--yes")
        self.assertEqual(code, 0)
        self.assertFalse((self.base / "token-dashboard" / "SKILL.md").exists())
        self.assertTrue(extra.exists())  # folder kept: something else lives there
        self.assertFalse((self.base / "token-optimize").exists())
        self.assertEqual(foreign.read_text(), "my own now\n")
        self.assertTrue(other.exists())

    def test_uninstall_dry_run_and_non_tty(self):
        self.run_cmd("--yes")
        self.run_cmd("--uninstall", "--dry-run")
        code, _ = self.run_cmd("--uninstall")
        self.assertEqual(code, 1)
        self.assertEqual(len(list(self.base.glob("*/SKILL.md"))), 3)


class PluginFilesTest(unittest.TestCase):
    @unittest.skip("plugin hidden until next release")
    def test_marketplace_points_at_a_plugin_with_skills(self):
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
        self.assertTrue(market["name"] and market["owner"]["name"])
        entry = market["plugins"][0]
        plugin_dir = REPO / entry["source"]
        manifest = json.loads((plugin_dir / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(entry["name"], manifest["name"])  # claude plugin validate insists on it
        for short in ("dashboard", "session", "optimize"):
            self.assertTrue((plugin_dir / "skills" / short / "SKILL.md").is_file())

    @unittest.skip("plugin hidden until next release")
    def test_plugin_skills_are_the_packaged_ones_except_the_name(self):
        for short in ("dashboard", "session", "optimize"):
            src = (ASSETS / f"token-{short}" / "SKILL.md").read_text()
            plug = (REPO / "plugins" / "token" / "skills" / short / "SKILL.md").read_text()
            self.assertEqual(plug, src.replace(f"name: token-{short}\n", f"name: {short}\n", 1), short)

    def test_frontmatter_of_every_skill(self):
        for name in ins.SKILLS:
            fm = frontmatter((ASSETS / name / "SKILL.md").read_text())
            self.assertIn(f"name: {name}", fm)
            self.assertRegex(fm, r"(?i)description: .*local only.*sends nothing")
            self.assertIn("disable-model-invocation: true", fm)
            self.assertIn("allowed-tools:", fm)
            self.assertIn(ins.MARKER, fm)

    def test_optimize_asks_before_editing(self):
        text = (ASSETS / "token-optimize" / "SKILL.md").read_text()
        self.assertIn("changes nothing without your explicit OK", text)
        self.assertNotIn("Edit,", frontmatter(text))

    def test_skills_are_in_the_package_data(self):
        self.assertIn("assets/skills/*/SKILL.md", (REPO / "pyproject.toml").read_text())


class SkillDataTest(unittest.TestCase):
    def run_data(self, what, *opts):
        from tests.test_end_to_end import (PROJECT, SESSION, _assistant, _usage, _user, _write_jsonl)
        with tempfile.TemporaryDirectory() as root:
            recs = [_user(0, "hello")] + [_assistant(i, f"m{i}", _usage(cache_read=5000, write=500))
                                          for i in range(1, 40)]
            _write_jsonl(os.path.join(root, PROJECT, SESSION + ".jsonl"), recs)
            out = io.StringIO()
            with mock.patch("token_report.skill_data.default_root", return_value=root), \
                    mock.patch("token_report.skill_data.os.getcwd", return_value="/home/user/myproj"), \
                    contextlib.redirect_stdout(out):
                main(["skill-data", what, *opts])
        return out.getvalue()

    def test_session_is_a_few_lines(self):
        out = self.run_data("session")
        self.assertLessEqual(len(out.splitlines()), 8)
        self.assertIn(SESSION_PREFIX, out)

    def test_lang_option_value_is_not_a_topic(self):
        for opts in (("-l", "en"), ("--lang", "en"), ("-l=en",), ("--lang=en",)):
            self.assertIn(SESSION_PREFIX, self.run_data("session", *opts))

    def test_optimize_names_the_project(self):
        # one conversation: below the minimum sample of every area, so no score
        out = self.run_data("optimize")
        self.assertIn("project /home/user/myproj", out)
        self.assertIn("too little data to rate habits", out)
        self.assertNotIn("habit score None", out)
        with mock.patch.dict(habits_module.MIN_SAMPLE, clear=True):
            out = self.run_data("optimize")
        self.assertIn("habit score", out)
        self.assertRegex(out, r"\(\d+ of 12 areas rated\)")
        self.assertLessEqual(len(out.splitlines()), 14)

    def test_optimize_with_many_problem_areas_does_not_crash(self):
        from token_report import skill_data
        hs = [{"key": f"k{i}", "title": f"T{i}", "status": "bad", "cost_pct": i, "actions": [f"do{i}"]}
              for i in range(6)]
        card = {"score": 50, "rated": 6, "areas": 12, "total_weighted": 1000, "calls": 10,
                "do_first": [dict(h, action=f"a{i}") for i, h in enumerate(hs[:3])], "habits": hs}
        with mock.patch.object(skill_data, "habits_json", return_value=card):
            out = "\n".join(skill_data.project_summary(mock.MagicMock(), "p"))
        self.assertIn("also:", out)
        self.assertIn("do5", out)

    def test_session_gives_active_time_and_span(self):
        out = self.run_data("session", "-l", "en")
        self.assertRegex(out, r"\d+ min active \(span \d+ (min|h)\)")
        self.assertNotIn("1 requests", out)


SESSION_PREFIX = "11111111"
