"""Bash noise and unused skills."""
import datetime
import json
import os
import tempfile
import unittest

from token_report import i18n
from token_report.classify import command_family, limits_output
from token_report.transcripts import Call, Prompt, SessionMeta, _link_calls, load
from token_report.waste import (CHARS_PER_TOKEN, NOISY_TOKENS, find_waste, iter_tool_results,
                                result_weight)

T0 = datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.timezone.utc)
BIG = int(NOISY_TOKENS * CHARS_PER_TOKEN) + 400  # characters of a noisy result


def _call(n, tools, results, session="s1"):
    key = ("proj", session)
    call = Call(time=T0 + datetime.timedelta(minutes=n), model="claude-opus-5", session_key=key,
                file_key=key + (None,), agent_id=None, is_subagent=False,
                tools={i: t for i, t in enumerate(tools)}, result_chars=dict(enumerate(results)))
    call._finish()
    return call


class CommandTest(unittest.TestCase):
    def test_shell_variable_and_heredoc_header(self):
        self.assertEqual(command_family("B=agent-browser; $B eval x"), "$B")
        self.assertEqual(command_family("cat <<EOF > f\nrun(1)\nEOF"), "cat")

    def test_heredoc_body_is_not_commands(self):
        from token_report.classify import file_commands
        cmd = "python3 - <<'EOF'\nrun(1)\nEOF"
        self.assertEqual(command_family(cmd), "python3")
        words = [w[0] for w in file_commands(cmd)]
        self.assertNotIn("run(1)", words)
        self.assertNotIn("EOF", words)
        self.assertEqual(words, ["python3"])

    def test_family(self):
        self.assertEqual(command_family("git -C x diff HEAD"), "git diff")
        self.assertEqual(command_family("cd a && npm run test -- --bail"), "npm run test")
        self.assertEqual(command_family("python3 -m pytest tests"), "python -m pytest")
        self.assertEqual(command_family("cd a && sed -n 1,5p f && git diff"), "git diff")
        self.assertEqual(command_family("cat f | head"), "cat")
        self.assertEqual(command_family("cd /tmp"), "?")

    def test_limits_output(self):
        for command in ("pytest -q", "git log --oneline", "cat f | head -20", "npm test > o.txt",
                        "sed -n 1,20p f", "grep -rn x . | wc -l", "git diff --stat"):
            with self.subTest(command=command):
                self.assertTrue(limits_output(command))
        for command in ("git diff", "cat f", "grep -rn x .", "pytest 2>&1", "python3 -m pytest"):
            with self.subTest(command=command):
                self.assertFalse(limits_output(command))


class BashNoiseTest(unittest.TestCase):
    def test_only_long_unlimited_results_count(self):
        calls = [_call(i, [("Bash", {"command": "git diff"})], [BIG]) for i in range(3)]
        calls.append(_call(4, [("Bash", {"command": "git diff --stat"})], [BIG]))  # limited
        calls.append(_call(5, [("Bash", {"command": "git status"})], [40]))  # short
        calls.append(_call(6, [("Read", {"file_path": "x"})], []))
        w = find_waste(calls, {})
        self.assertEqual(w.bash_results, 5)
        self.assertEqual([f.name for f in w.families], ["git diff"])
        self.assertEqual(w.families[0].unlimited, 3)
        self.assertEqual(w.families[0].runs, 4)  # the limited one counts as a run
        self.assertEqual(w.noisy_tokens, 3 * (int(BIG / CHARS_PER_TOKEN)))
        # the first result is re-read by the calls after it, the last one by none
        self.assertGreater(w.families[0].weighted, 3 * (int(BIG / CHARS_PER_TOKEN)) * 1.25)

    def test_a_kind_seen_once_is_not_reported(self):
        w = find_waste([_call(0, [("Bash", {"command": "cat big.txt"})], [BIG])], {})
        self.assertEqual(w.families, [])
        self.assertEqual(w.noisy_tokens, int(BIG / CHARS_PER_TOKEN))


class ResultWeightTest(unittest.TestCase):
    """a result is written to the cache by the next call and read again by the calls after it"""

    def _cost(self, n_calls, model="claude-opus-5", usage=None):
        calls = []
        for i in range(n_calls):
            call = _call(i, [("Read", {"file_path": "x"})] if i == 0 else [], [1000] if i == 0 else [])
            call.model = model
            call.usage = usage or {"input_tokens": 10, "cache_creation_input_tokens": 100}
            call._finish()
            calls.append(call)
        _link_calls(calls, {})
        res = next(r for r in iter_tool_results(calls) if r.tokens)
        return res, result_weight(1000, res)

    def test_the_1h_write_of_the_next_call_weighs_2(self):
        usage = {"input_tokens": 10, "cache_creation": {"ephemeral_1h_input_tokens": 100}}
        _res, cost = self._cost(2, usage=usage)
        self.assertAlmostEqual(cost, 1000 * 2.0)  # Opus 5: model weight 1, no later reads
        _res, cost = self._cost(2)
        self.assertAlmostEqual(cost, 1000 * 1.25)

    def test_a_result_in_the_last_call_costs_nothing(self):
        res, cost = self._cost(1)
        self.assertIsNone(res.call.next)
        self.assertEqual(cost, 0.0)

    def test_later_3_means_2_reads(self):
        res, cost = self._cost(4)
        self.assertEqual(res.later, 3)
        self.assertAlmostEqual(cost, 1000 * (1.25 + 2 * 0.1))

    def test_long_prompt_of_the_writing_call_sets_the_price(self):
        usage = {"input_tokens": 10, "cache_read_input_tokens": 120_000,
                 "cache_creation_input_tokens": 100}
        _res, cost = self._cost(3, model="claude-haiku-5-5", usage=usage)
        self.assertAlmostEqual(cost, 1000 * (0.50 * 1.25 + 0.05 * 1) / 5.0)
        _res, cost = self._cost(3, model="claude-haiku-5-5")
        self.assertAlmostEqual(cost, 1000 * (0.10 * 1.25 + 0.01 * 1) / 5.0)


