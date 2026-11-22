"""Habit card: every area rated good / bad / na on synthetic data, the overall score, the
"do first" list, the JSON shape and the tips() texts the card shares."""
import datetime
import json
import unittest
from unittest import mock

from token_report import i18n
from token_report.habits import (AREA_KEYS, BAD, DO_FIRST, GOOD, NA, NEEDS_HOTSPOTS, WARN, Habit,
                                 habit_score, habits, habits_json)
from token_report.hotspots import InstructionFile, Item, ProjectHotspots
from token_report.naming import Namer
from token_report.waste import CHARS_PER_TOKEN
from token_report.stats import CAUSE_EXPIRED, CAUSE_MODEL, FEW_CALLS, RebuildEvent, Stats, aggregate
from token_report.tips import tips
from token_report.transcripts import Call, SessionMeta
from token_report.waste import Family

T0 = datetime.datetime(2026, 9, 1, 12, 0, tzinfo=datetime.timezone.utc)
PROJ = "-home-user-proj"
READ = ("Read", {"file_path": "/home/user/proj/app.py"})
USAGE = {"input_tokens": 100, "cache_read_input_tokens": 1000, "output_tokens": 50}


def make_call(i, model="claude-opus-5", tools=(), sub=False, session="s1", result_tokens=None):
    tool_map = {f"t{i}-{k}": tool for k, tool in enumerate(tools)}
    agent = "a1" if sub else None
    call = Call(T0 + datetime.timedelta(minutes=i), model, (PROJ, session), (PROJ, session, agent),
                agent, sub, usage=dict(USAGE), tools=tool_map)
    if result_tokens is not None:
        call.result_chars = {tid: round(result_tokens * CHARS_PER_TOKEN) for tid in tool_map}
    call._finish()
    return call


def calls_of(n=FEW_CALLS, **kw):
    return [make_call(i, **kw) for i in range(n)]


def stats_of(n=FEW_CALLS, weighted=1000.0):
    """a bare Stats of n calls and `weighted` weighted tokens that used the cache"""
    s = Stats(n_calls=n, weighted=weighted)
    s.tokens["cache_read"] = 1000
    return s


def card(stats, calls=(), **kw):
    return {h.key: h for h in habits(stats, list(calls), **kw)}


def area(key, stats, calls=(), **kw):
    return card(stats, calls, **kw)[key]


def aggregated(calls, sessions=None):
    sessions = sessions or {}
    return aggregate(calls, sessions, Namer(False), hotspots=False)


class _Case(unittest.TestCase):
    def setUp(self):
        i18n.set_lang("en")

    def assertStatus(self, habit, status):
        self.assertEqual(habit.status, status, f"{habit.key}: {habit.verdict}")


class GeneralTest(_Case):
    def test_every_area_in_order(self):
        self.assertEqual([h.key for h in habits(stats_of(), [])], list(AREA_KEYS))

    def test_few_calls_are_never_rated(self):
        s = stats_of(n=FEW_CALLS - 1)
        s.by_activity["read"].weighted = 900
        s.weighted_by_type["output"] = 900
        for h in habits(s, calls_of(FEW_CALLS - 1, tools=[READ])):
            with self.subTest(area=h.key):
                self.assertStatus(h, NA)
                self.assertIsNone(h.metric["value"])
                self.assertEqual(h.cost_weighted, 0.0)
                self.assertIn("Too little data", h.verdict)

    def test_without_hotspots_those_areas_are_na(self):
        s = stats_of()
        s.waste.bash_results = 10
        s.waste.skills.conversations = 1
        s.waste.skills.available = {"a": 10}
        out = card(s, calls_of(tools=[READ]), hotspots=False)
        for key in NEEDS_HOTSPOTS:
            self.assertStatus(out[key], NA)

    def test_polish(self):
        i18n.set_lang("pl")
        h = area("cache", stats_of(n=3))
        self.assertEqual(h.title, "Wygasły cache")
        self.assertIn("Za mało danych", h.verdict)


