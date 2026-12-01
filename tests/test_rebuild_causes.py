"""Why an expired cache was rewritten, turns per request, fixed overhead and cache lifetime."""
import datetime
import unittest

from token_report.naming import Namer
from token_report.pricing import cache_rewrite_waste
from token_report.stats import (CAUSE_BG_WAIT, CAUSE_COMPACT, CAUSE_EXPIRED, CAUSE_MODEL, CAUSE_OTHER,
                                CAUSE_SUB_EXPIRED, aggregate, iter_rebuilds)
from token_report.transcripts import Call, Prompt, SessionMeta

T0 = datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.timezone.utc)
KEY = ("proj", "s1")
BIG = 200_000


def _call(minutes, cache_read=0, cache_write=0, one_hour=False, model="claude-opus-5",
          agent=None):
    usage = {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": cache_read,
             "cache_creation_input_tokens": cache_write,
             "cache_creation": {"ephemeral_1h_input_tokens": cache_write if one_hour else 0,
                                "ephemeral_5m_input_tokens": 0 if one_hour else cache_write}}
    call = Call(time=T0 + datetime.timedelta(minutes=minutes), model=model, session_key=KEY,
                file_key=KEY + (agent,), agent_id=agent, is_subagent=agent is not None,
                usage=usage)
    call._finish()
    return call


