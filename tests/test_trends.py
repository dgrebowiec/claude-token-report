"""The habit trend (/api/trends): one card per ISO week, the comparison of the last weeks with
the weeks before, too little history, caching of finished weeks."""
import datetime
import json
import os
import tempfile
import unittest
import urllib.parse
from unittest import mock

from tests.test_dashboard_api import _ServerCase
from tests.test_end_to_end import PROJECT, _assistant, _usage, _user, _write_jsonl
from token_report import i18n
from token_report.dashboard import api, trends
from token_report.habits import AREA_KEYS, NEEDS_HOTSPOTS, Habit, habit_score
from token_report.stats import FEW_CALLS

CALLS = FEW_CALLS + 5
CONTEXT = 50_000


def _session(start_min, step_min, expire):
    """CALLS calls of one session; with expire every call after a long pause writes the whole
    context again (an expired cache), otherwise it reads it from the cache"""
    records = [_user(start_min, "work")]
    for i in range(CALLS):
        minute = start_min + 1 + i * step_min
        if i == 0 or expire:
            usage = _usage(write=CONTEXT)
        else:
            usage = _usage(cache_read=CONTEXT, write=200)
        records.append(_assistant(minute, f"m{start_min}-{i}", usage))
    return records


SESSIONS = 3  # conversations a week: the minimum sample of most areas (habits.MIN_SAMPLE)


def make_two_weeks(root):
    """week 1 (2026-09-01): cache read every minute; week 2: an hour between calls, cache
    expired. SESSIONS conversations a week (week 2: on 09-08, 09-10, 09-11)"""
    week, day = 7 * 24 * 60, 24 * 60
    starts = [(0, 1, False), (100, 1, False), (200, 1, False),
              (week, 60, True), (week + 2 * day, 60, True), (week + 3 * day, 60, True)]
    for n, (start, step, expire) in enumerate(starts, 1):
        _write_jsonl(os.path.join(root, PROJECT, f"aaaaaaaa-0000-0000-0000-{n:012d}.jsonl"),
                     _session(start, step, expire=expire))


class TrendsStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.join(cls.tmp.name, "projects")
        make_two_weeks(cls.root)
        cls.store = api.DataStore(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def area(self, data, key):
        return next(a for a in data["areas"] if a["key"] == key)

    def test_partial_weeks_are_marked_and_left_out_of_the_comparison(self):
        data = self.store.trends({"from": ["2026-09-01"]})
        # the period begins inside the first week; the second one is whole (it has ended)
        self.assertEqual([w["partial"] for w in data["weeks"]], [True, False])
        self.assertEqual(data["weeks"][0]["days"], 1)
        self.assertFalse(data["enough_history"])
        self.assertIsNone(data["compare"])
        self.assertIn("full weeks", data["message"])
        days = [datetime.date(2026, 9, 7), datetime.date(2026, 9, 14), datetime.date(2026, 9, 21)]
        weeks = {d: [mock.Mock(time=datetime.datetime.combine(
                     d + datetime.timedelta(days=k), datetime.time(12)))
                     for k in range(7 if d.day == 14 else 3)] for d in days}
        cover = trends.partial_weeks(weeks)
        self.assertEqual(cover[days[1]], (7, False))  # only the middle week is whole
        self.assertTrue(cover[days[0]][1] or cover[days[2]][1])
        self.assertEqual(cover[days[2]], (3, True))

    def test_partial_weeks_follow_the_period_range(self):
        days = [datetime.date(2026, 9, 7)]
        weeks = {days[0]: [mock.Mock(time=datetime.datetime(2026, 9, 11, 12))]}  # only a Friday
        self.assertEqual(trends.partial_weeks(weeks)[days[0]], (1, True))  # data range alone
        # the period covers the whole week
        self.assertEqual(trends.partial_weeks(weeks, datetime.date(2026, 9, 7),
                                              datetime.date(2026, 9, 20))[days[0]], (1, False))
        # begins on a Wednesday / ends on a Wednesday
        self.assertTrue(trends.partial_weeks(weeks, datetime.date(2026, 9, 9),
                                             datetime.date(2026, 9, 20))[days[0]][1])
        self.assertTrue(trends.partial_weeks(weeks, datetime.date(2026, 9, 7),
                                             datetime.date(2026, 9, 9))[days[0]][1])

    def _model_store(self, sonnet_days):
        """opus on Monday 2026-08-31 (so the store starts there), sonnet on the given days"""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        day = 24 * 60
        records = [_user(-day, "a")]
        records.append(_assistant(-day + 1, "o1", _usage(write=1000)))
        for d in sonnet_days:
            records.append(_user(d * day, "b"))
            records.append(_assistant(d * day + 1, f"s{d}", _usage(write=1000),
                                      model="claude-sonnet-5"))
        _write_jsonl(os.path.join(tmp.name, "projects", PROJECT, "s1.jsonl"), records)
        return api.DataStore(os.path.join(tmp.name, "projects"))

    def test_week_is_whole_when_the_period_covers_it(self):
        # (a) the model is first used on a Friday, the period starts on the Monday before
        store = self._model_store([4])
        data = store.trends({"from": ["2026-08-31"], "model": ["claude-sonnet-5"]})
        self.assertEqual([(w["start"], w["partial"]) for w in data["weeks"]],
                         [("2026-08-31", False)])
        # (b) the data of the filter ends on a Wednesday of a finished week
        store = self._model_store([1, 2])
        data = store.trends({"from": ["2026-08-31"], "model": ["claude-sonnet-5"]})
        self.assertFalse(data["weeks"][0]["partial"])
        self.assertEqual(data["weeks"][0]["days"], 2)

    def test_output_is_not_rated_with_a_model_filter(self):
        store = self._model_store([1, 2])
        data = store.trends({"from": ["2026-08-31"], "model": ["claude-sonnet-5"]})
        self.assertEqual(self.area(data, "output")["statuses"], ["na"])
        card = store.habits(api.Filters(model="claude-sonnet-5"))
        h = {h.key: h for h in card}["output"]
        self.assertEqual(h.status, "na")
        self.assertIn("model filter", h.verdict)

    def test_week_is_partial_when_the_period_starts_inside_it(self):
        # (c) the period starts on a Wednesday
        store = self._model_store([2, 4])
        data = store.trends({"from": ["2026-09-02"], "model": ["claude-sonnet-5"]})
        self.assertTrue(data["weeks"][0]["partial"])

    def test_timeline_weeks_follow_the_period_range(self):
        store = self._model_store([4])
        store.days = None
        f = api.Filters(datetime.date(2026, 8, 31), None, None, "claude-sonnet-5")
        span = store.period_span(f)
        self.assertEqual(span[0], datetime.date(2026, 8, 31))
        stats = store.stats(f)
        weeks = api.week_coverage(stats, [p for _, p in api.filled_periods(stats, "week")], span)
        self.assertEqual(weeks, [{"days": 1, "partial": False}])

    def test_view_series_weeks_follow_the_period_range(self):
        # the period (2026-08-01..2026-11-01, Sunday) begins before the data (2026-08-31, Monday)
        store = self._model_store([4])
        store.days = None
        f = api.Filters(datetime.date(2026, 8, 1), datetime.date(2026, 11, 1), None, None)
        timeline = api.timeline_json(store.stats(f), store.period_span(f))
        self.assertEqual(timeline["kind"], "week")
        # the empty weeks before the data are not partial (wholly outside the period), nor
        # are the whole weeks after the last day with data
        self.assertFalse(any(p["partial"] for p in timeline["periods"]))
        for name, build in (("cache", api.cache_series), ("context", api.context_series)):
            series = store.series(name, f, build)
            self.assertEqual(series["partial"], [p["partial"] for p in timeline["periods"]], name)
        self.assertFalse(any(store.work_of(f)["series"]["partial"]))
        # without the span the data range decides: the week of the last data day is cut
        stats = store.stats(f)
        self.assertTrue(any(api.Axis(stats).partial))
        # a period starting on a Wednesday: only its first week is partial
        f = api.Filters(datetime.date(2026, 9, 2), datetime.date(2026, 11, 1), None, None)
        partial = store.series("cache", f, api.cache_series)["partial"]
        self.assertEqual(partial, [True] + [False] * (len(partial) - 1))

    def test_two_weeks_with_different_rebuild_cost(self):
        with mock.patch.object(trends, "partial_weeks",
                               lambda weeks, *a: {m: (7, False) for m in weeks}):
            self._two_weeks(api.DataStore(self.root).trends({}))

    def test_now_is_the_last_full_week(self):
        # the last week is in progress: "now" is the week before, its value and status together
        with mock.patch.object(trends, "partial_weeks", lambda weeks, *a: {
                m: (7, m == max(weeks)) for m in weeks}):
            data = api.DataStore(self.root).trends({})
        cache = self.area(data, "cache")
        self.assertEqual(cache["now"], {"week": "2026-W36", "value": cache["values"][0],
                                        "status": "good"})
        self.assertEqual(cache["current"], {"week": "2026-W37", "value": cache["values"][1],
                                            "status": "bad"})
        with mock.patch.object(trends, "partial_weeks",
                               lambda weeks, *a: {m: (7, False) for m in weeks}):
            data = api.DataStore(self.root).trends({})
        cache = self.area(data, "cache")
        self.assertEqual(cache["now"]["week"], "2026-W37")
        self.assertIsNone(cache["current"])

    def _two_weeks(self, data):
        self.assertEqual([w["key"] for w in data["weeks"]], ["2026-W36", "2026-W37"])
        self.assertEqual([w["start"] for w in data["weeks"]], ["2026-08-31", "2026-09-07"])
        self.assertEqual([w["calls"] for w in data["weeks"]], [SESSIONS * CALLS] * 2)
        self.assertFalse(any(w["uncertain"] for w in data["weeks"]))
        cache = self.area(data, "cache")
        self.assertEqual(cache["statuses"], ["good", "bad"])
        self.assertLess(cache["values"][0], cache["values"][1])
        self.assertEqual(cache["change"], "worse")
        self.assertEqual(cache["earlier"]["status"], "good")
        self.assertEqual(cache["recent"]["status"], "bad")
        self.assertTrue(data["enough_history"])
        self.assertIsNone(data["message"])
        self.assertEqual(data["compare"]["earlier"], {"from": "2026-08-31", "to": "2026-09-06",
                                                      "weeks": 1})
        self.assertEqual(data["compare"]["recent"]["from"], "2026-09-07")
        # the score falls with the sum of the rated costs (test_week_score_is_the_habit_score_of_its_card)
        self.assertEqual(len(data["weeks"][0]["counts"]), 5)

    def test_week_score_is_the_habit_score_of_its_card(self):
        data = self.store.trends({})
        for i, w in enumerate(data["weeks"]):
            card = [Habit(a["key"], a["key"], a["statuses"][i], {}, {}, a["costs"][i], "", "", [])
                    for a in data["areas"]]
            self.assertEqual(w["score"], habit_score(card, w["weighted"]).score, w)
        self.assertIsNotNone(data["weeks"][0]["score"])

    def test_own_split_date(self):
        full = lambda weeks, *a: {m: (7, False) for m in weeks}  # noqa: E731
        with mock.patch.object(trends, "partial_weeks", full):
            store = api.DataStore(self.root)
            data = store.trends({"split": ["2026-09-07"]})
            self.assertTrue(data["enough_history"])
            self.assertEqual(data["split"], "2026-09-07")
            self.assertEqual(data["compare"]["split"], "2026-09-07")
            self.assertEqual(data["compare"]["earlier"]["to"], "2026-09-06")
            self.assertEqual(data["compare"]["recent"]["from"], "2026-09-07")
            self.assertEqual(self.area(data, "cache")["change"], "worse")
            # inside a week: that week belongs to neither side, so one side is empty
            data = store.trends({"split": ["2026-09-09"]})
            self.assertFalse(data["enough_history"])
            self.assertIsNone(data["compare"])
            self.assertIn("2026-09-09", data["message"])
            # the default comparison is untouched and cached apart
            self.assertIsNone(store.trends({})["split"])
            self.assertIsNone(store.trends({})["compare"]["split"])
        # partial weeks stay out, a split date does not bring them back
        data = self.store.trends({"split": ["2026-09-07"]})
        self.assertTrue(any(w["partial"] for w in data["weeks"]))
        self.assertIsNone(data["compare"])

    def test_shape_without_hotspot_areas(self):
        data = self.store.trends({})
        keys = [a["key"] for a in data["areas"]]
        self.assertEqual(keys, [k for k in AREA_KEYS if k not in NEEDS_HOTSPOTS])
        self.assertEqual([s["key"] for s in data["skipped"]], list(NEEDS_HOTSPOTS))
        for a in data["areas"]:
            self.assertEqual(len(a["values"]), len(data["weeks"]))
            self.assertEqual(len(a["statuses"]), len(data["weeks"]))
        json.dumps(data)  # plain JSON types only

    def test_areas_carry_the_good_threshold_and_direction(self):
        by = {a["key"]: a["thresholds"] for a in self.store.trends({})["areas"]}
        for th in by.values():
            self.assertIn("good", th)
            self.assertIn("higher_is_better", th)
        for th in by.values():  # every area is charted as its cost in % of usage
            self.assertEqual((th["good"], th["unit"], th["higher_is_better"]), (2, "%", False))

    def test_one_week_is_too_little_history(self):
        data = self.store.trends({"to": ["2026-09-06"]})
        self.assertEqual(len(data["weeks"]), 1)
        self.assertFalse(data["enough_history"])
        self.assertIsNone(data["compare"])
        self.assertIn("Too little history", data["message"])
        self.assertTrue(all(a["change"] is None for a in data["areas"]))

    def test_few_calls_mark_the_week_uncertain(self):
        # the last day of week 2 only: a handful of calls
        data = self.store.trends({"from": ["2026-09-08"], "to": ["2026-09-08"]})
        self.assertEqual(len(data["weeks"]), 1)
        self.assertTrue(data["weeks"][0]["uncertain"])
        self.assertLess(data["weeks"][0]["calls"], FEW_CALLS)

    def test_empty_period(self):
        data = self.store.trends({"from": ["2030-01-01"]})
        self.assertTrue(data["empty"])
        self.assertEqual(data["weeks"], [])

    def test_finished_weeks_survive_reload(self):
        self.store.trends({})
        weeks = dict(self.store._weeks)
        # both whole weeks are long over (other tests may have cached cut weeks too)
        self.assertGreaterEqual(len(weeks), 2)
        self.store.reload()
        self.assertEqual(self.store._trends, {})
        self.assertEqual(self.store._weeks, weeks)
        self.store.trends({})
        for key, card in weeks.items():
            self.assertIs(self.store._weeks[key], card)


class ChangeTest(unittest.TestCase):
    def test_change(self):
        self.assertEqual(trends.change(9, 3, "%"), "better")
        self.assertEqual(trends.change(3, 9, "%"), "worse")
        self.assertEqual(trends.change(9, 9.3, "%"), "same")  # within the noise
        self.assertEqual(trends.change(30, 60, "%", higher_is_better=True), "better")
        self.assertEqual(trends.change(84.4, 93.3, "%"), "worse")  # capped tolerance
        self.assertEqual(trends.change(3, 3.9, "%"), "same")  # 0.9 p.p. is below the 1 p.p. tolerance
        self.assertEqual(trends.change(3, 4.2, "%"), "worse")
        self.assertEqual(trends.change(48_000, 47_000, "tokens"), "same")
        self.assertIsNone(trends.change(None, 3, "%"))

    def test_windows(self):
        mondays = [datetime.date(2026, 1, 5) + datetime.timedelta(days=7 * i) for i in range(11)]
        self.assertIsNone(trends.compare_windows(mondays[:1]))
        earlier, recent = trends.compare_windows(mondays)
        self.assertEqual(recent, mondays[-4:])
        self.assertEqual(earlier, mondays[-8:-4])
        earlier, recent = trends.compare_windows(mondays[:3])
        self.assertEqual((earlier, recent), ([mondays[1]], [mondays[2]]))

    def test_windows_with_a_split_date(self):
        mondays = [datetime.date(2026, 1, 5) + datetime.timedelta(days=7 * i) for i in range(6)]
        earlier, recent = trends.compare_windows(mondays, datetime.date(2026, 1, 26))  # a Monday
        self.assertEqual((earlier, recent), (mondays[:3], mondays[3:]))
        earlier, recent = trends.compare_windows(mondays, datetime.date(2026, 1, 28))  # mid-week
        self.assertEqual((earlier, recent), (mondays[:3], mondays[4:]))
        self.assertIsNone(trends.compare_windows(mondays, datetime.date(2026, 1, 1)))
        self.assertIsNone(trends.compare_windows(mondays, datetime.date(2027, 1, 1)))

    def test_gap_weeks_are_filled(self):
        class C:  # a call stand-in: only the time is used
            def __init__(self, t):
                self.time = t
        t0 = datetime.datetime(2026, 9, 1, 12, tzinfo=datetime.timezone.utc)
        weeks = trends.split_weeks([C(t0), C(t0 + datetime.timedelta(days=21))])
        self.assertEqual(len(weeks), 4)
        self.assertEqual([len(v) for v in weeks.values()], [1, 0, 0, 1])


class TrendsEndpointTest(_ServerCase):
    def test_endpoint(self):
        data = self.get_json("/api/trends")
        self.assertIn("weeks", data)
        self.assertEqual(data["filters"]["project"], None)
        self.get_json("/api/trends?model=gpt", status=400)
        self.get_json("/api/trends?colour=red", status=400)
        q = urllib.parse.urlencode({"from": "2030-01-01"})
        self.assertTrue(self.get_json("/api/trends?" + q)["empty"])
        self.get_json("/api/trends?split=yesterday", status=400)
        self.assertIn("compare", self.get_json("/api/trends?split=2026-09-07"))


if __name__ == "__main__":
    unittest.main()