class AreaTest(_Case):
    def test_cache(self):
        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 1, 5.0
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 5.0
        s.rebuilds.by_cause[CAUSE_EXPIRED] = 1
        self.assertStatus(area("cache", s), GOOD)  # 0.5%

        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 2, 50.0
        s.rebuilds.waste_by_cause[CAUSE_MODEL] = 50.0
        s.rebuilds.by_cause[CAUSE_MODEL] = 2
        s.rebuilds.top = [RebuildEvent(50.0, T0, (PROJ, "s9", None), 30_000, 10.0, CAUSE_MODEL)]
        h = area("cache", s)
        self.assertStatus(h, BAD)  # 5% > REBUILD_WASTE_PCT
        self.assertEqual((h.metric, h.cost_weighted), ({"value": 5.0, "unit": "%"}, 50.0))
        self.assertIn("/model", h.actions[0])
        self.assertIn({"view": "session", "session": "s9"}, h.evidence)

        s = stats_of()
        s.tokens.clear()
        self.assertStatus(area("cache", s), NA)

    def test_long_context(self):
        s = stats_of()
        s.by_context["300k+"].weighted = 300.0
        h = area("long_context", s)
        self.assertStatus(h, BAD)
        self.assertAlmostEqual(h.cost_weighted, 200.0)  # 30% - 10% of 1000
        s.by_context["300k+"].weighted = 50.0
        h = area("long_context", s)
        self.assertStatus(h, GOOD)
        self.assertEqual(h.cost_weighted, 0.0)

    def test_bash_noise(self):
        s = stats_of()
        s.waste.bash_results, s.waste.noisy_weighted = 10, 20.0
        s.waste.families = [Family("git diff", unlimited=3)]
        h = area("bash_noise", s)
        self.assertStatus(h, BAD)
        self.assertIn("git diff", h.verdict)
        self.assertIn("--stat", h.actions[0])
        s.waste.families = [Family("./deploy_secret.sh", unlimited=3)]
        private = area("bash_noise", s, namer=Namer(True))
        self.assertNotIn("deploy_secret", private.verdict + " ".join(private.actions))
        s.waste.noisy_weighted = 1.0
        self.assertStatus(area("bash_noise", s), GOOD)
        s.waste.bash_results = 0
        self.assertStatus(area("bash_noise", s), NA)

    def test_model(self):
        calls = calls_of(tools=[READ])
        h = area("model", aggregated(calls), calls)
        self.assertStatus(h, BAD)
        self.assertEqual(h.metric["value"], 100.0)
        self.assertGreater(h.cost_weighted, 0)
        calls = calls_of(tools=[READ], model="claude-sonnet-5")
        h = area("model", aggregated(calls), calls)
        self.assertStatus(h, GOOD)
        self.assertEqual(h.cost_weighted, 0.0)
        calls = calls_of()  # text replies only: no simple activity
        self.assertStatus(area("model", aggregated(calls), calls), NA)

    def test_model_judges_whole_agents(self):
        mixed = calls_of(tools=[READ])  # a conversation that also does real work is not judged
        for call in mixed[::2]:
            call.tools = {"x": ("Edit", {"file_path": "/a", "old_string": "a", "new_string": "b"})}
            call._finish()
        simple_sub = calls_of(tools=[READ], sub=True)
        calls = mixed + simple_sub
        h = area("model", aggregated(calls), calls)
        self.assertEqual(h.metric["value"], 100.0)
        self.assertIn("1 agents", h.verdict)

    def test_overhead_ignores_continued_sessions(self):
        calls = []
        for n in range(3):  # sessions that start in the period: a context of about 1,100
            calls.append(make_call(n, session=f"s{n}"))
        late = make_call(9, session="old")  # began before the period: a large context already
        late.usage = dict(USAGE, cache_read_input_tokens=50_000)
        late._finish()
        calls.append(late)
        late2 = make_call(10, session="old2")
        late2.usage = dict(USAGE, cache_read_input_tokens=60_000)
        late2._finish()
        calls.append(late2)
        late3 = make_call(11, session="old3")
        late3.usage = dict(USAGE, cache_read_input_tokens=55_000)
        late3._finish()
        calls.append(late3)
        late4 = make_call(12, session="old4")
        late4.usage = dict(USAGE, cache_read_input_tokens=52_000)
        late4._finish()
        calls.append(late4)
        self.assertLess(aggregated(calls).overhead_tokens, 2_000)

    def test_skills(self):
        s = stats_of()
        s.overhead_tokens, s.overhead_weighted = 10_000.0, 100.0
        sk = s.waste.skills
        sk.conversations = 1
        sk.available = {f"sk{i}": 100 for i in range(6)}
        sk.used["sk0"] = 1
        h = area("skills", s)
        self.assertStatus(h, BAD)  # 5 of 6 unused
        self.assertAlmostEqual(h.cost_weighted, 5.0)  # 500 of 10k fixed tokens
        for i in range(1, 5):
            sk.used[f"sk{i}"] = 1
        self.assertStatus(area("skills", s), GOOD)  # 1 of 6
        sk.named["sk5"] = 2
        h = area("skills", s)
        self.assertStatus(h, WARN)
        self.assertIn("sk5", h.verdict)
        self.assertNotIn("sk5", area("skills", s, namer=Namer(True)).verdict)
        sk.conversations = 0
        self.assertStatus(area("skills", s), NA)

    def test_project_map(self):
        reads = calls_of(tools=[READ])
        s = stats_of()
        self.assertStatus(area("project_map", s, reads), GOOD)
        project = ProjectHotspots("/home/user/proj", files=[Item("lib/util.py", 6, 2, False)])
        s.hotspots = [project]
        h = area("project_map", s, reads)
        self.assertStatus(h, WARN)
        self.assertIn("util.py", h.verdict)
        project.instructions = [InstructionFile("CLAUDE.md", 300)]
        h = area("project_map", s, reads)
        self.assertStatus(h, BAD)
        self.assertIn("300", h.verdict)
        s.hotspots_hidden = True
        self.assertStatus(area("project_map", s, reads), NA)
        self.assertStatus(area("project_map", stats_of()), NA)  # no searching at all

    def test_rereads(self):
        s = stats_of()
        s.rereads.reads, s.rereads.repeats = 30, 10
        calls = [make_call(0, tools=[READ], result_tokens=1000)] + calls_of()[1:]
        h = area("rereads", s, calls)
        self.assertStatus(h, BAD)
        self.assertGreater(h.cost_weighted, 0)
        s.rereads.repeats = 1
        self.assertStatus(area("rereads", s), GOOD)
        s.rereads.reads = 5
        self.assertStatus(area("rereads", s), NA)

    def test_explore(self):
        calls = calls_of(tools=[READ])
        s = aggregated(calls)
        h = area("explore", s, calls)
        self.assertStatus(h, BAD)
        self.assertGreater(h.cost_weighted, 0)
        subs = calls_of(tools=[READ], sub=True)  # the same searching in a subagent is not judged
        s = aggregated(subs)
        h = area("explore", s, subs)
        self.assertStatus(h, GOOD)
        self.assertEqual(h.metric["value"], 0.0)

    def _output_calls(self, output_tokens, n=FEW_CALLS, **kw):
        calls = []
        for i in range(n):
            call = make_call(i, **kw)
            call.usage = dict(USAGE, output_tokens=output_tokens)
            call._finish()
            calls.append(call)
        return calls

    def test_output_is_per_request(self):
        # opus-5 output weighs 5, so 20k tokens x 5 = 100k weighted per call
        calls = self._output_calls(20_000, n=FEW_CALLS)
        s = stats_of(n=FEW_CALLS)
        s.turns = FEW_CALLS  # one call per request: 100k weighted per request
        self.assertStatus(area("output", s, calls), GOOD)
        s.turns = FEW_CALLS // 2  # 200k per request
        h = area("output", s, calls)
        self.assertStatus(h, BAD)
        self.assertEqual(h.metric["unit"], "tokens")
        self.assertAlmostEqual(h.metric["value"], 200_000)
        s.turns = 0
        self.assertStatus(area("output", s, calls), NA)

    def test_output_does_not_depend_on_the_rest_of_usage(self):
        calls = self._output_calls(20_000)
        s = stats_of(weighted=1000.0)
        s.turns = FEW_CALLS
        a = area("output", s, calls).metric["value"]
        s = stats_of(weighted=9_000_000.0)
        s.turns = FEW_CALLS
        self.assertEqual(area("output", s, calls).metric["value"], a)

    def test_output_split_and_actions(self):
        calls = self._output_calls(10_000, tools=[("Write", {"content": "x" * 10_500})])
        for c in calls:
            c.text_chars = 2_100
        s = stats_of()
        s.turns = FEW_CALLS
        with mock.patch("token_report.habits.concise_rule_found", return_value=False):
            h = area("output", s, calls)
        self.assertIn("visible text 10%", h.verdict)  # 2.1k chars = 1k of 10k output tokens
        self.assertIn("Write/Edit", h.verdict)
        self.assertTrue(any("targeted edits" in a for a in h.actions))
        self.assertTrue(any("shorter answers change little" in a for a in h.actions))

    def test_concise_rule_detection(self):
        import os
        import tempfile
        from token_report.habits import concise_rule_found
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "CLAUDE.md")
            self.assertFalse(concise_rule_found([path]))
            with open(path, "w") as f:
                f.write("- Concise replies: no preamble\n")
            self.assertTrue(concise_rule_found([path]))
            with open(path, "w") as f:
                f.write("- Odpowiadaj zwięźle\n")
            self.assertTrue(concise_rule_found([path]))

    def test_overhead(self):
        s = stats_of()
        s.overhead_tokens, s.overhead_weighted = 60_000.0, 120.0
        h = area("overhead", s)
        self.assertStatus(h, BAD)
        self.assertAlmostEqual(h.cost_weighted, 70.0)  # the 35k above 25k of 60k
        s.overhead_tokens = 10_000.0
        self.assertStatus(area("overhead", s), GOOD)
        s.overhead_tokens = 0.0
        self.assertStatus(area("overhead", s), NA)

    def test_big_results(self):
        calls = [make_call(0, tools=[READ], result_tokens=10_000)] + calls_of()[1:]
        h = area("big_results", aggregated(calls), calls)
        self.assertStatus(h, BAD)
        self.assertAlmostEqual(h.cost_weighted, 10_000 * (1.25 + 0.1 * (FEW_CALLS - 1)))
        self.assertIn("Read", h.verdict)
        # a /compact right after the result: no later call re-reads it
        sessions = {(PROJ, "s1"): SessionMeta(PROJ, compactions=[
            (T0 + datetime.timedelta(seconds=30), (PROJ, "s1", None))])}
        h = area("big_results", aggregated(calls, sessions), calls, sessions=sessions)
        self.assertAlmostEqual(h.cost_weighted, 10_000 * 1.25)
        calls = [make_call(0, tools=[READ], result_tokens=100)] + calls_of()[1:]
        self.assertStatus(area("big_results", aggregated(calls), calls), GOOD)
        calls = calls_of()
        self.assertStatus(area("big_results", aggregated(calls), calls), NA)

    def test_subagents(self):
        calls = calls_of(tools=[READ])
        h = area("subagents", aggregated(calls), calls)
        self.assertStatus(h, BAD)  # all the searching in the main conversation
        self.assertGreater(h.cost_weighted, 0)
        calls = [make_call(i, tools=[READ], sub=i % 2 == 0) for i in range(FEW_CALLS)]
        self.assertStatus(area("subagents", aggregated(calls), calls), GOOD)
        calls = [make_call(0, tools=[READ])] + calls_of()[1:]  # searching ~3% of usage
        h = area("subagents", aggregated(calls), calls)
        self.assertStatus(h, GOOD)
        self.assertEqual(h.cost_weighted, 0.0)
        calls = calls_of()
        self.assertStatus(area("subagents", aggregated(calls), calls), NA)