class SkillsTest(unittest.TestCase):
    def _sessions(self, prompts=()):
        meta = SessionMeta("proj", skills={"plan-tracker": 400, "pdf": 200, "docx": 200,
                                           "run": 80})
        meta.prompts = [Prompt(T0, "prompt", text) for text in prompts]
        return {("proj", "s1"): meta}

    def test_used_unused_and_named(self):
        calls = [_call(0, [("Skill", {"skill": "plan-tracker"}),
                           ("Read", {"file_path": "/a/report.pdf"}),
                           ("Bash", {"command": "run build"})], [])]
        w = find_waste(calls, self._sessions(["please use docx"]))
        sk = w.skills
        self.assertEqual(sk.conversations, 1)
        self.assertEqual(dict(sk.used), {"plan-tracker": 1})
        self.assertEqual([r.name for r in sk.unused()][:2], ["pdf", "run"])  # named ones first
        self.assertEqual(dict(sk.named), {"pdf": 1, "run": 1})  # "docx" is a plain word
        self.assertEqual(sk.unused_tokens(), int(200 / CHARS_PER_TOKEN) * 2 + int(80 / CHARS_PER_TOKEN))

    def test_slash_command_counts_as_use(self):
        sessions = self._sessions()
        sessions[("proj", "s1")].prompts = [Prompt(T0, "command", "/plan-tracker next step")]
        w = find_waste([_call(0, [], [])], sessions)
        self.assertEqual(dict(w.skills.used), {"plan-tracker": 1})


class LoaderTest(unittest.TestCase):
    def test_result_sizes_and_skill_listing(self):
        listing = ("- plan-tracker: Plans work.\n- anthropic-skills:pdf: Handles PDFs.\n"
                   "- fake: a bullet inside the description")
        records = [
            {"type": "attachment", "timestamp": "2026-09-01T10:00:00Z",
             "attachment": {"type": "skill_listing", "content": listing,
                            "names": ["plan-tracker", "anthropic-skills:pdf"]}},
            {"type": "assistant", "timestamp": "2026-09-01T10:00:05Z", "cwd": "/p",
             "message": {"id": "m1", "model": "claude-opus-5",
                         "usage": {"input_tokens": 1, "output_tokens": 1},
                         "content": [{"type": "tool_use", "id": "tu1", "name": "Bash",
                                      "input": {"command": "ls"}}]}},
            {"type": "user", "timestamp": "2026-09-01T10:00:06Z",
             "message": {"role": "user", "content": [
                 {"type": "tool_result", "tool_use_id": "tu1",
                  "content": [{"type": "text", "text": "x" * 123}]}]}},
        ]
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "proj", "s1.jsonl")
            os.makedirs(os.path.dirname(path))
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(json.dumps(r) for r in records))
            calls, sessions = load(root, None, None)
        self.assertEqual(calls[0].result_chars, {"tu1": 123})
        skills = sessions[("proj", "s1")].skills
        self.assertEqual(set(skills), {"plan-tracker", "anthropic-skills:pdf"})
        self.assertEqual(skills["plan-tracker"], len("- plan-tracker: Plans work.\n"))


