"""Tool usage statistics: counts, MCP grouping, results of unknown size, result cost, --private."""
import os
import tempfile
import unittest

from tests.test_end_to_end import _assistant, _usage, _user, _write_jsonl
from token_report.naming import Namer
from token_report.pricing import W_CACHE_READ, W_WRITE_5M, model_weight
from token_report.tools_usage import describe_input, tool_key, tool_usage, top_results
from token_report.transcripts import load
from token_report.waste import CHARS_PER_TOKEN, Waste, _bash_noise

PROJECT = "-home-user-toolproj"
SESSION = "33333333-aaaa-bbbb-cccc-000000000000"
SESSION2 = "44444444-aaaa-bbbb-cccc-000000000000"
CWD = "/home/user/toolproj"
SECRET_PATH = CWD + "/secret_plan.md"
SECRET_CMD = "cat /home/user/toolproj/passwords.txt"


def _result(minutes, tool_id, chars):  # chars: size as 4 chars/token, scaled to the estimate
    return _user(minutes, [{"type": "tool_result", "tool_use_id": tool_id,
                            "content": [{"type": "text", "text": "x" * round(chars * CHARS_PER_TOKEN / 4)}]}], cwd=CWD)


def make_tool_transcripts(root):
    """session 1: Read, Bash, Grep (no result), two MCP github tools, Skill; session 2: MCP, Skill"""
    s1 = [
        _user(0, "do things", cwd=CWD),
        _assistant(1, "t1", _usage(write=10_000), cwd=CWD,
                   tools=[("Read", {"file_path": SECRET_PATH}),
                          ("Bash", {"command": SECRET_CMD})]),
        _result(1.5, "tu-t1-0", 4_000),
        _result(1.6, "tu-t1-1", 12_000),
        _assistant(2, "t2", _usage(cache_read=10_000, write=2_000), cwd=CWD,
                   tools=[("Grep", {"pattern": "TODO", "path": CWD})]),
        _assistant(3, "t3", _usage(cache_read=12_000, write=500), cwd=CWD,
                   tools=[("mcp__github__search_issues", {"query": "bug"}),
                          ("mcp__github__get_pr", {"number": 1})]),
        _result(3.5, "tu-t3-0", 800),
        _result(3.6, "tu-t3-1", 400),
        _assistant(4, "t4", _usage(cache_read=12_500, write=100), cwd=CWD,
                   tools=[("Skill", {"skill": "pdf"})]),
        _result(4.5, "tu-t4-0", 40),
        _assistant(5, "t5", _usage(cache_read=12_600, write=100), cwd=CWD),
    ]
    s2 = [
        _user(10, "more", cwd=CWD),
        _assistant(11, "u1", _usage(write=5_000), cwd=CWD,
                   tools=[("mcp__github__search_issues", {"query": "feature"})]),
        _result(11.5, "tu-u1-0", 2_000),
        _assistant(12, "u2", _usage(cache_read=5_000, write=100), cwd=CWD,
                   tools=[("Skill", {"skill": "pdf"}), ("Skill", {"skill": "plan-tracker"})]),
    ]
    _write_jsonl(os.path.join(root, PROJECT, SESSION + ".jsonl"), s1)
    _write_jsonl(os.path.join(root, PROJECT, SESSION2 + ".jsonl"), s2)


class ToolUsageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = os.path.join(cls.tmp.name, "projects")
        make_tool_transcripts(root)
        cls.calls, cls.sessions = load(root, None, None)
        cls.rows = {r.key: r for r in tool_usage(cls.calls)}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        r = self.rows
        self.assertEqual(set(r), {"Read", "Bash", "Grep", "mcp__github__search_issues",
                                  "mcp__github__get_pr", "Skill"})
        self.assertEqual((r["Read"].uses, r["Read"].results, r["Read"].tokens), (1, 1, 1000))
        self.assertEqual((r["Bash"].tokens, r["Bash"].max), (3000, 3000))
        search = r["mcp__github__search_issues"]
        self.assertEqual((search.uses, search.sessions, search.tokens), (2, 2, 700))
        self.assertEqual((search.median, search.max), (350, 500))
        self.assertEqual(r["Skill"].uses, 3)
        self.assertEqual(r["Skill"].sessions, 2)
        self.assertEqual(r["Skill"].details, {"pdf": 2, "plan-tracker": 1})

    def test_mcp_grouped_by_server_and_tool(self):
        get_pr = self.rows["mcp__github__get_pr"]
        self.assertEqual((get_pr.name, get_pr.server, get_pr.activity),
                         ("MCP github: get_pr", "github", "mcp:github"))
        self.assertEqual(tool_key("mcp__solo"), ("mcp__solo", "MCP solo", "solo"))
        self.assertEqual(tool_key("Agent"), ("Agent", "Agent", None))

    def test_bash_activity_is_the_most_common_one(self):
        from tests.test_habits import make_call
        cmds = ["git status", "grep -n x a.py", "grep -n y b.py", "rg z"]
        calls = [make_call(i, tools=[("Bash", {"command": c})]) for i, c in enumerate(cmds)]
        row = next(r for r in tool_usage(calls) if r.key == "Bash")
        self.assertEqual(row.activity, "bash_search")  # not "bash_git" of the first use

    def test_bash_activities_have_shares(self):
        from tests.test_habits import make_call
        cmds = ["git status", "grep -n x a.py", "grep -n y b.py", "rg z"]
        calls = [make_call(i, tools=[("Bash", {"command": c})]) for i, c in enumerate(cmds)]
        row = next(r for r in tool_usage(calls) if r.key == "Bash")
        top = row.top_activities()
        self.assertEqual(top[0], ("bash_search", 75.0))
        self.assertEqual(top[1], ("bash_git", 25.0))
        self.assertLessEqual(sum(v for _, v in top), 100.0)
        self.assertEqual(len(row.top_activities(1)), 1)

    def test_result_of_unknown_size(self):
        grep = self.rows["Grep"]
        self.assertEqual((grep.uses, grep.results, grep.tokens, grep.median, grep.max),
                         (1, 0, 0, 0.0, 0))
        self.assertEqual(grep.result_cost, 0.0)
        self.assertGreater(grep.weighted, 0)

    def test_weighted_split_and_result_cost(self):
        t1 = next(c for c in self.calls if "tu-t1-0" in c.tools)
        self.assertAlmostEqual(self.rows["Read"].weighted, t1.weighted / 2)
        # t1 is followed by 4 more calls in its conversation: the first writes the result, 3 read it
        expected = 1000 * model_weight(t1.model) * (W_WRITE_5M + W_CACHE_READ * 3)
        self.assertAlmostEqual(self.rows["Read"].result_cost, expected)
        tool_calls = [c for c in self.calls if c.tools]
        self.assertAlmostEqual(sum(r.weighted for r in self.rows.values()),
                               sum(c.weighted for c in tool_calls))

    def test_bash_noise_uses_the_same_cost(self):
        out = Waste()
        _bash_noise(self.calls, out)
        self.assertEqual((out.bash_results, out.bash_tokens), (1, 3000))
        self.assertAlmostEqual(out.noisy_weighted, self.rows["Bash"].result_cost)

    def test_top_results(self):
        top = top_results(self.calls, 3)
        self.assertEqual([t.tool for t in top], ["Bash", "Read", "mcp__github__search_issues"])
        self.assertEqual(top[0].tokens, 3000)
        self.assertEqual(top[0].input, SECRET_CMD)
        self.assertEqual(top[1].input, SECRET_PATH)
        self.assertEqual(len(top_results(self.calls, 50)), 6)  # every result of a known size

    def test_long_command_is_cut(self):
        text, hidden = describe_input("Bash", {"command": "echo " + "a" * 300})
        self.assertEqual(len(text), 120)
        self.assertFalse(hidden)

    def test_private(self):
        namer = Namer(True)
        rows = {r.key: r for r in tool_usage(self.calls, namer)}
        self.assertEqual(set(rows["Skill"].details), {"skill-1", "skill-2"})
        top = top_results(self.calls, 10, namer)
        for t in top:
            self.assertNotIn("toolproj", t.input)
            self.assertNotIn("passwords", t.input)
            self.assertNotIn("secret_plan", t.input)
        bash = next(t for t in top if t.tool == "Bash")
        self.assertEqual((bash.input, bash.hidden), ("", True))
        read = next(t for t in top if t.tool == "Read")
        self.assertEqual((read.input, read.hidden), ("file-1.md", False))
        self.assertEqual(describe_input("Grep", {"pattern": "secret"}, namer), ("", True))


if __name__ == "__main__":
    unittest.main()
