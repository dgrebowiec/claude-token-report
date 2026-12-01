"""Habit card: every area rated good / bad / na on synthetic data, the overall score, the
"do first" list, the JSON shape and the tips() texts the card shares."""
import datetime
import json
import math
import random
import unittest
from unittest import mock

from token_report import habits as habits_module, i18n
from token_report.habits import (AREA_KEYS, BAD, DO_FIRST, GOOD, MINOR, NA, NEEDS_HOTSPOTS, WARN,
                                 Habit, _cost_status, conclusion_text, habit_score, habits,
                                 habits_json, status_name)
from token_report.hotspots import InstructionFile, Item, ProjectHotspots
from token_report.tips import COST_GOOD_PCT
from token_report.naming import Namer
from token_report.pricing import price_for
from token_report.waste import (CHARS_PER_TOKEN, NOISY_TOKENS, ToolResult, Waste, find_waste,
                                iter_tool_results, result_weight)
from token_report.stats import CAUSE_BG_WAIT, CAUSE_COMPACT, CAUSE_EXPIRED, CAUSE_MODEL, CAUSE_SUB_EXPIRED, FEW_CALLS, RebuildEvent, Stats, aggregate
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
    # the rules of every area are tested on small synthetic data without the minimum sample
    # (MIN_SAMPLE); MinSampleTest checks the minimum itself
    MIN_SAMPLE_OFF = True

    def setUp(self):
        i18n.set_lang("en")
        if self.MIN_SAMPLE_OFF:
            patch = mock.patch.dict(habits_module.MIN_SAMPLE, clear=True)
            patch.start()
            self.addCleanup(patch.stop)

    def assertStatus(self, habit, status):
        self.assertEqual(habit.status, status, f"{habit.key}: {habit.verdict}")


class GeneralTest(_Case):
    def test_every_area_in_order(self):
        self.assertEqual([h.key for h in habits(stats_of(), [])], list(AREA_KEYS))

    def test_few_calls_are_still_rated(self):
        # the status is a cost share, exact at any size: a narrowed range of a session is rated
        s = stats_of(n=FEW_CALLS - 1)
        s.by_activity["read"].weighted = 900
        s.weighted_by_type["output"] = 900
        out = habits(s, calls_of(FEW_CALLS - 1, tools=[READ]))
        self.assertTrue(any(h.status != NA for h in out))

    def test_no_calls_are_not_rated(self):
        for h in habits(stats_of(n=0), []):
            with self.subTest(area=h.key):
                self.assertStatus(h, NA)
                self.assertIsNone(h.metric["value"])
                self.assertEqual(h.cost_weighted, 0.0)

    def test_few_flag_in_json(self):
        s = stats_of(n=3)
        data = habits_json(habits(s, calls_of(3)), s.weighted, 3)
        self.assertTrue(data["few"])
        self.assertFalse(habits_json([], 1.0, FEW_CALLS)["few"])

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
        h = area("cache", stats_of(n=0))
        self.assertEqual(h.title, "Wygasły cache")
        self.assertIn("Brak wywołań", h.verdict)