def _habit(key, status, cost):
    return Habit(key, key, status, {"value": 1.0, "unit": "%"}, {}, cost, "", "", [f"do {key}"])


class ScoreTest(_Case):
    def test_score_range_and_weights(self):
        self.assertIsNone(habit_score([_habit("a", NA, 0)]).score)
        self.assertEqual(habit_score([_habit("a", GOOD, 0), _habit("b", NA, 0)]).score, 100)
        self.assertEqual(habit_score([_habit("a", BAD, 5)]).score, 0)
        costly_bad = habit_score([_habit("a", GOOD, 0), _habit("b", BAD, 1000)]).score
        cheap_bad = habit_score([_habit("a", GOOD, 1000), _habit("b", BAD, 0)]).score
        self.assertLess(costly_bad, 50)
        self.assertGreater(cheap_bad, 50)
        for sc in (costly_bad, cheap_bad):
            self.assertTrue(0 <= sc <= 100)

    def test_do_first_sorted_by_cost(self):
        items = [_habit("a", WARN, 10), _habit("b", BAD, 300), _habit("c", GOOD, 900),
                 _habit("d", WARN, 500), _habit("e", BAD, 0), _habit("f", NA, 0)]
        sc = habit_score(items)
        self.assertEqual([h.key for h in sc.do_first], ["d", "b", "a"])
        self.assertEqual(len(sc.do_first), DO_FIRST)
        self.assertEqual(sc.counts, {BAD: 2, WARN: 2, GOOD: 1, NA: 1})

    def test_json(self):
        calls = calls_of(tools=[READ])
        s = stats_of(weighted=sum(c.weighted for c in calls) / 0.4)  # searching is 40% of usage
        s.by_activity["read"].weighted = 400.0
        s.weighted_by_type["output"] = 300.0
        data = json.loads(json.dumps(habits_json(habits(s, calls), s.weighted)))
        self.assertEqual([h["key"] for h in data["habits"]], list(AREA_KEYS))
        self.assertTrue(0 <= data["score"] <= 100)
        self.assertEqual(data["do_first"][0]["key"], "explore")
        self.assertEqual(data["do_first"][0]["cost_pct"], 25.0)
        explore = next(h for h in data["habits"] if h["key"] == "explore")
        self.assertEqual(explore["thresholds"], {"good": 15, "bad": 25, "unit": "%",
                                                 "higher_is_better": False})
        self.assertEqual(explore["status_name"], "bad")


