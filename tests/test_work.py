"""Work done for the tokens (work.py) and /api/work: commits, lines, files, tasks, before / after."""
import datetime
import json
import os
import tempfile
import unittest

from tests.test_end_to_end import PROJECT, SESSION, _assistant, _usage, _user, _write_jsonl
from token_report import i18n
from token_report import work
from token_report.dashboard import api
from token_report.transcripts import load

DAY = 24 * 60  # minutes
CWD = "/home/user/myproj"


def _edit(path, text):
    return ("Edit", {"file_path": path, "old_string": "x", "new_string": text})


def make_work(root):
    """day 1 (2026-09-01): a question with no change, a task with an edit and a commit, an amend;
    day 3: a task with a Write of 3 lines and a subagent commit; day 4: a question only"""
    _write_jsonl(os.path.join(root, PROJECT, SESSION + ".jsonl"), [
        _user(0, "what does app.py do?"),
        _assistant(1, "a1", _usage(write=10_000), tools=[("Read", {"file_path": CWD + "/app.py"})]),
        _user(5, "fix the login bug"),
        _assistant(6, "a2", _usage(cache_read=10_000, write=500),
                   tools=[_edit(CWD + "/app.py", "one\ntwo\n"), _edit(CWD + "/app.py", "three")]),
        _assistant(7, "a3", _usage(cache_read=10_500),
                   tools=[("Bash", {"command": "git add app.py && git commit -m 'Fix login'"})]),
        _user(10, "amend the message"),
        _assistant(11, "a4", _usage(cache_read=10_600),
                   tools=[("Bash", {"command": "git commit --amend -m 'Fix the login'"})]),
        _user(2 * DAY, "write the readme"),
        _assistant(2 * DAY + 1, "a5", _usage(write=12_000),
                   tools=[("Write", {"file_path": CWD + "/README.md", "content": "a\nb\nc"})]),
        _user(3 * DAY, "how are you?"),
        _assistant(3 * DAY + 1, "a6", _usage(write=12_000)),
    ])
    _write_jsonl(os.path.join(root, PROJECT, SESSION, "subagents", "agent-sub1.jsonl"), [
        _assistant(2 * DAY + 2, "s1", _usage(write=3_000), isSidechain=True,
                   tools=[("Bash", {"command": "cd /repo; git -C /repo commit -am wip"})]),
    ])


class CountTest(unittest.TestCase):
    def test_commit_commands(self):
        self.assertEqual(work.count_commits("git commit -m x"), 1)
        self.assertEqual(work.count_commits("git add . && git commit -m 'a; b'"), 1)
        self.assertEqual(work.count_commits("git -C /x commit -am y"), 1)
        self.assertEqual(work.count_commits("GIT_AUTHOR_NAME=a git commit -m z"), 1)
        self.assertEqual(work.count_commits("git commit --amend --no-edit"), 0)
        self.assertEqual(work.count_commits("git log --grep commit"), 0)
        self.assertEqual(work.count_commits('grep -n "git commit" file.py'), 0)
        self.assertEqual(work.count_commits(None), 0)

    def test_heredoc_and_alternatives(self):
        heredoc = "git commit -m \"$(cat <<'EOF'\nfix\n\ngit commit -m inner\nEOF\n)\""
        self.assertEqual(work.count_commits(heredoc), 1)
        self.assertEqual(work.count_commits("git commit -m a || git commit -m b"), 1)
        self.assertEqual(work.count_commits("git commit -m a && git commit -m b"), 2)


class CommitWarningTest(unittest.TestCase):
    def test_warning(self):
        i18n.set_lang("en")
        self.assertIsNone(work.commit_warning({"sessions": 2, "commits": 0}))  # too few to judge
        self.assertIsNone(work.commit_warning({"sessions": 10, "commits": 5}))
        self.assertIn("1 for 10", work.commit_warning({"sessions": 10, "commits": 1}))


class WorkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.join(cls.tmp.name, "projects")
        make_work(cls.root)
        cls.calls, cls.sessions = load(cls.root, None, None)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_units(self):
        totals = work.totals(work.work_units(self.calls, self.sessions))
        # commit counted, --amend not; the subagent's commit counts for the session
        self.assertEqual(totals["commits"], 2)
        self.assertEqual(totals["lines"], 2 + 1 + 3)  # two Edits and a Write
        self.assertEqual(totals["files"], 2)  # app.py on day 1, README.md on day 3
        # the question and "how are you" changed nothing; the amend prompt had no edit / commit
        self.assertEqual(totals["tasks"], 2)
        self.assertEqual(totals["sessions"], 1)

    def test_skill_called_by_slash_is_a_task(self):
        cmd = "<command-name>/koordynator</command-name><command-args>plan.md</command-args>"
        with tempfile.TemporaryDirectory() as root:
            _write_jsonl(os.path.join(root, PROJECT, SESSION + ".jsonl"), [
                _user(0, cmd),
                {"type": "attachment", "timestamp": "2026-09-01T10:02:00Z",
                    "attachment": {"type": "skill_listing", "content": "- koordynator: Runs plans.",
                                   "names": ["koordynator"]}},
                _assistant(3, "b1", _usage(write=5_000),
                           tools=[_edit(CWD + "/app.py", "one\ntwo")]),
            ])
            calls, sessions = load(root, None, None)
        self.assertEqual(work.totals(work.work_units(calls, sessions))["tasks"], 1)

    def test_coordinator_run_counts_one_task_per_agent(self):
        sub = [c for c in self.calls if c.is_subagent]
        main = [c for c in self.calls if not c.is_subagent]
        # a second executor run inside the same prompt: two tasks, not one
        import copy
        extra = copy.copy(sub[0])
        extra.file_key = extra.file_key[:2] + ("agent-sub2",)
        extra.time = sub[0].time + datetime.timedelta(minutes=1)
        units = work.work_units(main + sub + [extra], self.sessions)
        self.assertEqual(work.totals(units)["tasks"], 3)

    def test_api_split(self):
        store = api.DataStore(self.root)
        f = api.Filters(datetime.date(2026, 9, 1), datetime.date(2026, 9, 4))
        out = store.work({"split": ["2026-09-03"], "from": ["2026-09-01"], "to": ["2026-09-04"]})
        c = out["compare"]
        self.assertEqual(c["split"], "2026-09-03")
        self.assertFalse(c["auto"])
        b, a = c["before"], c["after"]
        self.assertEqual((b["from"], b["to"], b["days"]), ("2026-09-01", "2026-09-02", 2))
        self.assertEqual((a["from"], a["to"], a["days"]), ("2026-09-03", "2026-09-04", 2))
        self.assertEqual(b["work"], {"tasks": 1, "commits": 1, "lines": 3, "files": 1, "sessions": 1})
        self.assertEqual(a["work"], {"tasks": 1, "commits": 1, "lines": 3, "files": 1, "sessions": 0})
        self.assertEqual(b["work_per_day"]["tasks"], 0.5)
        self.assertTrue(b["uncertain"]["tasks"])
        self.assertAlmostEqual(b["weighted"] + a["weighted"], out["weighted"], delta=0.2)
        self.assertAlmostEqual(b["per_unit"]["tasks"], b["weighted"], delta=0.2)
        # the totals and series agree with the comparison
        self.assertEqual(out["totals"]["tasks"], 2)
        s = out["series"]
        self.assertEqual(len(s["keys"]), len(s["weighted"]))
        self.assertEqual(sum(s["work"]["tasks"]), 2)
        self.assertEqual(sum(s["work"]["lines"]), 6)
        # the same answer from the cache, and the halves of the period without a split
        self.assertIs(store.work_of(f, datetime.date(2026, 9, 3)), out)
        auto = store.work_of(f)["compare"]
        self.assertTrue(auto["auto"])
        self.assertEqual(auto["split"], "2026-09-03")

    def test_after_part_ends_at_last_day_with_data(self):
        out = api.DataStore(self.root).work({})["compare"]
        self.assertEqual(out["after"]["to"], "2026-09-04")  # not today, not the idle days after

    def _store(self, records):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        _write_jsonl(os.path.join(tmp.name, "projects", PROJECT, "s1.jsonl"), records)
        return api.DataStore(os.path.join(tmp.name, "projects"))

    def test_before_part_starts_at_first_call_of_the_filter(self):
        # (d) opus from day 0, sonnet only from day 2: "before" does not begin at the store's start
        store = self._store([
            _user(0, "a"), _assistant(1, "o1", _usage(write=1000)),
            _user(2 * DAY, "b"), _assistant(2 * DAY + 1, "s1", _usage(write=1000),
                                            model="claude-sonnet-5"),
            _user(4 * DAY, "c"), _assistant(4 * DAY + 1, "s2", _usage(write=1000),
                                            model="claude-sonnet-5")])
        out = store.work({"model": ["claude-sonnet-5"]})["compare"]
        self.assertEqual(out["before"]["from"], "2026-09-03")
        self.assertEqual(out["after"]["to"], "2026-09-05")

    def test_today_is_left_out_when_the_period_reaches_it(self):
        # (e) `to` = today: today's partial day is not part of the comparison, as without `to`
        now = datetime.datetime.now(datetime.timezone.utc)
        old = now - datetime.timedelta(days=3)

        def call(when, msg_id):
            rec = _assistant(0, msg_id, _usage(write=1000))
            rec["timestamp"] = when.isoformat().replace("+00:00", "Z")
            return rec
        store = self._store([call(old, "a1"), call(now, "a2")])
        today = datetime.date.today()
        for query in ({}, {"to": [today.isoformat()]}):
            out = store.work(query)["compare"]
            self.assertEqual(out["after"]["to"], (today - datetime.timedelta(days=1)).isoformat())
        self.assertTrue(any(k[2] == today for k in store._work))  # the day is part of the cache key

    def test_api_errors_and_private(self):
        store = api.DataStore(self.root, private=True)
        with self.assertRaises(api.FilterError):
            store.work({"split": ["03.09.2026"]})
        with self.assertRaises(api.FilterError):
            store.work({"nope": ["1"]})
        out = dict(store.work({}))
        out.pop("measures")  # the fixed definitions of the measures
        text = json.dumps(out)
        for secret in (CWD, "app.py", "README", "git", "login", "readme"):
            self.assertNotIn(secret, text)

    def test_overview_card(self):
        store = api.DataStore(self.root)
        out = store.endpoint("overview", {})
        self.assertEqual(out["work"]["tasks"], 2)
        self.assertAlmostEqual(out["work"]["per_task"], out["summary"]["weighted"] / 2, delta=0.2)


if __name__ == "__main__":
    unittest.main()