class AreaTest(_Case):
    def test_cache(self):
        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 1, 5.0
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 5.0
        s.rebuilds.by_cause[CAUSE_EXPIRED] = 1
        self.assertStatus(area("cache", s), MINOR)  # 0.5%

        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 2, 60.0
        s.rebuilds.waste_by_cause[CAUSE_MODEL] = 60.0
        s.rebuilds.by_cause[CAUSE_MODEL] = 2
        s.rebuilds.top = [RebuildEvent(60.0, T0, (PROJ, "s9", None), 30_000, 10.0, CAUSE_MODEL)]
        h = area("cache", s)
        self.assertStatus(h, BAD)  # 6% of usage > COST_BAD_PCT
        self.assertEqual((h.metric, h.cost_weighted), ({"value": 6.0, "unit": "%"}, 60.0))
        self.assertIn("/model", h.actions[0])
        self.assertIn({"view": "session", "session": "s9"}, h.evidence)

        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 1, 30.0  # 3%: between the limits
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 30.0
        s.rebuilds.by_cause[CAUSE_EXPIRED] = 1
        self.assertStatus(area("cache", s), WARN)
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 20.0  # exactly COST_GOOD_PCT is already "needs work"
        self.assertStatus(area("cache", s), WARN)
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 50.0  # exactly COST_BAD_PCT is still "needs work"
        self.assertStatus(area("cache", s), WARN)

    def test_cache_only_compact_rebuilds_cost_nothing(self):
        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 3, 400.0
        s.rebuilds.waste_by_cause[CAUSE_COMPACT] = 400.0
        s.rebuilds.by_cause[CAUSE_COMPACT] = 3
        h = area("cache", s)
        self.assertStatus(h, GOOD)
        self.assertEqual(h.cost_weighted, 0.0)

    def test_cache_main_conversation_pause_costs(self):
        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 2, 150.0
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 50.0
        s.rebuilds.waste_by_cause[CAUSE_SUB_EXPIRED] = 100.0
        s.rebuilds.by_cause[CAUSE_EXPIRED] = 1
        s.rebuilds.by_cause[CAUSE_SUB_EXPIRED] = 1
        h = area("cache", s)
        self.assertEqual(h.cost_weighted, 50.0)
        self.assertEqual(h.detail["value"], 1)

    def test_cache_verdict_names_background_wait(self):
        for lang, text in (("en", "background task"), ("pl", "zadanie w tle")):
            i18n.set_lang(lang)
            s = stats_of()
            s.rebuilds.count, s.rebuilds.waste = 3, 150.0
            s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 50.0
            s.rebuilds.waste_by_cause[CAUSE_BG_WAIT] = 100.0
            s.rebuilds.by_cause[CAUSE_EXPIRED] = 1
            s.rebuilds.by_cause[CAUSE_BG_WAIT] = 2
            self.assertIn(text, area("cache", s).verdict)
            s.rebuilds.by_cause[CAUSE_EXPIRED] = 0
            s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 0.0
            s.rebuilds.count = 2
            self.assertIn(text, area("cache", s).verdict)

    def test_cache_tip_ignores_compact_waste(self):
        s = stats_of(weighted=1000.0)
        s.rebuilds.count, s.rebuilds.waste = 3, 400.0
        s.rebuilds.waste_by_cause[CAUSE_COMPACT] = 400.0
        s.rebuilds.by_cause[CAUSE_COMPACT] = 3
        self.assertFalse([x for x in tips(s) if "Wygasły cache" in x or "Expired cache" in x])
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 400.0
        s.rebuilds.by_cause[CAUSE_EXPIRED] = 1
        self.assertTrue([x for x in tips(s) if "Wygasły cache" in x or "Expired cache" in x])

        s = stats_of()
        s.tokens.clear()
        self.assertStatus(area("cache", s), NA)

    def test_cache_verdict_decimal_comma_follows_language(self):
        def verdict():
            s = stats_of()
            s.rebuilds.count, s.rebuilds.waste = 2, 120.0  # 12.0% of usage
            s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 120.0
            s.rebuilds.by_cause[CAUSE_EXPIRED] = 2
            return area("cache", s).verdict
        self.assertIn("12.0%", verdict())
        i18n.set_lang("pl")
        v = verdict()
        self.assertIn("12,0%", v)
        self.assertNotIn("12.0%", v)

    def test_long_context_counts_the_part_above_the_limit(self):
        long_usage = {"input_tokens": 100, "cache_read_input_tokens": 399_900, "output_tokens": 50}
        calls = calls_of()
        for call in calls:
            call.usage = dict(long_usage)
            call._finish()
        self.assertEqual(calls[0].context, 400_000)
        # 200k of the 400k context is the limit: 1/2 of the input side is "above" it, output is not
        expected = sum(0.5 * (c.weighted - c.weighted_by_type["output"]) for c in calls)
        s = stats_of(weighted=expected * 100 / 6)
        h = area("long_context", s, calls)
        self.assertAlmostEqual(h.cost_weighted, expected)
        self.assertStatus(h, BAD)  # 6%
        self.assertAlmostEqual(h.metric["value"], 6.0)
        self.assertIn("200k", h.why + h.verdict)
        self.assertNotIn("150k", h.why + h.verdict)
        s.weighted = expected * 100 / 1
        self.assertStatus(area("long_context", s, calls), MINOR)  # 1%
        short = calls_of()  # context ~1.1k: nothing above the limit
        h = area("long_context", s, short)
        self.assertEqual(h.cost_weighted, 0.0)
        # subagent calls are not counted
        subs = calls_of(sub=True)
        for call in subs:
            call.usage = dict(long_usage)
            call._finish()
        self.assertEqual(area("long_context", s, subs).cost_weighted, 0.0)

    def test_bash_noise(self):
        s = stats_of()
        s.waste.bash_results, s.waste.noisy_weighted, s.waste.noisy_excess_weighted = 10, 90.0, 60.0
        s.waste.families = [Family("git diff", unlimited=3)]
        h = area("bash_noise", s)
        self.assertStatus(h, BAD)
        self.assertIn("git diff", h.verdict)
        self.assertIn("--stat", h.actions[0])
        self.assertIn("9.0%", h.verdict)  # all noisy results ...
        self.assertIn("above the", h.verdict)
        self.assertIn("6.0%", h.verdict)  # ... and the part above the threshold
        s.waste.families = [Family("./deploy_secret.sh", unlimited=3)]
        private = area("bash_noise", s, namer=Namer(True))
        self.assertNotIn("deploy_secret", private.verdict + " ".join(private.actions))
        s.waste.noisy_excess_weighted = 1.0  # the whole noisy weight does not decide, only the excess
        self.assertStatus(area("bash_noise", s), MINOR)
        self.assertAlmostEqual(area("bash_noise", s).detail["value"], 9.0)
        s.waste.bash_results = 0
        self.assertStatus(area("bash_noise", s), NA)

    def test_model(self):
        calls = calls_of(tools=[READ])
        h = area("model", aggregated(calls), calls)
        self.assertStatus(h, BAD)
        self.assertEqual(h.detail["value"], 100.0)
        self.assertGreater(h.cost_weighted, 0)
        calls = calls_of(tools=[READ], model="claude-sonnet-5")
        h = area("model", aggregated(calls), calls)
        self.assertStatus(h, GOOD)
        self.assertEqual(h.cost_weighted, 0.0)
        calls = calls_of()  # text replies only: no simple activity
        self.assertStatus(area("model", aggregated(calls), calls), NA)
        calls = calls_of(tools=[READ], model="claude-opus-5-5")
        h = area("model", aggregated(calls), calls)
        self.assertIn("2×", " ".join(h.actions) + h.why)

    def test_big_results_private_mcp(self):
        mcp = ("mcp__secretsrv__dump", {})
        calls = [make_call(0, tools=[mcp], result_tokens=10_000)] + calls_of()[1:]
        h = area("big_results", aggregated(calls), calls)
        self.assertIn("secretsrv", h.verdict)
        h = area("big_results", aggregated(calls), calls, namer=Namer(True))
        self.assertNotIn("secretsrv", h.verdict)
        self.assertIn("mcp-1", h.verdict)

    def test_model_judges_whole_agents(self):
        mixed = calls_of(tools=[READ])  # a conversation that also does real work is not judged
        for call in mixed[::2]:
            call.tools = {"x": ("Edit", {"file_path": "/a", "old_string": "a", "new_string": "b"})}
            call._finish()
        simple_sub = calls_of(tools=[READ], sub=True)
        calls = mixed + simple_sub
        h = area("model", aggregated(calls), calls)
        self.assertEqual(h.detail["value"], 100.0)
        self.assertIn("of their usage: 1.", h.verdict)

    def test_model_names_the_agent_type_with_the_biggest_saving(self):
        small = calls_of(tools=[READ], sub=True)
        big = calls_of(tools=[READ], sub=True)
        for c in small:
            c.agent_type, c.file_key = "analityk-x", ("f", "small")
        for c in big:
            c.agent_type, c.file_key = "Explore", ("f", "big")
        for c in small[len(small) // 2:]:
            c.weighted = 0.0
        h = area("model", aggregated(small + big), small + big)
        self.assertIn("Explore", h.verdict)
        self.assertIn("fetches data or judges it", h.verdict)
        base = area("model", aggregated(small + big), small + big)
        self.assertEqual(h.cost_weighted, base.cost_weighted)
        h = area("model", aggregated(small + big), small + big, namer=Namer(True))
        self.assertIn("Explore", h.verdict)

    def test_overhead_counts_only_real_starts(self):
        def meta(call, first=None, continued=False):
            m = SessionMeta(PROJ)
            m.first_calls[call.file_key] = first or call.time
            if continued:
                m.continued.add(call.file_key)
            return m

        starts = [make_call(n, session=f"s{n}") for n in range(3)]  # first call ever: ~1,100
        sessions = {c.session_key: meta(c) for c in starts}
        self.assertEqual(aggregated(starts, sessions).overhead_tokens, 1100)
        # began before the range (its first call ever is earlier) and a continuation after /compact
        old = make_call(9, session="old")
        old.usage = dict(USAGE, cache_read_input_tokens=50_000)
        old._finish()
        sessions[old.session_key] = meta(old, first=old.time - datetime.timedelta(hours=5))
        cont = make_call(10, session="cont")
        cont.usage = dict(USAGE, cache_read_input_tokens=60_000)
        cont._finish()
        sessions[cont.session_key] = meta(cont, continued=True)
        stats = aggregated(starts + [old, cont], sessions)
        self.assertEqual(stats.overhead_tokens, 1100)
        # no conversation starts in the range: 0, the habit is "na" with a reason
        stats = aggregated([old, cont], sessions)
        self.assertEqual((stats.overhead_tokens, stats.overhead_weighted), (0.0, 0.0))
        stats.n_calls = FEW_CALLS
        h = area("overhead", stats, [old, cont])
        self.assertStatus(h, NA)
        self.assertIn("no conversation starts", h.verdict)
        # unknown session metadata is not a start either
        self.assertEqual(aggregated(starts, {}).overhead_tokens, 0)

    def test_overhead_cost_sets_the_status(self):
        s = stats_of()
        s.overhead_tokens, s.overhead_weighted = 60_000.0, 100.0  # 5/6 of it above the good limit
        h = area("overhead", s)
        self.assertStatus(h, BAD)  # 100 x 35k/60k = 58 = 5.8%
        self.assertEqual(h.detail["value"], 60_000.0)
        self.assertAlmostEqual(h.metric["value"], 100 * 35 / 60 / 10)  # of 1000 weighted
        s.overhead_weighted = 60.0
        self.assertStatus(area("overhead", s), WARN)  # 3.5%
        s.overhead_weighted = 20.0
        self.assertStatus(area("overhead", s), MINOR)  # 1.2%

    def test_skills(self):
        calls = calls_of()
        s = stats_of()
        sk = s.waste.skills
        sk.conversations = 1
        sk.available = {f"sk{i}": 100 for i in range(6)}
        sk.listings = {(PROJ, "s1"): dict(sk.available)}
        sk.used["sk0"] = 1
        # cost: the 5 unused descriptions (500 tokens) re-read in every call, whatever the overhead
        cost = sum(min(1.0, 500 / c.context) * c.weighted_by_type["cache_read"] for c in calls)
        self.assertGreater(cost, 0)
        for share, status in ((6, BAD), (3, WARN), (1, MINOR)):
            s.weighted = cost * 100 / share
            h = area("skills", s, calls)
            self.assertStatus(h, status)
            self.assertAlmostEqual(h.cost_weighted, cost)
        s.weighted = cost * 100 / 6
        for i in range(1, 5):
            sk.used[f"sk{i}"] = 1
        h = area("skills", s, calls)  # 1 of 6 unused: a smaller cost, the same rule
        self.assertAlmostEqual(h.cost_weighted, cost / 5)
        self.assertStatus(h, MINOR)
        sk.named["sk5"] = 2
        self.assertIn("sk5", area("skills", s, calls).verdict)
        self.assertNotIn("sk5", area("skills", s, calls, namer=Namer(True)).verdict)
        sk.conversations = 0
        self.assertStatus(area("skills", s, calls), NA)

    def test_project_map(self):
        reads = calls_of(tools=[READ])
        s = stats_of()
        self.assertStatus(area("project_map", s, reads), GOOD)
        project = ProjectHotspots("/home/user/proj", files=[Item("lib/util.py", 6, 2, False)])
        s.hotspots = [project]
        h = area("project_map", s, reads)
        self.assertStatus(h, MINOR)
        self.assertIn("util.py", h.verdict)
        project.instructions = [InstructionFile("CLAUDE.md", 300)]
        h = area("project_map", s, reads)
        self.assertStatus(h, MINOR)  # no cost to count: never above "minor"
        self.assertEqual(h.thresholds["rating"], "ratio")
        self.assertIn("300", h.verdict)
        s.hotspots_hidden = True
        self.assertStatus(area("project_map", s, reads), NA)
        self.assertStatus(area("project_map", stats_of()), NA)  # no searching at all

    def test_rereads(self):
        s = stats_of()
        s.rereads.reads, s.rereads.repeats = 30, 10
        s.rereads.repeat_ids = {"t0-0"}
        calls = [make_call(0, tools=[READ], result_tokens=1000)] + calls_of()[1:]
        h = area("rereads", s, calls)
        self.assertStatus(h, BAD)
        self.assertGreater(h.cost_weighted, 0)
        s.rereads.repeats = 1
        self.assertStatus(area("rereads", s), GOOD)
        s.rereads.reads = 0
        self.assertStatus(area("rereads", s), NA)  # fewer than REREAD_MIN_READS: MinSampleTest

    def test_rereads_cost_is_the_weight_of_the_repeated_results(self):
        # one big repeated Read among many small first reads: not average * share of repeats
        calls = [make_call(i, tools=[READ], result_tokens=100) for i in range(1, FEW_CALLS)]
        big = make_call(0, tools=[READ], result_tokens=20000)
        calls.insert(0, big)
        s = stats_of(weighted=10 ** 9)
        s.rereads.reads, s.rereads.repeats = 30, 10
        s.rereads.repeat_ids = {"t0-0"}
        res = next(r for r in iter_tool_results(calls) if r.tool_id == "t0-0")
        expected = result_weight(res.tokens, res)
        self.assertGreater(expected, 0)
        self.assertAlmostEqual(area("rereads", s, calls).cost_weighted, expected)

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
        self.assertEqual(h.metric["unit"], "%")
        self.assertEqual(h.detail["unit"], "tokens")
        self.assertAlmostEqual(h.detail["value"], 200_000)
        s.turns = 0
        self.assertStatus(area("output", s, calls), NA)

    def test_output_total_over_threshold_while_parts_under(self):
        # 15k output x 5 = 75k per call; main 75k + subagent 75k per request = 150k > 100k
        calls = self._output_calls(15_000, n=FEW_CALLS)
        s = stats_of(n=FEW_CALLS)
        s.turns = FEW_CALLS // 2
        h = area("output", s, calls)
        f = h.detail["value"]
        self.assertGreater(f, 100_000)
        self.assertIn("exceeds", h.verdict)
        self.assertIn("subagents 0)", h.verdict)
        self.assertNotIn("does not exceed", h.verdict)
        self.assertStatus(h, BAD)

    def test_output_is_not_rated_with_a_model_filter(self):
        calls = self._output_calls(20_000, n=FEW_CALLS)
        s = stats_of(n=FEW_CALLS)
        s.turns = FEW_CALLS // 2
        h = area("output", s, calls, by_model=True)
        self.assertStatus(h, NA)
        self.assertIn("With a model filter the requests cannot be attributed", h.verdict)

    def test_output_does_not_depend_on_the_rest_of_usage(self):
        calls = self._output_calls(20_000)
        s = stats_of(weighted=1000.0)
        s.turns = FEW_CALLS
        a = area("output", s, calls).detail["value"]
        s = stats_of(weighted=9_000_000.0)
        s.turns = FEW_CALLS
        self.assertEqual(area("output", s, calls).detail["value"], a)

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
        self.assertIn("shorter answers change little", h.verdict)
        self.assertFalse(any("shorter answers change little" in a for a in h.actions))
        self.assertIn("The per-request total", h.verdict)

    def test_thinking_advice_is_an_estimate(self):
        calls = self._output_calls(10_000)
        for c in calls:
            c.text_chars = 2_100
        s = stats_of()
        s.turns = FEW_CALLS
        with mock.patch("token_report.habits.concise_rule_found", return_value=False):
            h = area("output", s, calls)
        self.assertTrue(h.actions[0].startswith("Thinking is the biggest part of the output. This is an estimate"), h.actions)

    def test_concise_rule_detection(self):
        import os
        import tempfile
        from token_report.habits import concise_rule_found
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "CLAUDE.md")
            self.assertFalse(concise_rule_found([path]))
            with open(path, "w", encoding="utf-8") as f:
                f.write("- Concise replies: no preamble\n")
            self.assertTrue(concise_rule_found([path]))
            with open(path, "w", encoding="utf-8") as f:
                f.write("- Odpowiadaj zwięźle\n")
            self.assertTrue(concise_rule_found([path]))
            with open(path, "w", encoding="utf-8") as f:
                f.write("- krótko opisz kroki\n- briefly describe the plan\n")
            self.assertFalse(concise_rule_found([path]))
            os.mkdir(os.path.join(d, "proj"))
            with open(os.path.join(d, "proj", "CLAUDE.md"), "w", encoding="utf-8") as f:
                f.write("Keep replies short: concise answers only\n")
            self.assertFalse(concise_rule_found([path]))
            self.assertTrue(concise_rule_found([path], cwds=[os.path.join(d, "proj")]))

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
        # only the part above BIG_RESULT_TOKENS counts
        self.assertAlmostEqual(h.cost_weighted, 5_000 * (1.25 + 0.1 * (FEW_CALLS - 2)))
        self.assertEqual(h.detail["value"], 1)
        self.assertIn("Read", h.verdict)
        # a /compact right after the result: no later call writes or re-reads it
        sessions = {(PROJ, "s1"): SessionMeta(PROJ, compactions=[
            (T0 + datetime.timedelta(seconds=30), (PROJ, "s1", None))])}
        h = area("big_results", aggregated(calls, sessions), calls, sessions=sessions)
        self.assertAlmostEqual(h.cost_weighted, 0.0)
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