class RebuildCausesTest(unittest.TestCase):
    def _causes(self, calls, meta=None):
        stats = aggregate(calls, {KEY: meta or SessionMeta("proj")}, Namer(False),
                          hotspots=False)
        return stats, stats.rebuilds.by_cause

    def test_model_change(self):
        calls = [_call(0, cache_write=BIG, one_hour=True),
                 _call(1, cache_read=BIG),
                 _call(2, cache_write=BIG, one_hour=True, model="claude-sonnet-5")]
        _stats, causes = self._causes(calls)
        self.assertEqual(causes[CAUSE_MODEL], 1)

    def test_compaction_between_calls(self):
        meta = SessionMeta("proj")
        meta.compactions.append((T0 + datetime.timedelta(minutes=1, seconds=30), KEY + (None,)))
        calls = [_call(0, cache_write=BIG, one_hour=True),
                 _call(1, cache_read=BIG),
                 _call(2, cache_write=BIG, one_hour=True)]
        _stats, causes = self._causes(calls, meta)
        self.assertEqual(causes[CAUSE_COMPACT], 1)

    def test_pause_longer_than_one_hour_cache(self):
        calls = [_call(0, cache_write=BIG, one_hour=True),
                 _call(70, cache_write=BIG, one_hour=True)]
        _stats, causes = self._causes(calls)
        self.assertEqual(causes[CAUSE_EXPIRED], 1)

    def test_gap_within_or_past_cache_lifetime(self):
        calls = [_call(0, cache_write=BIG, one_hour=True),
                 _call(30, cache_write=BIG, one_hour=True),  # 1 h cache: still alive
                 _call(31, cache_read=BIG),
                 _call(39, cache_write=BIG, one_hour=True)]  # 8 min < 1 h
        stats, _causes = self._causes(calls)
        self.assertEqual(stats.rebuilds.by_ttl_gap, {"within": 2})
        calls = [_call(0, cache_write=BIG), _call(8, cache_write=BIG)]
        stats, _causes = self._causes(calls)
        self.assertEqual(stats.rebuilds.by_ttl_gap, {"past": 1})

    def test_pause_longer_than_five_minute_cache(self):
        calls = [_call(0, cache_write=BIG),
                 _call(8, cache_write=BIG)]
        _stats, causes = self._causes(calls)
        self.assertEqual(causes[CAUSE_EXPIRED], 1)

    def test_short_pause_means_the_start_changed(self):
        calls = [_call(0, cache_write=BIG, one_hour=True),
                 _call(30, cache_write=BIG, one_hour=True)]
        _stats, causes = self._causes(calls)
        self.assertEqual(causes[CAUSE_OTHER], 1)

    def test_pause_inside_a_subagent_is_its_own_cause(self):
        calls = [_call(0, cache_write=BIG, agent="a1"),
                 _call(7, cache_write=BIG, agent="a1")]
        _stats, causes = self._causes(calls)
        self.assertEqual(causes[CAUSE_SUB_EXPIRED], 1)
        self.assertEqual(causes[CAUSE_EXPIRED], 0)

    def test_new_content_is_not_counted_as_waste(self):
        prev = _call(0, cache_read=100_000 - 10)
        call = _call(10, cache_read=10_000 - 10, cache_write=110_000)
        self.assertEqual((prev.context, call.context), (100_000, 120_000))
        (_c, _p, _gap, waste, _ttl), = iter_rebuilds([prev, call])
        full = cache_rewrite_waste(call.tokens, call.model)
        self.assertAlmostEqual(waste, full * 90_000 / 110_000)

    def test_a_cache_hit_with_a_big_write_is_not_a_rebuild(self):
        prev = _call(0, cache_read=100_000 - 10)
        call = _call(10, cache_read=100_000 - 10, cache_write=150_000)
        self.assertEqual(list(iter_rebuilds([prev, call])), [])

    def test_compaction_of_another_file_is_not_the_cause(self):
        meta = SessionMeta("proj")
        t = T0 + datetime.timedelta(minutes=1, seconds=30)
        meta.compactions.append((t, KEY + ("a1",)))  # the subagent compacted
        calls = [_call(0, cache_write=BIG, one_hour=True), _call(1, cache_read=BIG),
                 _call(2, cache_write=BIG, one_hour=True)]
        _stats, causes = self._causes(calls, meta)
        self.assertEqual(causes[CAUSE_COMPACT], 0)
        self.assertEqual(causes[CAUSE_OTHER], 1)
        # and the other way round
        meta = SessionMeta("proj")
        meta.compactions.append((t, KEY + (None,)))
        sub = [_call(0, cache_write=BIG, agent="a1"), _call(1, cache_read=BIG, agent="a1"),
               _call(2, cache_write=BIG, agent="a1")]
        _stats, causes = self._causes(sub, meta)
        self.assertEqual(causes[CAUSE_COMPACT], 0)

    def test_timeline_uses_compactions_of_the_same_file_only(self):
        from token_report.dashboard.api import _timeline_calls
        meta = SessionMeta("proj")
        t = T0 + datetime.timedelta(minutes=1, seconds=30)
        meta.compactions.append((t, KEY + ("a1",)))
        calls = [_call(0, cache_write=BIG, one_hour=True), _call(1, cache_read=BIG),
                 _call(2, cache_write=BIG, one_hour=True)]
        rows = _timeline_calls(calls, meta, Namer(False))
        self.assertEqual(rows[2]["rebuild"]["cause"], CAUSE_OTHER)
        meta.compactions[:] = [(t, KEY + (None,))]
        rows = _timeline_calls(calls, meta, Namer(False))
        self.assertEqual(rows[2]["rebuild"]["cause"], CAUSE_COMPACT)

    def test_bg_wait_only_notification_in_the_pause(self):
        meta = SessionMeta("proj", prompts=[Prompt(T0 + datetime.timedelta(minutes=65), "notif", "done")])
        calls = [_call(0, cache_write=BIG, one_hour=True),
                 _call(70, cache_write=BIG, one_hour=True)]
        stats, causes = self._causes(calls, meta)
        self.assertEqual(causes[CAUSE_BG_WAIT], 1)
        self.assertEqual(causes[CAUSE_EXPIRED], 0)
        self.assertEqual(stats.rebuilds.waste_by_cause[CAUSE_BG_WAIT], stats.rebuilds.waste)

    def test_bg_wait_with_a_request_is_expired(self):
        for kind in ("prompt", "skill_command"):
            meta = SessionMeta("proj", prompts=[Prompt(T0 + datetime.timedelta(minutes=65), "notif", "x"),
                                                Prompt(T0 + datetime.timedelta(minutes=66), kind, "y")])
            calls = [_call(0, cache_write=BIG, one_hour=True),
                     _call(70, cache_write=BIG, one_hour=True)]
            _stats, causes = self._causes(calls, meta)
            self.assertEqual(causes[CAUSE_EXPIRED], 1, kind)
            self.assertEqual(causes[CAUSE_BG_WAIT], 0, kind)

    def test_bg_wait_in_a_subagent_is_expired_sub(self):
        meta = SessionMeta("proj", prompts=[Prompt(T0 + datetime.timedelta(minutes=65), "notif", "x")])
        calls = [_call(0, cache_write=BIG, agent="a1"), _call(70, cache_write=BIG, agent="a1")]
        _stats, causes = self._causes(calls, meta)
        self.assertEqual(causes[CAUSE_SUB_EXPIRED], 1)
        self.assertEqual(causes[CAUSE_BG_WAIT], 0)

    def test_bg_wait_in_cache_json_timeline_and_outside_avoidable(self):
        from token_report.dashboard.api import _timeline_calls, cache_json
        from token_report.tips import avoidable_count, avoidable_waste
        meta = SessionMeta("proj", prompts=[Prompt(T0 + datetime.timedelta(minutes=65), "notif", "x")])
        calls = [_call(0, cache_write=BIG, one_hour=True), _call(70, cache_write=BIG, one_hour=True)]
        stats, _c = self._causes(calls, meta)
        row = {c["key"]: c for c in cache_json(stats)["rebuilds"]["by_cause"]}["bg_wait"]
        self.assertEqual(row["count"], 1)
        self.assertTrue(row["name"])
        self.assertEqual(avoidable_waste(stats.rebuilds), 0)
        self.assertEqual(avoidable_count(stats.rebuilds), 0)
        rows = _timeline_calls(calls, meta, Namer(False))
        self.assertEqual(rows[1]["rebuild"]["cause"], CAUSE_BG_WAIT)

    def test_cache_json_avoidable_pct_is_the_habit_card_cost(self):
        from token_report.dashboard.api import cache_json
        from token_report.tips import avoidable_waste
        from token_report.formatting import pct
        calls = [_call(0, cache_write=BIG, one_hour=True), _call(1, cache_read=BIG),
                 _call(70, cache_write=BIG, one_hour=True)]
        stats, _c = self._causes(calls)
        rb = cache_json(stats)["rebuilds"]
        self.assertGreater(rb["avoidable_pct"], 0)
        self.assertAlmostEqual(rb["avoidable_pct"], pct(avoidable_waste(stats.rebuilds), stats.weighted), 2)