class TipsTextTest(_Case):
    """the sentences moved to shared functions: tips() says exactly what it said before"""

    def _stats(self):
        s = stats_of()
        s.by_context["300k+"].weighted = 300.0
        s.by_activity["read"].weighted = 400.0
        s.by_model["claude-opus-5"].weighted = 900.0
        return s

    def test_english(self):
        self.assertEqual(tips(self._stats()), [
            "Long conversations: calls with more than 200k of context are 30% of usage, and each "
            "of them weighs more than a call in a short conversation. Start unrelated tasks with "
            "/clear and shorten long work with /compact.",
            "Searching and reading code is 40% of usage. Name concrete files or functions in your "
            "request, describe the project layout in CLAUDE.md, and hand broad searches to a "
            "subagent (e.g. \"use a subagent to find…\"). Its working reads stay out of the main "
            "conversation; only the result comes back.",
            "90% of usage is claude-opus-5. A cheaper model (e.g. Sonnet) uses the limit several "
            "times slower, so pick it via /model for simple tasks."])

    def test_polish(self):
        i18n.set_lang("pl")
        self.assertEqual(tips(self._stats())[1],
                         "Szukanie i czytanie kodu to 40% zużycia. Wskazuj w prośbie konkretne "
                         "pliki lub funkcje, opisz strukturę projektu w CLAUDE.md, a szerokie "
                         "przeszukiwanie zlecaj subagentowi (np. „użyj subagenta, żeby znalazł…”). "
                         "Jego robocze odczyty nie trafiają do głównej rozmowy, wraca tylko wynik.")


if __name__ == "__main__":
    unittest.main()