class HeadlineTest(_Case):
    def test_headline_is_the_cost_and_the_ratio_is_the_detail(self):
        calls = calls_of(tools=[READ])
        s = aggregated(calls)
        out = card(s, calls)
        for key, h in out.items():
            if h.status == NA:
                continue
            with self.subTest(area=key):
                if key == "project_map":
                    self.assertEqual(h.thresholds["rating"], "ratio")
                    self.assertEqual(h.metric["unit"], "count")
                    continue
                self.assertEqual(h.thresholds, {"minor": 0.1, "good": 2, "bad": 5, "unit": "%",
                                                "higher_is_better": False, "rating": "cost"})
                self.assertEqual(h.metric["unit"], "%")
                self.assertAlmostEqual(h.metric["value"], 100 * h.cost_weighted / s.weighted)
                data = h.to_json(s.weighted)
                self.assertEqual(data["metric"]["value"], data["cost_pct"])
                self.assertTrue(data["cost_rule"])
                self.assertTrue(data["detail"]["label"])
        model = out["model"]
        self.assertEqual(model.detail["value"], 100.0)  # the old ratio
        self.assertLess(model.metric["value"], 100.0)  # the headline is the saving
        na = area("cache", stats_of(n=0))
        self.assertIsNone(na.metric["value"])

    def test_overhead_cost_excludes_the_skills_card(self):
        calls = calls_of()
        s = stats_of()
        s.overhead_tokens, s.overhead_weighted = 60_000.0, 120_000.0
        plain = area("overhead", s, calls)
        self.assertAlmostEqual(plain.cost_weighted, 70_000.0)
        sk = s.waste.skills
        sk.conversations = 1
        sk.available = {f"sk{i}": 100 for i in range(6)}
        sk.listings = {(PROJ, "s1"): dict(sk.available)}
        sk.used["sk0"] = 1
        skills_cost = area("skills", s, calls).cost_weighted
        self.assertGreater(skills_cost, 0)
        self.assertAlmostEqual(area("overhead", s, calls).cost_weighted, 70_000.0 - skills_cost)
        # without the project map the skill usage still counts: the same overhead cost
        self.assertAlmostEqual(area("overhead", s, calls, hotspots=False).cost_weighted,
                               70_000.0 - skills_cost)
        # never below zero
        sk.available = {f"sk{i}": 10_000_000 for i in range(6)}
        sk.listings = {(PROJ, "s1"): dict(sk.available)}
        s.overhead_weighted = 120.0
        self.assertEqual(area("overhead", s, calls).cost_weighted, 0.0)