class TurnsAndOverheadTest(unittest.TestCase):
    def test_turns_count_typed_prompts_only(self):
        meta = SessionMeta("proj", prompts=[Prompt(T0, "prompt", "a"),
                                            Prompt(T0, "notif", "b"),
                                            Prompt(T0, "prompt", "c")])
        calls = [_call(0, cache_write=BIG, one_hour=True), _call(1, cache_read=BIG)]
        stats = aggregate(calls, {KEY: meta}, Namer(False), hotspots=False)
        self.assertEqual(stats.turns, 2)

    def test_turns_outside_the_span_are_not_counted(self):
        day = T0.astimezone().date()
        old = T0 - datetime.timedelta(days=10)
        meta = SessionMeta("proj", prompts=[Prompt(old, "prompt", "a"), Prompt(T0, "prompt", "b")])
        calls = [_call(0, cache_write=BIG, one_hour=True)]
        stats = aggregate(calls, {KEY: meta}, Namer(False), hotspots=False, span=(day, None))
        self.assertEqual(stats.turns, 1)
        stats = aggregate(calls, {KEY: meta}, Namer(False), hotspots=False)
        self.assertEqual(stats.turns, 2)

    def test_a_request_near_midnight_counts_for_its_local_day_everywhere(self):
        from token_report.periods import local_day
        late = datetime.datetime(2026, 9, 1, 23, 59, 30).astimezone()
        after = late + datetime.timedelta(minutes=1)
        self.assertEqual(local_day(late), datetime.date(2026, 9, 1))
        self.assertEqual(local_day(after), datetime.date(2026, 9, 2))
        meta = SessionMeta("proj", prompts=[Prompt(late, "prompt", "a"), Prompt(after, "prompt", "b")])
        calls = [_call(0, cache_write=BIG, one_hour=True)]
        for span, turns in (((datetime.date(2026, 9, 1),) * 2, 1),
                            ((datetime.date(2026, 9, 2),) * 2, 1),
                            ((datetime.date(2026, 9, 1), datetime.date(2026, 9, 2)), 2)):
            stats = aggregate(calls, {KEY: meta}, Namer(False), hotspots=False, span=span)
            self.assertEqual(stats.turns, turns)

    def test_overhead_is_the_first_call_context(self):
        calls = [_call(0, cache_write=40_000, one_hour=True),
                 _call(1, cache_read=40_000)]
        meta = SessionMeta("proj")
        meta.first_calls[calls[0].file_key] = calls[0].time  # the conversation starts here
        stats = aggregate(calls, {KEY: meta}, Namer(False), hotspots=False)
        self.assertEqual(stats.overhead_tokens, 40_010)
        self.assertGreater(stats.overhead_weighted, 0)
        # narrowed to the second call: that is not the start of the conversation
        stats = aggregate(calls[1:], {KEY: meta}, Namer(False), hotspots=False)
        self.assertEqual((stats.overhead_tokens, stats.overhead_weighted), (0.0, 0.0))

    def test_cache_lifetime_per_session(self):
        calls = [_call(0, cache_write=BIG, one_hour=True), _call(1, cache_read=BIG)]
        stats = aggregate(calls, {KEY: SessionMeta("proj")}, Namer(False), hotspots=False)
        self.assertEqual(stats.ttl_sessions["1h"], 1)

    def test_cache_lifetime_main_and_subagents_apart(self):
        sub = _call(2, cache_write=BIG)  # a subagent writes 5 min
        sub.is_subagent, sub.agent_id, sub.file_key = True, "a1", KEY + ("a1",)
        calls = [_call(0, cache_write=BIG, one_hour=True), _call(1, cache_read=BIG), sub]
        stats = aggregate(calls, {KEY: SessionMeta("proj")}, Namer(False), hotspots=False)
        self.assertEqual(stats.ttl_main["1h"], 1)
        self.assertEqual(stats.ttl_sub["5m"], 1)
        self.assertEqual(stats.ttl_main["mixed"] + stats.ttl_sub["mixed"], 0)


if __name__ == "__main__":
    unittest.main()