class SlashCommandTest(unittest.TestCase):
    def test_commands_are_not_requests(self):
        def user(n, text):
            return {"type": "user", "timestamp": f"2026-09-01T10:0{n}:00Z", "cwd": "/p",
                    "message": {"role": "user", "content": text}}
        cmd = "<command-name>/clear</command-name><command-args></command-args>"
        records = [user(0, "fix the bug"), user(1, cmd), user(2, "/com"),
                   user(3, "<command-name>/compact</command-name><command-args>x</command-args>"),
                   user(4, "second request")]
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "proj", "s1.jsonl")
            os.makedirs(os.path.dirname(path))
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(json.dumps(r) for r in records))
            _calls, sessions = load(root, None, None)
        prompts = sessions[("proj", "s1")].prompts
        self.assertEqual([p.kind for p in prompts],
                         ["prompt", "command", "command", "command", "prompt"])
        self.assertEqual(sessions[("proj", "s1")].topic, "fix the bug")

    def test_a_skill_called_by_slash_is_a_request(self):
        from token_report.naming import Namer
        from token_report.stats import aggregate
        from token_report.transcripts import REQUEST_KINDS

        def user(n, text):
            return {"type": "user", "timestamp": f"2026-09-01T10:0{n}:00Z", "cwd": "/p",
                    "message": {"role": "user", "content": text}}

        def cmd(name, args=""):
            return f"<command-name>/{name}</command-name><command-args>{args}</command-args>"
        records = [user(0, cmd("koordynator", "plan.md")), user(1, cmd("model", "opus")),
                   user(2, cmd("compact")),
                   # the skill listing comes after the command
                   {"type": "attachment", "timestamp": "2026-09-01T10:03:00Z",
                    "attachment": {"type": "skill_listing", "content": "- koordynator: Runs plans.",
                                   "names": ["koordynator"]}},
                   {"type": "assistant", "timestamp": "2026-09-01T10:04:00Z", "cwd": "/p",
                    "message": {"id": "m1", "model": "claude-opus-5",
                                "usage": {"input_tokens": 1, "output_tokens": 1}, "content": []}}]
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "proj", "s1.jsonl")
            os.makedirs(os.path.dirname(path))
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(json.dumps(r) for r in records))
            calls, sessions = load(root, None, None)
        prompts = sessions[("proj", "s1")].prompts
        self.assertEqual([p.kind for p in prompts], ["skill_command", "command", "command"])
        self.assertEqual([p.kind in REQUEST_KINDS for p in prompts], [True, False, False])
        self.assertEqual(aggregate(calls, sessions, Namer(False), hotspots=False).turns, 1)
        self.assertEqual(dict(find_waste(calls, sessions).skills.used), {"koordynator": 1})


class RenderTest(unittest.TestCase):
    def test_reports_mention_both_sections(self):
        from token_report.context import ReportContext
        from token_report.naming import Namer
        from token_report.options import ReportPlan
        from token_report.settings import ELEMENTS
        from token_report.report_html import html_report
        from token_report.report_text import text_report
        from token_report.stats import aggregate

        i18n.set_lang("en")
        namer = Namer(private=False)
        sessions = {("proj", "s1"): SessionMeta("proj", skills={"a-skill": 400, "b-skill": 400,
                                                                  "c-skill": 400, "d-skill": 400,
                                                                  "e-skill": 400})}
        calls = [_call(i, [("Bash", {"command": "git diff"})], [BIG]) for i in range(3)]
        stats = aggregate(calls, sessions, namer)
        full = ReportPlan(elements=ELEMENTS, long_tables=True)
        ctx = ReportContext("period", "~/.claude/projects", sessions, namer, calls, plan=full)
        text = text_report(stats, ctx)
        self.assertIn("BASH NOISE", text)
        self.assertIn("git diff --stat", text)
        self.assertIn("SKILLS", text)
        self.assertIn("never used", text)
        page = html_report(stats, ctx)
        self.assertIn("Bash noise", page)
        self.assertIn("a-skill", page)
        private = text_report(aggregate(calls, sessions, Namer(private=True)),
                              ReportContext("p", "~", sessions, Namer(private=True), calls,
                                           plan=full))
        self.assertNotIn("a-skill", private)
        self.assertIn("skill-1", private)
        # --short --bash: the short set plus the bash section, in both renderers
        short_bash = ReportContext("p", "~", sessions, namer, calls,
                                   plan=ReportPlan(elements=("activities", "models", "sessions", "bash")))
        self.assertIn("BASH NOISE", text_report(stats, short_bash))
        self.assertNotIn("SKILLS", text_report(stats, short_bash))
        self.assertIn("Bash noise", html_report(stats, short_bash))

    def test_diff_compares_the_bash_noise(self):
        from token_report.context import ReportContext
        from token_report.naming import Namer
        from token_report.options import ReportPlan
        from token_report.report_html import html_report
        from token_report.report_text import text_diff
        from token_report.stats import aggregate

        i18n.set_lang("en")
        namer = Namer(private=False)
        sessions = {("proj", "s1"): SessionMeta("proj")}
        noisy = [_call(i, [("Bash", {"command": "git diff"})], [BIG]) for i in range(3)]
        stats = aggregate(noisy, sessions, namer)
        prev = aggregate(noisy[:1], sessions, namer)
        self.assertGreater(stats.waste.noisy_weighted, 0)
        bash = ReportPlan(elements=("activities", "bash"))
        ctx = ReportContext("now", "~", sessions, namer, noisy, plan=bash)
        self.assertIn("Bash noise (long results with no limit)", text_diff(stats, prev, ctx))
        self.assertIn("Bash noise (long results with no limit)", html_report(stats, ctx, prev))
        ctx.plan = ReportPlan(elements=("activities",))
        self.assertNotIn("Bash noise", text_diff(stats, prev, ctx))


if __name__ == "__main__":
    unittest.main()