class ResultWeightTest(_Case):
    def test_re_read_uses_the_model_cache_read_price(self):
        # Opus 5: input 5, cache read 0.50 ($/M); Opus 5.5: input 4, cache read 0.20;
        # the next call writes the result, the 9 after it read it again
        def weight(model, later=10):
            call = make_call(0, model=model)
            return result_weight(1000, ToolResult(call, 0, "Read", {}, 1000, later))
        for model in ("claude-opus-5", "claude-opus-5-5"):
            p_in, _o, p_read = price_for(model)
            self.assertAlmostEqual(weight(model), 1000 * (p_in * 1.25 + p_read * 9) / 5.0)
        self.assertAlmostEqual(weight("claude-opus-5"), 1000 * (1.25 + 0.9))
        self.assertAlmostEqual(weight("claude-opus-5-5"), 1000 * (1.0 + 0.36))
        self.assertLess(weight("claude-opus-5-5"), weight("claude-opus-5"))
        self.assertEqual(weight("claude-opus-5", 0), 0.0)

    def _bash_calls(self):
        calls = [make_call(0, tools=[("Bash", {"command": "git diff"})], result_tokens=3000)]
        return calls + calls_of()[1:]

    def test_later_stops_at_the_next_compact(self):
        calls = self._bash_calls()
        later = lambda sessions: next(r.later for r in iter_tool_results(calls, sessions) if r.tokens)
        self.assertEqual(later(None), FEW_CALLS - 1)
        sessions = {(PROJ, "s1"): SessionMeta(PROJ, compactions=[
            (T0 + datetime.timedelta(minutes=3, seconds=30), (PROJ, "s1", None))])}
        self.assertEqual(later(sessions), 3)  # calls 1, 2, 3 come before the /compact

    def test_bash_noise_is_bounded_by_the_compact_and_counts_the_excess(self):
        calls = self._bash_calls()
        w = find_waste(calls, {})
        model = calls[0].model
        self.assertAlmostEqual(w.noisy_weighted, 3000 * (1.25 + 0.1 * (FEW_CALLS - 2)))
        self.assertAlmostEqual(w.noisy_excess_weighted,
                               (3000 - NOISY_TOKENS) * (1.25 + 0.1 * (FEW_CALLS - 2)))
        sessions = {(PROJ, "s1"): SessionMeta(PROJ, compactions=[
            (T0 + datetime.timedelta(seconds=30), (PROJ, "s1", None))])}
        w = find_waste(calls, sessions)
        # the /compact comes before the next call: nothing re-reads (or even writes) the result
        self.assertAlmostEqual(w.noisy_weighted, 0.0)
        self.assertAlmostEqual(w.noisy_excess_weighted, 0.0)


def _habit(key, status, cost):
    return Habit(key, key, status, {"value": 1.0, "unit": "%"}, {}, cost, "", "", [f"do {key}"])


class ScoreTest(_Case):
    def test_score_formula(self):
        self.assertIsNone(habit_score([_habit("a", NA, 0)], 100.0).score)
        self.assertIsNone(habit_score([], 100.0).score)
        self.assertEqual(habit_score([_habit("a", GOOD, 0), _habit("b", NA, 50)], 100.0).score, 100)
        # S = 22% -> 100 * e^(-22/25) = 41.5 -> 41; "na" does not count
        items = [_habit("a", BAD, 12), _habit("b", WARN, 7), _habit("c", MINOR, 3), _habit("d", NA, 40)]
        self.assertEqual(habit_score(items, 100.0).score, 41)
        self.assertEqual(habit_score([_habit("a", BAD, 1000)], 100.0).score, 0)  # rounds to 0, never < 0
        self.assertGreater(100 * math.exp(-1000 / habits_module.SCORE_TAU), 0)
        self.assertEqual(habit_score([_habit("a", BAD, 5)], 0.0).score, 100)  # no total: no loss

    def test_cases_from_the_verification(self):
        s = lambda *items: habit_score(list(items), 100.0).score  # noqa: E731
        a = s(_habit("a", BAD, 7), _habit("b", GOOD, 0))
        b = s(_habit("a", BAD, 7), _habit("b", MINOR, 1.9))
        c = s(_habit("a", BAD, 7), _habit("b", WARN, 4.9))
        self.assertGreaterEqual(a, b)
        self.assertGreaterEqual(b, c)
        self.assertGreater(a, c)

    def test_higher_cost_never_raises_the_score(self):
        rnd = random.Random(7)
        total = 1000.0
        for _ in range(300):
            items = [_habit(f"k{i}", rnd.choice((GOOD, MINOR, WARN, BAD, NA)), rnd.uniform(0, 80))
                     for i in range(rnd.randint(1, 8))]
            i = rnd.randrange(len(items))
            if items[i].status == NA:
                continue
            before = habit_score(items, total).score
            more = items[i].cost_weighted + rnd.uniform(0, 200)
            # the status follows the cost share, as in the card (it may get worse)
            items[i] = _habit(items[i].key, _cost_status(more, total), more)
            self.assertLessEqual(habit_score(items, total).score, before)

    def test_do_first_sorted_by_cost(self):
        items = [_habit("a", WARN, 10), _habit("b", BAD, 300), _habit("c", GOOD, 900),
                 _habit("d", WARN, 500), _habit("e", BAD, 0), _habit("f", NA, 0)]
        sc = habit_score(items, 1000.0)
        self.assertEqual([h.key for h in sc.do_first], ["d", "b", "a"])
        self.assertEqual(len(sc.do_first), DO_FIRST)
        self.assertEqual(sc.counts, {BAD: 2, WARN: 2, MINOR: 0, GOOD: 1, NA: 1})

    def test_do_first_fallback_to_minor(self):
        items = [_habit("a", MINOR, 10), _habit("b", GOOD, 900), _habit("c", MINOR, 50),
                 _habit("d", MINOR, 30), _habit("e", MINOR, 20)]
        sc = habit_score(items, 1000.0)
        self.assertEqual([h.key for h in sc.do_first], ["c", "d", "e"])  # no bad/warn: minor ones
        items.append(_habit("f", WARN, 1))
        self.assertEqual([h.key for h in habit_score(items, 1000.0).do_first], ["f"])  # minor not mixed in

    def test_thresholds_of_the_cost_share(self):
        for share, status in ((0.05, GOOD), (0.5, MINOR), (3, WARN), (6, BAD)):
            self.assertEqual(_cost_status(share, 100.0), status, share)
        self.assertEqual(_cost_status(0.1, 100.0), MINOR)  # exactly MINOR_MIN_PCT
        self.assertEqual(_cost_status(0.0, 0.0), GOOD)

    def test_small_sample_conclusion_is_indicative(self):
        # the card of one session: the call count is its only guard (no minimum of conversations)
        s = stats_of(n=13)
        s.by_activity["read"].weighted = 900
        s.weighted_by_type["output"] = 900
        out = habits(s, calls_of(13, tools=[READ]), min_sample=False)
        bad = [h for h in out if h.status == BAD]
        self.assertTrue(bad)
        for h in bad:
            self.assertNotIn("start here", h.conclusion)
            self.assertIn("The sample is small (13 calls)", h.conclusion)
        self.assertNotIn("start here", conclusion_text(BAD, 6.0, few_calls=13))
        self.assertIn("The sample is small", conclusion_text(WARN, 3.0, few_calls=13))
        # enough calls: the text as before
        self.assertIn("Start here.", conclusion_text(BAD, 6.0, few_calls=None))
        for h in habits(stats_of(n=FEW_CALLS), calls_of(FEW_CALLS, tools=[READ]), min_sample=False):
            self.assertNotIn("The sample is small", h.conclusion)
        # a card of a range relies on MIN_SAMPLE instead: no "small sample" text there
        for h in habits(s, calls_of(13, tools=[READ])):
            self.assertNotIn("The sample is small", h.conclusion)

    def test_warn_conclusion_shows_cost_good_pct(self):
        self.assertIn(f"From {COST_GOOD_PCT}% it is", conclusion_text(WARN, 3.0))

    def test_conclusion_by_status(self):
        self.assertEqual(conclusion_text(NA, 0.0), "")
        self.assertEqual(conclusion_text(GOOD, 0.0), "Fine: nothing to change here.")
        self.assertIn("costs only 0.5% of usage", conclusion_text(MINOR, 0.5))
        self.assertIn("cannot be counted", conclusion_text(MINOR, 0.0, has_cost=False))
        self.assertIn("costs 3.0% of usage", conclusion_text(WARN, 3.0))
        self.assertIn("costs 6.0% of usage", conclusion_text(BAD, 6.0))
        i18n.set_lang("pl")
        try:
            self.assertEqual(conclusion_text(GOOD, 0.0), "W porządku: nic tu nie trzeba zmieniać.")
            self.assertIn("kosztuje tylko 0,5% zużycia", conclusion_text(MINOR, 0.5))
            self.assertIn("kosztu nie da się policzyć", conclusion_text(MINOR, 0.0, has_cost=False))
            self.assertIn("Do poprawy: kosztuje 3,0% zużycia", conclusion_text(WARN, 3.0))
            self.assertIn("Źle: kosztuje 6,0% zużycia", conclusion_text(BAD, 6.0))
            self.assertEqual(status_name(MINOR), "drobne")
        finally:
            i18n.set_lang("en")

    def test_json_carries_the_conclusion(self):
        s = stats_of()
        s.rebuilds.count, s.rebuilds.waste = 1, 5.0
        s.rebuilds.waste_by_cause[CAUSE_EXPIRED] = 5.0
        s.rebuilds.by_cause[CAUSE_EXPIRED] = 1
        h = area("cache", s)
        self.assertEqual(h.status, MINOR)
        data = h.to_json(s.weighted)
        self.assertEqual(data["status_name"], status_name(MINOR))
        self.assertIn("0.5%", data["conclusion"])
        self.assertEqual(data["thresholds"]["minor"], 0.1)

    def test_json(self):
        calls = calls_of(tools=[READ])
        s = stats_of(weighted=sum(c.weighted for c in calls) / 0.4)  # searching is 40% of usage
        s.by_activity["read"].weighted = 400.0
        s.weighted_by_type["output"] = 300.0
        data = json.loads(json.dumps(habits_json(habits(s, calls), s.weighted)))
        self.assertEqual([h["key"] for h in data["habits"]], list(AREA_KEYS))
        self.assertTrue(0 <= data["score"] <= 100)
        explore = next(h for h in data["habits"] if h["key"] == "explore")
        self.assertEqual(explore["cost_pct"], 25.0)
        self.assertEqual(data["do_first"][0]["cost_pct"],
                         max(h["cost_pct"] for h in data["habits"]))
        self.assertEqual(explore["thresholds"], {"minor": 0.1, "good": 2, "bad": 5, "unit": "%",
                                                 "higher_is_better": False, "rating": "cost"})
        self.assertEqual(explore["metric"], {"value": 25.0, "unit": "%"})
        self.assertEqual(explore["detail"]["unit"], "%")
        self.assertIn("15%", explore["cost_rule"])
        for h in data["habits"]:
            self.assertTrue(h["cost_rule"], h["key"])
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
            "Searching and reading code in the main conversation is 40% of usage. Name concrete files or functions in your "
            "request, describe the project layout in CLAUDE.md, and hand broad searches to a "
            "subagent (e.g. “use a subagent to find…”). Its working reads stay out of the main "
            "conversation. Only the result comes back.",
            "90% of usage is claude-opus-5. A cheaper model (Sonnet) uses up the limit about 2× "
            "more slowly, and Haiku much more slowly still. Pick it via /model for simple tasks."])

    def test_polish(self):
        i18n.set_lang("pl")
        self.assertEqual(tips(self._stats())[1],
                         "Szukanie i czytanie kodu w głównej rozmowie to 40% zużycia. Wskazuj w prośbie konkretne "
                         "pliki lub funkcje, opisz strukturę projektu w CLAUDE.md, a szerokie "
                         "przeszukiwanie zlecaj subagentowi (np. „użyj subagenta, żeby znalazł…”). "
                         "Jego robocze odczyty nie trafiają do głównej rozmowy, wraca tylko wynik.")


class ExploreTipTest(_Case):
    """one definition of searching: the main conversation only, as on the card"""

    def _stats(self, main_pct, sub_pct):
        s = stats_of()  # weighted 1000
        s.by_activity["read"].weighted = (main_pct + sub_pct) * 10.0
        s.by_activity_sub["read"].weighted = sub_pct * 10.0
        return s

    def _tip(self, s):
        return [x for x in tips(s) if "Searching and reading code" in x]

    def test_main_small_subagents_large_no_tip(self):
        s = self._stats(10, 50)
        self.assertEqual(self._tip(s), [])
        self.assertNotEqual(area("explore", s).status, BAD)

    def test_no_delegation_advice_when_subagents_do_their_share(self):
        tip = self._tip(self._stats(30, 70))
        self.assertEqual(len(tip), 1)
        self.assertIn("30% of usage", tip[0])
        self.assertNotIn("subagent", tip[0])

    def test_delegation_advice_when_subagents_do_little(self):
        tip = self._tip(self._stats(30, 5))
        self.assertEqual(len(tip), 1)
        self.assertIn("subagent", tip[0])

    def test_no_tip_at_card_threshold(self):
        self.assertEqual(self._tip(self._stats(17, 0)), [])


if __name__ == "__main__":
    unittest.main()


class SkillsPerConversationTest(_Case):
    """the unused skills' cost uses the skill list of each call's own conversation"""

    def _data(self):
        listing = lambda *names: {n: 400 for n in names}  # noqa: E731
        sessions = {(PROJ, "s1"): SessionMeta(PROJ, skills=listing("a", "b", "c")),
                    (PROJ, "s2"): SessionMeta(PROJ, skills=listing("a"))}
        calls = [make_call(i, session=s) for s in ("s1", "s2") for i in range(FEW_CALLS)]
        stats = aggregate(calls, sessions, Namer(False), hotspots=False)
        stats.waste = find_waste(calls, sessions)
        return calls, stats

    def test_cost_is_per_conversation_and_below_the_summed_lists(self):
        calls, stats = self._data()
        sk = stats.waste.skills
        tokens = int(400 / CHARS_PER_TOKEN)
        self.assertEqual((sk.unused_tokens_of((PROJ, "s1")), sk.unused_tokens_of((PROJ, "s2"))),
                         (3 * tokens, tokens))
        self.assertEqual(sk.mean_unused_tokens(), 2 * tokens)
        self.assertEqual(sk.unused_tokens(), 3 * tokens)  # the union, what the old cost used
        h = area("skills", stats, calls, hotspots=True)
        reads = sum(c.weighted_by_type.get("cache_read", 0.0) for c in calls)
        ctx = calls[0].context
        expected = (3 * tokens + tokens) / ctx * reads / 2
        union = 3 * tokens / ctx * reads
        self.assertAlmostEqual(h.cost_weighted, expected)
        self.assertLess(h.cost_weighted, union)

    def test_trend_card_rates_the_overhead_like_the_habit_card(self):
        from token_report.dashboard.trends import card_of
        calls, stats = self._data()
        sessions = {(PROJ, "s1"): SessionMeta(PROJ, skills={"a": 4000, "b": 4000}),
                    (PROJ, "s2"): SessionMeta(PROJ, skills={"a": 4000})}
        full = aggregate(calls, sessions, Namer(False), hotspots=True)
        want = {h.key: h for h in habits(full, calls, sessions, Namer(False), hotspots=True)}
        got = {h.key: h for h in card_of(calls, sessions, Namer(False)).areas}
        self.assertIn("overhead", got)
        self.assertEqual(got["overhead"].cost_weighted, want["overhead"].cost_weighted)
        self.assertEqual(got["overhead"].status, want["overhead"].status)


class MinSampleTest(_Case):
    """the minimum sample of every area (MIN_SAMPLE): below it the area is "na" — no cost in the
    score, no advice — and the card says how much data there is"""
    MIN_SAMPLE_OFF = False

    @staticmethod
    def _long_calls(sessions, n=FEW_CALLS + 5):
        """n main-conversation calls with a 250k context, spread over `sessions` conversations"""
        out = []
        for i in range(n):
            call = Call(T0 + datetime.timedelta(minutes=i), "claude-opus-5", (PROJ, f"s{i % sessions}"),
                        (PROJ, f"s{i % sessions}", None), None, False,
                        usage={"input_tokens": 100, "cache_read_input_tokens": 250_000,
                               "output_tokens": 50})
            call._finish()
            out.append(call)
        return out

    def test_one_long_conversation_in_a_day_is_not_rated(self):
        # the audit case: a day with over FEW_CALLS calls, the long context from one conversation
        calls = self._long_calls(1)
        h = area("long_context", aggregated(calls), calls)
        self.assertStatus(h, NA)
        self.assertEqual((h.cost_weighted, h.actions, h.metric["value"]), (0.0, [], None))
        self.assertEqual(h.conclusion, "Not enough data: 1 conversation (needs ≥ 3).")
        # the same calls in three conversations: rated
        calls = self._long_calls(3)
        self.assertStatus(area("long_context", aggregated(calls), calls), BAD)

    def test_session_card_skips_the_conversation_minimum(self):
        calls = self._long_calls(1)
        self.assertStatus(area("long_context", aggregated(calls), calls, min_sample=False), BAD)

    def test_every_conversation_area_needs_three_conversations(self):
        conv = [k for k, units in habits_module.MIN_SAMPLE.items()
                if (habits_module.CONVERSATIONS, 3) in units]
        self.assertEqual(set(conv), set(AREA_KEYS) - {"skills"})
        calls = self._long_calls(2)
        for h in habits(aggregated(calls), calls, hotspots=False):
            if h.key in conv:
                self.assertStatus(h, NA)
        calls = self._long_calls(3)
        for h in habits(aggregated(calls), calls, hotspots=False):
            if h.key in conv:
                self.assertFalse(h.verdict.startswith("Not enough data"), h.key)

    @staticmethod
    def _three(n=3, **kw):
        """n calls, one per conversation (main conversations for the minimum of conversations)"""
        return [make_call(i, session=f"s{i}", **kw) for i in range(n)]

    def test_bash_results(self):
        s = stats_of()
        s.waste.bash_results = 19
        h = area("bash_noise", s, self._three())
        self.assertStatus(h, NA)
        self.assertIn("19 Bash results (needs ≥ 20)", h.verdict)
        s.waste.bash_results = 20
        self.assertNotEqual(area("bash_noise", s, self._three()).status, NA)
        # enough results, but from two conversations: still a single-conversation picture
        h = area("bash_noise", s, self._three(2))
        self.assertIn("2 conversations (needs ≥ 3)", h.verdict)
        # the card of one session needs only the results
        self.assertNotEqual(area("bash_noise", s, self._three(1), min_sample=False).status, NA)

    def test_tool_results(self):
        for n, rated in ((19, False), (20, True)):
            calls = self._three(n, tools=[READ], result_tokens=100)
            h = area("big_results", stats_of(), calls)
            self.assertEqual(h.status != NA, rated, h.verdict)
        self.assertIn("19 non-Bash tool results (needs ≥ 20)", area(
            "big_results", stats_of(), self._three(19, tools=[READ], result_tokens=100)).verdict)
        one = [make_call(i, tools=[READ], result_tokens=100) for i in range(25)]  # one conversation
        self.assertStatus(area("big_results", stats_of(), one), NA)
        self.assertNotEqual(area("big_results", stats_of(), one, min_sample=False).status, NA)

    def test_file_reads(self):
        s = stats_of()
        s.rereads.reads, s.rereads.repeats = 19, 1
        h = area("rereads", s, self._three())
        self.assertStatus(h, NA)
        self.assertIn("19 file reads (needs ≥ 20)", h.verdict)
        h = area("rereads", s, self._three(1), min_sample=False)  # a session: the reads still count
        self.assertIn("19 file reads (needs ≥ 20)", h.verdict)
        s.rereads.reads = 20
        self.assertStatus(area("rereads", s, self._three()), GOOD)

    def test_skill_conversations(self):
        s = stats_of()
        s.waste.skills.available = {"a": 10}
        s.waste.skills.conversations = 2
        h = area("skills", s)
        self.assertStatus(h, NA)
        self.assertIn("2 conversations with a skill listing (needs ≥ 3)", h.verdict)
        s.waste.skills.conversations = 3
        self.assertNotEqual(area("skills", s).status, NA)

    def test_skills_session_card_is_not_rated(self):
        s = stats_of()
        s.waste.skills.available = {"a": 10}
        s.waste.skills.conversations = 1
        h = area("skills", s, min_sample=False)
        self.assertStatus(h, NA)
        self.assertIn("Rated for a period, not for one conversation", h.verdict)
        self.assertNotIn("Not enough data", h.verdict)
        s.waste.skills.conversations = 5
        self.assertNotIn("Rated for a period", area("skills", s).verdict)

    def test_own_reason_wins_and_score_skips_na(self):
        # an area that is "na" for its own reason keeps it
        self.assertIn("no Bash results", area("bash_noise", stats_of()).verdict)
        calls = self._long_calls(1)
        items = habits(aggregated(calls), calls, hotspots=False)
        data = habits_json(items, 1.0, len(calls))
        self.assertEqual(data["areas"], len(AREA_KEYS))
        self.assertEqual(data["rated"], sum(1 for h in items if h.status != NA))
        self.assertLess(data["rated"], data["areas"])
        self.assertNotIn("long_context", [x["key"] for x in data["do_first"]])

    def test_polish_plural(self):
        i18n.set_lang("pl")
        C = habits_module.CONVERSATIONS
        self.assertEqual(habits_module.sample_text(C, 1, 3), "Za mało danych: 1 rozmowa (potrzeba ≥ 3).")
        self.assertEqual(habits_module.sample_text(C, 2, 3), "Za mało danych: 2 rozmowy (potrzeba ≥ 3).")
        self.assertEqual(habits_module.sample_text(C, 0, 3), "Za mało danych: 0 rozmów (potrzeba ≥ 3).")
        self.assertIn("12 wyników poleceń Bash",
                      habits_module.sample_text(habits_module.BASH_RESULTS, 12, 20))
        self.assertIn("2 odczyty plików", habits_module.sample_text(habits_module.FILE_READS, 2, 20))

    def test_trend_and_habits_rate_a_week_alike(self):
        from token_report.dashboard.trends import card_of
        for n in (1, 3):
            calls = self._long_calls(n)
            sessions = {(PROJ, f"s{k}"): SessionMeta(PROJ) for k in range(n)}
            full = aggregate(calls, sessions, Namer(False), hotspots=True)
            want = {h.key: h.status for h in habits(full, calls, sessions, Namer(False))}
            got = {h.key: h.status for h in card_of(calls, sessions, Namer(False)).areas}
            self.assertTrue(got)
            for key, status in got.items():
                self.assertEqual(status, want[key], f"{key} with {n} conversations")
            self.assertEqual(got["long_context"], NA if n == 1 else BAD)
