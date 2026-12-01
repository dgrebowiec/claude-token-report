"""The dashboard's JSON API: filters, numbers equal to aggregate(), errors and --private."""
import http.client
import json
import os
import tempfile
import threading
import unittest
from unittest import mock
from urllib.parse import quote

from tests.test_end_to_end import (T0 as _T0, PROJECT, SESSION, _assistant, _ts, _usage, _user,
                                   _write_jsonl, make_transcripts)
from token_report import habits as habits_module, i18n
from token_report.dashboard import api
from token_report.dashboard import server as dash
from token_report.habits import AREA_KEYS
from token_report.naming import Namer
from token_report.pricing import W_CACHE_READ, W_WRITE_5M
from token_report.session_detail import session_detail
from token_report.stats import FEW_CALLS, SessionStats, Stats, aggregate
from token_report.tools_usage import tool_usage
from token_report.tooltips import HELP
from token_report.transcripts import load
from token_report.waste import CHARS_PER_TOKEN

OTHER_PROJECT = "-home-user-secretapp"
OTHER_SESSION = "22222222-aaaa-bbbb-cccc-000000000000"
OTHER_CWD = "/home/user/secretapp"
GET_ENDPOINTS = ("meta", "overview", "cache", "context", "tools", "habits")


def make_two_projects(root):
    """the end-to-end session (2026-09-01) plus one session of another project a day later"""
    make_transcripts(root)
    _write_jsonl(os.path.join(root, OTHER_PROJECT, OTHER_SESSION + ".jsonl"), [
        _user(24 * 60, "rotate the confidential keys", cwd=OTHER_CWD),
        _assistant(24 * 60 + 1, "o1", _usage(write=25_000), model="claude-sonnet-5",
                   cwd=OTHER_CWD, tools=[("Read", {"file_path": OTHER_CWD + "/keys.py"})]),
        _assistant(24 * 60 + 2, "o2", _usage(cache_read=25_000, write=500), model="claude-sonnet-5",
                   cwd=OTHER_CWD, tools=[("Read", {"file_path": OTHER_CWD + "/keys.py"})]),
    ])


class _ServerCase(unittest.TestCase):
    private = False

    @staticmethod
    def make(root):
        make_two_projects(root)

    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.join(cls.tmp.name, "projects")
        cls.make(cls.root)
        cls.srv = dash.DashboardServer(0, root=cls.root, private=cls.private)
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.tmp.cleanup()

    def request(self, path, method="GET", headers=None):
        conn = http.client.HTTPConnection(dash.HOST, self.srv.server_address[1], timeout=10)
        try:
            conn.request(method, path, headers=headers or {})
            resp = conn.getresponse()
            return resp, resp.read().decode("utf-8")
        finally:
            conn.close()

    def get_json(self, path, status=200):
        resp, body = self.request(path)
        self.assertEqual(resp.status, status, body)
        self.assertTrue(resp.getheader("Content-Type").startswith("application/json"))
        return json.loads(body)


class ApiTest(_ServerCase):
    def test_meta(self):
        meta = self.get_json("/api/meta")
        self.assertEqual(meta["n_calls"], 9)
        self.assertEqual(meta["range"], {"from": "2026-09-01", "to": "2026-09-02"})
        self.assertEqual({p["name"]: p["calls"] for p in meta["projects"]},
                         {"/home/user/myproj": 7, OTHER_CWD: 2})
        self.assertEqual({m["key"] for m in meta["models"]},
                         {"claude-opus-5", "claude-sonnet-5", "claude-haiku-4-5"})
        self.assertFalse(meta["private"])
        self.assertEqual(meta["lang"], "en")
        self.assertEqual(set(meta["help"]), set(HELP))  # texts of the "?" marks, from tooltips.py
        self.assertTrue(all(isinstance(v, str) and v for v in meta["help"].values()))

    def test_model_rows_carry_the_long_prompt_weight(self):
        from token_report.dashboard import api
        from token_report.pricing import long_prompt_weight
        self.assertEqual(api._long_weight("claude-haiku-5-5"), {"weight_long": 0.1, "long_from": 100000})
        self.assertEqual(long_prompt_weight("claude-haiku-5-5"), (100000, 0.1))
        self.assertEqual(api._long_weight("claude-opus-5"), {"weight_long": None, "long_from": None})
        for row in self.get_json("/api/overview")["models"]:
            self.assertIn("weight_long", row)
            self.assertIsNone(row["weight_long"])
            self.assertIsNone(row["long_from"])

    def test_timeline_has_every_day_of_the_range(self):
        data = self.get_json("/api/overview?from=2026-08-30&to=2026-09-04")
        per = data["timeline"]["periods"]
        # the days before the first call of the store are not drawn (K4)
        self.assertEqual([p["key"] for p in per], ["2026-09-01", "2026-09-02", "2026-09-03", "2026-09-04"])
        self.assertEqual([p["calls"] for p in per][2:], [0, 0])
        self.assertGreater(per[0]["weighted"], 0)
        cache = self.get_json("/api/cache?from=2026-08-30&to=2026-09-04")
        self.assertEqual(len(cache["series"]["keys"]), 4)

    def test_timeline_by_week_has_every_week(self):
        data = self.get_json("/api/overview?from=2026-07-01&to=2026-10-31")
        tl = data["timeline"]
        self.assertEqual(tl["kind"], "week")
        keys = [p["key"] for p in tl["periods"]]
        self.assertEqual(keys[0], "2026-08-31")  # Monday of the first day of data
        self.assertEqual(keys[-1], "2026-10-26")
        self.assertEqual(len(keys), 9)
        self.assertEqual(sum(1 for p in tl["periods"] if p["calls"]), 1)

    def test_span_before_the_data_starts_at_the_first_day_and_kind_follows(self):
        data = self.get_json("/api/overview?from=2020-01-01&to=2026-09-10")
        tl = data["timeline"]
        self.assertEqual(tl["kind"], "day")  # 10 days, not 2400
        self.assertEqual(tl["periods"][0]["key"], "2026-09-01")
        self.assertEqual(len(tl["periods"]), 10)

    def test_span_in_the_future_ends_today(self):
        import datetime
        data = self.get_json("/api/overview?from=2026-09-01&to=2099-01-31")
        tl = data["timeline"]
        today = datetime.date.today()
        last = tl["periods"][-1]["key"]
        if tl["kind"] == "week":
            today -= datetime.timedelta(days=today.weekday())
        self.assertEqual(last, today.isoformat())

    def test_project_starting_later_keeps_the_empty_days_at_the_start(self):
        data = self.get_json("/api/overview?project=" + quote(OTHER_CWD, safe=""))
        self.assertEqual([p["key"] for p in data["timeline"]["periods"]], ["2026-09-01", "2026-09-02"])
        self.assertEqual(data["timeline"]["periods"][0]["calls"], 0)

    def test_open_timeline_covers_first_to_last_day_with_data(self):
        data = self.get_json("/api/overview")
        self.assertEqual([p["key"] for p in data["timeline"]["periods"]],
                         ["2026-09-01", "2026-09-02"])

    def test_overview_matches_aggregate(self):
        calls, sessions = load(self.root, None, None)
        stats = aggregate(calls, sessions, Namer(False))
        data = self.get_json("/api/overview")
        s = data["summary"]
        self.assertEqual((s["calls"], s["raw"], s["sessions"], s["subagents"]),
                         (stats.n_calls, stats.raw, stats.n_sessions, stats.n_subagents))
        if data["work"] is not None:
            self.assertTrue(data["work"]["definition"])
        self.assertAlmostEqual(s["weighted"], stats.weighted, delta=0.1)
        self.assertEqual(sum(t["tokens"] for t in data["tokens"]), stats.raw)
        writes = sum(t["weighted"] for t in data["tokens"] if t["key"].startswith("cache_write"))
        self.assertAlmostEqual(s["cache_write_share"], writes / stats.weighted * 100, delta=0.1)
        self.assertAlmostEqual(sum(a["weighted"] for a in data["activities"]), stats.weighted,
                               delta=1)
        self.assertAlmostEqual(sum(p["weighted"] for p in data["timeline"]["periods"]),
                               stats.weighted, delta=1)
        self.assertEqual(data["timeline"]["kind"], "day")
        self.assertEqual([p["key"] for p in data["timeline"]["periods"]],
                         ["2026-09-01", "2026-09-02"])
        self.assertEqual({m["key"]: m["calls"] for m in data["models"]},
                         {k: b.calls for k, b in stats.by_model.items()})
        self.assertEqual({p["key"] for p in data["sides"]}, {"main", "sub"})
        self.assertEqual({m["key"]: m["weight"] for m in data["models"]}["claude-opus-5"], 1)
        self.assertEqual(data["unknown_models"], [])
        act = data["activities"][0]
        self.assertEqual(set(act), {"key", "name", "weighted", "raw", "calls", "share"})
        self.assertFalse(data["empty"])

    def test_cache_and_context_list_approximate_models(self):
        stats = aggregate(*load(self.root, None, None), Namer(False))
        stats.by_model["claude-haiku-5"] = stats.by_model["claude-opus-5"]
        for fn in (api.cache_json, api.context_json, api.overview_json):
            data = fn(stats)
            self.assertIn("claude-haiku-5", data["approx_models"])
            self.assertNotIn("claude-opus-5", data["approx_models"])
            self.assertEqual(data["unknown_models"], [])
        for name in ("cache", "context"):
            self.assertIn("approx_models", self.get_json("/api/" + name))

    def test_cache_and_context_match_aggregate(self):
        calls, sessions = load(self.root, None, None)
        stats = aggregate(calls, sessions, Namer(False))
        cache = self.get_json("/api/cache")
        self.assertEqual(cache["rebuilds"]["count"], stats.rebuilds.count)
        self.assertAlmostEqual(cache["rebuilds"]["waste"], stats.rebuilds.waste, delta=0.1)
        self.assertEqual(sum(c["count"] for c in cache["rebuilds"]["by_cause"]),
                         stats.rebuilds.count)
        by_gap = cache["rebuilds"]["by_gap"]
        self.assertEqual([g["key"] for g in by_gap], ["within", "past"])
        self.assertEqual(sum(g["count"] for g in by_gap), cache["rebuilds"]["count"])
        self.assertEqual(cache["rebuilds"]["top"][0]["session"], "11111111-aaaa-bbbb-cccc-000000000000")
        self.assertEqual(cache["rebuilds"]["top"][0]["project"], "/home/user/myproj")
        self.assertEqual(cache["rereads"]["repeats"], stats.rereads.repeats)
        self.assertEqual(cache["overhead"]["tokens"], int(stats.overhead_tokens))
        self.assertEqual(cache["ttl_sessions"]["main"], {k: stats.ttl_main[k] for k in ("5m", "1h", "mixed")})
        self.assertEqual(cache["ttl_sessions"]["sub"], {k: stats.ttl_sub[k] for k in ("5m", "1h", "mixed")})
        ctx =self.get_json("/api/context")
        self.assertEqual(sum(b["calls"] for b in ctx["by_context"]), stats.n_calls)
        self.assertEqual(ctx["long_context"]["calls"], stats.long_context.calls)
        self.assertEqual(ctx["long_sessions"], [])  # no conversation reached LONG_CONTEXT
        self.assertEqual(ctx["few_calls"], FEW_CALLS)

    def test_long_sessions(self):
        stats = Stats()
        stats.by_session[("p", "short")] = SessionStats(weighted=10, calls=3)
        stats.by_session[("p", "a")] = SessionStats(weighted=500, raw=4_000, long_calls=2, long_weighted=300,
                                                     long_raw=2_500.4, max_context=170_000)
        stats.by_session[("p", "b")] = SessionStats(weighted=900, long_calls=1, long_weighted=400,
                                                     max_context=160_000, compactions=1)
        rows = api.context_json(stats)["long_sessions"]
        self.assertEqual([r["session"] for r in rows], ["b", "a"])  # costliest long calls first
        self.assertEqual((rows[1]["long_calls"], rows[1]["compactions"], rows[1]["max_context"]),
                         (2, 0, 170_000))
        # raw tokens for the "raw" switch: the whole session and the long calls alone
        self.assertEqual((rows[1]["raw"], rows[1]["long_raw"]), (4_000, 2_500))

    def test_tools(self):
        data = self.get_json("/api/tools")
        rows = {r["key"]: r for r in data["tools"]}
        self.assertEqual(rows["Read"]["uses"], 4)
        self.assertEqual(rows["Read"]["sessions"], 2)
        self.assertEqual(rows["Agent"]["details"], [{"name": "Explore", "uses": 1}])
        self.assertEqual(data["totals"]["uses"], sum(r["uses"] for r in data["tools"]))
        self.assertEqual(data["top"][0]["tool"], "Agent")
        sides = {x["key"]: x for x in self.get_json("/api/overview")["sides"]}
        self.assertEqual(data["sub_share"], sides.get("sub", {"share": 0})["share"])
        self.assertEqual(data["top"][0]["project"], "/home/user/myproj")
        data = self.get_json("/api/tools?project=" + OTHER_CWD.replace("/", "%2F"))
        self.assertEqual([r["key"] for r in data["tools"]], ["Read"])
        self.assertEqual(data["tools"][0]["uses"], 2)
        self.get_json("/api/tools?sort=x", status=400)
        data = self.get_json("/api/tools")
        calls, sessions = load(self.root, None, None)
        waste = aggregate(calls, sessions, Namer(False)).waste
        self.assertEqual(data["bash"]["results"], waste.bash_results)
        self.assertEqual(len(data["bash"]["families"]), len(waste.families))
        self.assertTrue(data["bash"]["note"])
        self.assertEqual(data["skills"]["available"], len(waste.skills.available))
        self.assertEqual(set(data["skills"]), {"conversations", "available", "listing_tokens",
                                               "unused_count", "unused_tokens", "used", "unused",
                                               "note", "mean_listing_tokens",
                                               "mean_unused_tokens"})
        sk = waste.skills
        self.assertEqual(data["skills"]["mean_listing_tokens"], sk.mean_listing_tokens())
        self.assertEqual(data["skills"]["mean_unused_tokens"], sk.mean_unused_tokens())
        for r in data["tools"]:
            self.assertLessEqual(sum(a["share"] for a in r["activities"]), 100.01)

    def test_habits(self):
        data = self.get_json("/api/habits")
        self.assertEqual([h["key"] for h in data["habits"]], list(AREA_KEYS))
        self.assertTrue(data["few"])  # 9 calls are fewer than FEW_CALLS
        self.assertEqual(data["calls"], 9)
        # 2 conversations are below every MIN_SAMPLE: nothing rated, no score
        self.assertEqual((data["rated"], data["areas"]), (0, len(AREA_KEYS)))
        self.assertTrue(all(h["status"] == "na" for h in data["habits"]))
        self.assertIsNone(data["score"])
        card = {h["key"]: h for h in data["habits"]}
        self.assertEqual(card["long_context"]["conclusion"], "Not enough data: 2 conversations (needs ≥ 3).")
        self.assertEqual(card["long_context"]["actions"], [])
        self.assertEqual(card["long_context"]["cost_weighted"], 0.0)
        self.get_json("/api/habits?model=gpt", status=400)

    def test_project_and_model_filters_narrow_data(self):
        data = self.get_json("/api/overview?project=" + OTHER_CWD.replace("/", "%2F"))
        self.assertEqual(data["summary"]["calls"], 2)
        self.assertEqual([p["key"] for p in data["projects"]], [OTHER_CWD])
        self.assertEqual(data["filters"]["project"], OTHER_CWD)
        data = self.get_json("/api/overview?model=claude-sonnet-5")
        self.assertEqual(data["summary"]["calls"], 4)
        self.assertEqual([m["key"] for m in data["models"]], ["claude-sonnet-5"])
        data = self.get_json("/api/overview?model=claude-sonnet-5&project=%2Fhome%2Fuser%2Fmyproj")
        self.assertEqual(data["summary"]["calls"], 2)

    def test_date_filter(self):
        data = self.get_json("/api/overview?from=2026-09-02&to=2026-09-02")
        self.assertEqual(data["summary"]["calls"], 2)
        data = self.get_json("/api/overview?to=2026-09-01")
        self.assertEqual(data["summary"]["calls"], 7)
        data = self.get_json("/api/cache?from=2030-01-01")
        self.assertTrue(data["empty"])
        self.assertEqual(data["rebuilds"]["count"], 0)
        self.get_json("/api/context?from=2030-01-01")

    def test_bad_parameters_are_400(self):
        for query in ("from=2026-13-01", "from=yesterday", "to=2026-09-01&from=2026-09-02",
                      "project=nope", "model=gpt", "colour=red", "model=a&model=b"):
            with self.subTest(query=query):
                data = self.get_json("/api/overview?" + query, status=400)
                self.assertIn("error", data)
        self.get_json("/api/meta?x=1", status=400)

    def test_results_are_cached_until_reload(self):
        store = self.srv.store
        f = api.Filters(model="claude-opus-5")
        self.assertIs(store.stats(f), store.stats(f))
        self.assertIs(store.habits(f), store.habits(f))
        resp, body = self.request("/api/reload", method="POST")
        self.assertEqual(resp.status, 200)
        self.assertEqual(json.loads(body)["n_calls"], 9)
        self.assertEqual(store._stats, {})
        self.assertEqual(store._habits, {})
        self.assertEqual(store._series, {})

    def test_sessions_list(self):
        data = self.get_json("/api/sessions")
        self.assertEqual(data["total"], 2)
        self.assertEqual((data["sort"], data["dir"]), ("weighted", "desc"))
        first = data["rows"][0]
        self.assertEqual(first["session"], SESSION)
        self.assertEqual(first["project"], "/home/user/myproj")
        self.assertEqual(first["topic"], "fix the login bug ultracode")
        self.assertEqual((first["calls"], first["compactions"], first["rebuilds"]), (7, 1, 1))
        self.assertEqual(first["prompts"], 2)  # /compact is a command, not a request
        self.assertGreater(first["sub_pct"], 0)
        self.assertGreater(first["rebuild_waste"], 0)
        self.assertEqual(first["duration"], 69.0)
        self.assertGreater(first["raw"], 0)
        self.assertAlmostEqual(first["ratio"], first["weighted"] / first["raw"], places=3)
        self.assertTrue(data["searchable"])
        for key in ("raw", "ratio"):
            rows = self.get_json("/api/sessions?sort=" + key + "&dir=asc")["rows"]
            self.assertEqual([r[key] for r in rows], sorted(r[key] for r in rows))
        data = self.get_json("/api/sessions?sort=calls&dir=asc")
        self.assertEqual([r["session"] for r in data["rows"]], [OTHER_SESSION, SESSION])
        data = self.get_json("/api/sessions?sort=start&limit=1&offset=1")
        self.assertEqual((data["total"], [r["session"] for r in data["rows"]]), (2, [SESSION]))
        data = self.get_json("/api/sessions?q=ROTATE")
        self.assertEqual([r["session"] for r in data["rows"]], [OTHER_SESSION])
        data = self.get_json("/api/sessions?q=1111")  # an id prefix
        self.assertEqual([r["session"] for r in data["rows"]], [SESSION])
        data = self.get_json("/api/sessions?project=" + OTHER_CWD.replace("/", "%2F"))
        self.assertEqual([r["session"] for r in data["rows"]], [OTHER_SESSION])
        data = self.get_json("/api/sessions?from=2030-01-01")
        self.assertTrue(data["empty"])
        self.assertEqual(data["rows"], [])
        for query in ("sort=colour", "dir=up", "limit=0", "limit=501", "offset=-1", "offset=x",
                      "sort=calls&sort=weighted"):
            with self.subTest(query=query):
                self.get_json("/api/sessions?" + query, status=400)

    def test_sessions_points(self):
        # every session of the filters, whatever the page and the search
        data = self.get_json("/api/sessions?limit=1&q=rotate")
        self.assertEqual(len(data["rows"]), 1)
        pts = {p[0]: p for p in data["points"]}
        self.assertEqual(set(pts), {SESSION, OTHER_SESSION})
        row = {r["session"]: r for r in self.get_json("/api/sessions")["rows"]}[SESSION]
        sid, start, weighted, ratio, prompts, topic = pts[SESSION]
        self.assertEqual((start, weighted, ratio, prompts, topic),
                         (row["start"], row["weighted"], row["ratio"], row["prompts"], row["topic"]))
        only = self.get_json("/api/sessions?project=" + quote(OTHER_CWD))["points"]
        self.assertEqual([p[0] for p in only], [OTHER_SESSION])

    def test_session_card_skills_for_period_only(self):
        card = {h["key"]: h for h in self.get_json("/api/session/" + SESSION)["habits"]["habits"]}
        self.assertEqual(card["skills"]["status"], "na")
        self.assertIn("Rated for a period, not for one conversation", card["skills"]["verdict"])

    def test_session_call_range(self):
        whole = self.get_json("/api/session/" + SESSION)
        n = len(whole["timeline"])
        self.assertNotIn("range", whole)
        part = self.get_json("/api/session/" + SESSION + "?calls=2-4")
        self.assertEqual(part["range"], {"from": 2, "to": 4, "n": n})
        self.assertEqual([c["i"] for c in part["timeline"]], [2, 3, 4])
        self.assertEqual(part["detail"]["calls"], 3)
        self.assertAlmostEqual(part["detail"]["weighted"],
                               sum(c["weighted"] for c in whole["timeline"][2:5]), delta=0.3)
        self.assertEqual(part["timeline"][0]["time"], whole["timeline"][2]["time"])
        # the requests and compactions of the part only
        t0, t1 = whole["timeline"][2]["time"], whole["timeline"][4]["time"]
        before = whole["timeline"][1]["time"]
        want = [p for p in whole["prompts"] if before < p["time"] <= t1]
        self.assertEqual(part["prompts"], want)
        self.assertEqual(part["detail"]["requests"], sum(1 for p in want if p["kind"] == "prompt"))
        self.assertLessEqual(len(part["compactions"]), len(whole["compactions"]))
        self.assertTrue(all(before < c["time"] <= t1 for c in part["compactions"]))
        # the habit card is computed from the narrowed calls only: a part that does not begin at
        # the start of the conversation has no fixed overhead to measure
        habit = {h["key"]: h for h in part["habits"]["habits"]}
        self.assertEqual(habit["overhead"]["status"], "na")
        self.assertEqual(part["habits"]["total_weighted"], round(part["detail"]["weighted"], 1))
        # b past the end is cut, the whole range is the whole session
        tail = self.get_json("/api/session/" + SESSION + "?calls=%d-999" % (n - 2))
        self.assertEqual([c["i"] for c in tail["timeline"]], [n - 2, n - 1])
        self.assertEqual(self.get_json("/api/session/" + SESSION + "?calls=0-%d" % (n - 1))["detail"],
                         whole["detail"])
        for bad in ("3-1", "x", "5", "%d-%d" % (n, n + 1), "-1-2"):
            self.get_json("/api/session/" + SESSION + "?calls=" + bad, status=400)
        self.assertIn("error", self.get_json("/api/session/ffff9999?calls=0-1", status=404))

    def test_session_detail(self):
        data = self.get_json("/api/session/11111111-aaaa")  # an id prefix
        calls, sessions = load(self.root, None, None)
        key = (PROJECT, SESSION)
        own = [c for c in calls if c.session_key == key]
        d = session_detail(key, own, sessions[key], Namer(False))
        det = data["detail"]
        self.assertEqual(det["id"], SESSION)
        self.assertEqual((det["calls"], det["raw"], det["max_context"], det["requests"],
                          det["compactions"]), (d.calls, d.raw, d.max_context, d.requests,
                                                d.compactions))
        self.assertAlmostEqual(det["weighted"], d.weighted, delta=0.1)
        self.assertEqual(det["rebuilds"]["count"], 1)
        self.assertEqual([a["type"] for a in det["agents"]], [a.agent_type for a in d.agents])
        tl = data["timeline"]
        self.assertEqual(len(tl), d.calls)
        rebuilt = [c for c in tl if c["rebuild"]]
        self.assertEqual(len(rebuilt), 1)  # m4: an hour after m3, the cache had expired
        m4 = own[rebuilt[0]["i"]]
        self.assertEqual((m4.context, m4.is_subagent), (32_005, False))
        self.assertEqual(rebuilt[0]["rebuild"]["cause"], "expired")
        self.assertEqual(rebuilt[0]["rebuild"]["gap"], 61.0)
        self.assertEqual([t["name"] for t in rebuilt[0]["tools"]], ["Bash", "Edit"])
        self.assertEqual(sum(1 for c in tl if c["sub"]), 2)
        self.assertEqual([p["text"] for p in data["prompts"] if p["kind"] == "prompt"],
                         ["fix the login bug ultracode", "now add a test"])
        self.assertEqual([p["text"] for p in data["prompts"] if p["kind"] == "command"], ["/compact"])
        self.assertEqual(len(data["compactions"]), 1)
        self.assertEqual((data["compactions"][0]["status"], data["compactions"][0]["pre"]), ("warm", None))
        self.assertEqual([h["key"] for h in data["habits"]["habits"]], list(AREA_KEYS))
        self.assertEqual({r["key"] for r in data["tools"]},
                         {"Read", "Agent", "Bash", "Edit", "Grep", "Workflow"})
        self.assertFalse(data["empty"])
        # filters of the page are accepted (and checked) but the whole session is shown
        same = self.get_json("/api/session/" + SESSION + "?from=2030-01-01")
        self.assertEqual(same["detail"]["calls"], d.calls)
        self.get_json("/api/session/" + SESSION + "?model=gpt", status=400)
        self.assertEqual(self.get_json("/api/session/22222222")["detail"]["id"], OTHER_SESSION)
        self.assertIn("error", self.get_json("/api/session/ffff9999", status=404))
        self.assertIn("error", self.get_json("/api/session/ab", status=404))  # no mid-id match
        self.assertIn("error", self.get_json("/api/session/aaaa-bbbb", status=404))
        self.assertIn("error", self.get_json("/api/session/22222", status=404))  # prefix < 6

    def test_series_follow_the_timeline(self):
        calls, sessions = load(self.root, None, None)
        stats = aggregate(calls, sessions, Namer(False))
        keys = ["2026-09-01", "2026-09-02"]
        ov = self.get_json("/api/overview")
        self.assertEqual([p["key"] for p in ov["timeline"]["periods"]], keys)
        series = {name: self.get_json("/api/" + name)["series"]
                  for name in ("overview", "cache", "context", "tools")}
        series["sessions"] = self.get_json("/api/sessions?limit=1&q=rotate")["series"]
        for name, s in series.items():
            with self.subTest(view=name):
                self.assertEqual((s["kind"], s["keys"]), ("day", keys))
                self.assertEqual(len(s["labels"]), len(keys))
        s = series["overview"]
        for group in ("models", "projects"):
            for line in s[group]:
                self.assertEqual(len(line["values"]), len(keys))
            self.assertAlmostEqual(sum(sum(x["values"]) for x in s[group]), stats.weighted, delta=1)
        self.assertEqual({x["key"]: sum(x["values"]) for x in s["models"]}["claude-sonnet-5"],
                         round(stats.by_model["claude-sonnet-5"].weighted, 1))
        cache = series["cache"]
        self.assertEqual(sum(cache["rebuilds"]), stats.rebuilds.count)
        self.assertAlmostEqual(sum(cache["waste"]), stats.rebuilds.waste, delta=0.2)
        self.assertEqual(len(cache["hit"]), len(keys))
        ctx = series["context"]
        main = [c.context for c in calls if not c.is_subagent]
        self.assertEqual(max(ctx["max_context"]), max(main))
        tools = self.get_json("/api/tools")
        self.assertAlmostEqual(sum(sum(x["values"]) for x in series["tools"]["tools"]),
                               tools["totals"]["weighted"], delta=1)
        self.assertLessEqual(len(series["tools"]["tools"]), api.TOP_SERIES + 1)
        self.assertEqual(sum(series["tools"]["result_tokens"]), tools["totals"]["tokens"])
        # the session series counts the whole period, not the search
        self.assertEqual(series["sessions"]["sessions"], [1, 1])
        self.assertEqual(series["sessions"]["median_weighted"][1],
                         round(stats.by_session[(OTHER_PROJECT, OTHER_SESSION)].weighted, 1))
        other = stats.by_session[(OTHER_PROJECT, OTHER_SESSION)]
        self.assertEqual(series["sessions"]["median_raw"][1], round(other.raw))
        self.assertEqual(series["sessions"]["median_ratio"][1], round(other.weighted / other.raw, 4))
        # filters apply to the series
        one = self.get_json("/api/cache?from=2026-09-02")["series"]
        self.assertEqual(one["keys"], ["2026-09-02"])
        sonnet = self.get_json("/api/overview?model=claude-sonnet-5")["series"]
        self.assertEqual([x["key"] for x in sonnet["models"]], ["claude-sonnet-5"])
        empty = self.get_json("/api/context?from=2030-01-01")["series"]
        self.assertEqual((empty["keys"], empty["avg_context"]), ([], []))

    def test_axis_by_week_and_other(self):
        import datetime
        from token_report.stats import MAX_TIMELINE_DAYS, Period, week_key
        stats = Stats()
        start = datetime.date(2026, 6, 1)  # a Monday
        for n in range(MAX_TIMELINE_DAYS + 5):
            d = start + datetime.timedelta(days=n)
            stats.by_day[d.isoformat()] = Period(date=d)
            loc = datetime.datetime.combine(d, datetime.time(12)).astimezone()
            stats.by_week[week_key(loc)] = Period(date=d - datetime.timedelta(days=d.weekday()))
        axis = api.Axis(stats)
        self.assertEqual((axis.kind, len(axis)), ("week", 6))
        t = datetime.datetime.combine(datetime.date(2026, 6, 10), datetime.time(9)).astimezone()
        self.assertEqual(axis.index(t), 1)  # Wednesday of the second week
        sums = {k: [float(i)] * 6 for i, k in enumerate("abcdefg", 1)}
        lines = api._top_series(axis, sums, list("gfedcba"))
        self.assertEqual([x["key"] for x in lines], list("gfedc") + [""])
        self.assertEqual(lines[-1]["values"], [3.0] * 6)  # a + b

    def test_foreign_host_is_refused(self):
        resp, _ = self.request("/api/meta", headers={"Host": "evil.example:80"})
        self.assertEqual(resp.status, 403)
        resp, _ = self.request("/api/reload", method="POST", headers={"Host": "evil.example"})
        self.assertEqual(resp.status, 403)

    def test_unknown_post_is_404(self):
        resp, _ = self.request("/api/meta", method="POST")
        self.assertEqual(resp.status, 404)


class LanguageTest(_ServerCase):
    """the language of a request comes from the ctr-lang cookie; the caches keep the languages apart"""

    def get_lang(self, path, lang, status=200):
        resp, body = self.request(path, headers={"Cookie": f"ctr-lang={lang}"} if lang else None)
        self.assertEqual(resp.status, status, body)
        return json.loads(body)

    def test_meta_follows_the_cookie(self):
        self.assertEqual(self.get_lang("/api/meta", "pl")["lang"], "pl")
        self.assertEqual(self.get_lang("/api/meta", "en")["lang"], "en")
        self.assertEqual(self.get_lang("/api/meta", None)["lang"], "en")  # the server's --lang
        self.assertEqual(self.get_lang("/api/meta", "de")["lang"], "en")  # unknown -> --lang
        pl, en = self.get_lang("/api/meta", "pl")["help"], self.get_lang("/api/meta", "en")["help"]
        self.assertEqual(set(pl), set(en))
        self.assertNotEqual(pl, en)

    def test_cached_answers_do_not_mix_languages(self):
        for path in ("/api/overview?model=claude-opus-5", "/api/habits", "/api/trends", "/api/work",
                     "/api/sessions", "/api/session/" + SESSION):
            pl = self.get_lang(path, "pl")
            en = self.get_lang(path, "en")
            self.assertNotEqual(pl, en, path)
            self.assertEqual(self.get_lang(path, "pl"), pl, path)  # the second call, from the cache
            self.assertEqual(self.get_lang(path, "en"), en, path)
        self.assertEqual(i18n.get_lang(), "en")  # the requests leave the default alone

    def test_errors_in_the_language_of_the_request(self):
        self.assertIn("nieznany parametr", self.get_lang("/api/overview?bogus=1", "pl", 400)["error"])
        self.assertIn("unknown parameter", self.get_lang("/api/overview?bogus=1", "en", 400)["error"])
        self.assertIn("nie znaleziono", self.get_lang("/api/session/zzzzzzzz", "pl", 404)["error"])

    def test_threads_keep_their_own_language(self):
        seen = {"pl": set(), "en": set()}
        barrier = threading.Barrier(2)

        def worker(lang):
            with i18n.use_lang(lang):
                for _ in range(200):
                    barrier.wait()  # both threads call L() in turns, between the same switches
                    seen[lang].add(i18n.L("polski", "english"))
                    seen[lang].add(i18n.plural(2, ("plik", "pliki", "plików"), ("file", "files")))

        threads = [threading.Thread(target=worker, args=(lang,)) for lang in ("pl", "en")]
        for th in threads:
            th.start()
        for th in threads:
            th.join(10)
        self.assertEqual(seen, {"pl": {"polski", "pliki"}, "en": {"english", "files"}})
        self.assertEqual(i18n.get_lang(), "en")

    def test_use_lang_restores_the_previous_language(self):
        with i18n.use_lang("pl"):
            with i18n.use_lang("en"):
                self.assertEqual(i18n.L("pl", "en"), "en")
            self.assertEqual(i18n.L("pl", "en"), "pl")
            with i18n.use_lang("xx"):  # unknown -> the default of the process
                self.assertEqual(i18n.get_lang(), "en")
        self.assertEqual(i18n.get_lang(), "en")


class SlashSkillTest(_ServerCase):
    """a skill called by /name is a request in the sessions list and on the session page"""

    @staticmethod
    def make(root):
        cmd = "<command-name>/koordynator</command-name><command-args>plan.md</command-args>"
        compact = "<command-name>/compact</command-name><command-args></command-args>"
        _write_jsonl(os.path.join(root, PROJECT, SESSION + ".jsonl"), [
            _user(0, cmd),
            {"type": "attachment", "timestamp": _ts(0.5),
             "attachment": {"type": "skill_listing", "content": "- koordynator: Runs plans.",
                            "names": ["koordynator"]}},
            _assistant(1, "k1", _usage(write=5_000)),
            _user(2, compact),
        ])

    def test_requests(self):
        data = self.get_json("/api/sessions")
        self.assertEqual([r["prompts"] for r in data["rows"]], [1])
        page = self.get_json("/api/session/" + SESSION)
        self.assertEqual(page["detail"]["requests"], 1)
        self.assertEqual([(p["kind"], p["text"]) for p in page["prompts"]],
                         [("prompt", "/koordynator plan.md"), ("command", "/compact")])


class PrivateApiTest(_ServerCase):
    private = True

    def test_no_names_or_prompts_leak(self):
        meta = self.get_json("/api/meta")
        self.assertTrue(meta["private"])
        self.assertEqual({p["name"] for p in meta["projects"]}, {"project-1", "project-2"})
        bodies = [self.request("/api/" + name)[1] for name in GET_ENDPOINTS]
        bodies += [self.request("/api/" + name + "?project=project-2")[1]
                   for name in GET_ENDPOINTS[1:]]
        bodies += [self.request("/api/session/" + s)[1] for s in (SESSION, OTHER_SESSION)]
        for body in bodies:
            for secret in ("myproj", "secretapp", "login", "confidential", "keys.py", "app.py",
                           "/home/user"):
                self.assertNotIn(secret, body)

    def test_private_sessions(self):
        data = self.get_json("/api/sessions")
        self.assertFalse(data["searchable"])
        self.assertEqual({r["topic"] for r in data["rows"]}, {""})
        self.assertEqual(self.get_json("/api/sessions?q=login")["rows"], [])  # topics hidden
        self.assertEqual(len(self.get_json("/api/sessions?q=2222")["rows"]), 1)  # ids work
        self.assertTrue(all(r["raw"] > 0 and r["ratio"] > 0 for r in data["rows"]))
        data = self.get_json("/api/session/" + SESSION)
        self.assertEqual(data["detail"]["project"], "project-1")
        self.assertEqual({p["text"] for p in data["prompts"]}, {""})
        self.assertEqual(len(data["prompts"]), 3)  # listed, without their text
        self.assertEqual(data["detail"]["searches"], [])

    def test_private_project_filter(self):
        data = self.get_json("/api/overview?project=project-2")
        self.assertEqual(data["summary"]["calls"], 2)


MCP_SESSION = "77777777-aaaa-bbbb-cccc-000000000000"


class _McpServerCase(_ServerCase):
    """the two projects plus a session calling a tool of the MCP server `secret-server`"""

    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.join(cls.tmp.name, "projects")
        make_two_projects(cls.root)
        _write_jsonl(os.path.join(cls.root, PROJECT, MCP_SESSION + ".jsonl"), [
            _user(0, "call the server"),
            _assistant(1, "mcp1", _usage(write=20_000), tools=[("mcp__secret-server__do", {})]),
            _result(1.5, "tu-mcp1-0", 4_000),
            _assistant(2, "mcp2", _usage(cache_read=20_000)),
        ])
        cls.srv = dash.DashboardServer(0, root=cls.root, private=cls.private)
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    def bodies(self):
        return (self.request("/api/tools")[1], self.request("/api/session/" + MCP_SESSION)[1],
                self.request("/api/overview")[1], self.request("/api/habits")[1])


class McpNamesTest(_McpServerCase):
    def test_server_name_visible(self):
        tools, session, overview, _ = self.bodies()
        self.assertIn("secret-server", tools)
        self.assertIn("secret-server", session)
        self.assertIn("mcp:secret-server", overview)  # the overview's activities


class PrivateMcpNamesTest(_McpServerCase):
    private = True

    def test_server_name_hidden(self):
        for body in self.bodies():
            self.assertNotIn("secret-server", body)
        row = next(t for t in self.get_json("/api/tools")["tools"] if t["server"])
        self.assertEqual((row["name"], row["key"], row["server"]),
                         ("MCP mcp-1: do", "mcp__mcp-1__do", "mcp-1"))
        # the overview's activities name the same anonymous server as the Tools rows
        keys = [a["key"] for a in self.get_json("/api/overview")["activities"]]
        self.assertIn("mcp:mcp-1", keys)


COMPACT_SESSION = "33333333-aaaa-bbbb-cccc-000000000000"
SLICE_SESSION = "44444444-aaaa-bbbb-cccc-000000000000"
MODEL_SESSION = "55555555-aaaa-bbbb-cccc-000000000000"
DAYS_SESSION = "66666666-aaaa-bbbb-cccc-000000000000"
SONNET = "claude-sonnet-5"


def _result(minutes, tool_use_id, chars):
    return _user(minutes, [{"type": "tool_result", "tool_use_id": tool_use_id,
                            "content": [{"type": "text", "text": "x" * chars}]}])


def make_whole_conversation_sessions(root):
    """sessions whose parts need the calls around them: a /compact, a rebuild, a model switch
    and a result read again on the next day"""
    _write_jsonl(os.path.join(root, PROJECT, COMPACT_SESSION + ".jsonl"), [
        _user(0, "read the config"),
        _assistant(1, "c1", _usage(write=30_000), tools=[("Read", {"file_path": "/tmp/a.py"})]),
        _result(1.5, "tu-c1-0", 40_000),
        _assistant(2, "c2", _usage(cache_read=30_000, write=10_000)),
        {"type": "system", "subtype": "compact_boundary", "timestamp": _ts(3)},
        _assistant(4, "c3", _usage(write=5_000)),
        _assistant(5, "c4", _usage(cache_read=5_000)),
    ])
    _write_jsonl(os.path.join(root, PROJECT, SLICE_SESSION + ".jsonl"), [
        _user(0, "find the leak"),
        _assistant(1, "r0", _usage(write=30_000)),
        _assistant(2, "r1", _usage(cache_read=30_000)),
        # 70 minutes later the 5-minute cache is gone: call 2 writes the conversation again
        _assistant(72, "r2", _usage(write=31_000), tools=[("Bash", {"command": "make"})]),
        _result(72.5, "tu-r2-0", 8_000),
        _assistant(73, "r3", _usage(cache_read=31_000)),
        _assistant(74, "r4", _usage(cache_read=31_000)),
        _assistant(75, "r5", _usage(cache_read=31_000)),
    ])
    _write_jsonl(os.path.join(root, PROJECT, MODEL_SESSION + ".jsonl"), [
        _user(0, "switch the model"),
        _assistant(1, "x0", _usage(write=30_000)),
        _assistant(2, "x1", _usage(cache_read=30_000)),
        _assistant(3, "x2", _usage(write=30_000), model=SONNET),
        _assistant(4, "x3", _usage(cache_read=30_000), model=SONNET),
    ])
    _write_jsonl(os.path.join(root, PROJECT, DAYS_SESSION + ".jsonl"), [
        _user(0, "search the logs"),
        _assistant(1, "d0", _usage(write=30_000), tools=[("Grep", {"pattern": "error"})]),
        _result(1.5, "tu-d0-0", 20_000),
        _assistant(24 * 60, "d1", _usage(cache_read=30_000)),  # the next day
        _assistant(24 * 60 + 1, "d2", _usage(cache_read=30_000)),
    ])


class WholeConversationTest(unittest.TestCase):
    """a part of the calls (a filter, calls=a-b) counts rebuilds and re-reads of results with
    the calls around it in the same conversation"""

    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.join(cls.tmp.name, "projects")
        make_whole_conversation_sessions(cls.root)
        cls.store = api.DataStore(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _key(self, session):
        return (PROJECT, session)

    def test_session_tools_stop_reading_a_result_at_compact(self):  # B1
        data = self.store.session(COMPACT_SESSION, {})
        calls = self.store.by_session[self._key(COMPACT_SESSION)]
        expected = {r.key: r.result_cost for r in tool_usage(calls, sessions=self.store.sessions)}
        got = {r["key"]: r["result_cost"] for r in data["tools"]}
        self.assertEqual(got["Read"], round(expected["Read"], 1))
        # written by c2 (the next call) and not read again before /compact dropped it
        tokens = int(40_000 / CHARS_PER_TOKEN)
        self.assertAlmostEqual(expected["Read"], tokens * W_WRITE_5M)

    def test_part_of_a_session_sees_the_call_before_it(self):  # B2
        data = self.store.session(SLICE_SESSION, {"calls": ["2-3"]})
        self.assertEqual(data["range"], {"from": 2, "to": 3, "n": 6})
        self.assertIsNotNone(data["timeline"][0]["rebuild"])
        self.assertEqual(data["timeline"][0]["rebuild"]["cause"], "expired")
        self.assertIsNone(data["timeline"][1]["rebuild"])
        self.assertEqual(data["detail"]["rebuilds"]["count"], 1)
        card = {h["key"]: h for h in data["habits"]["habits"]}
        self.assertEqual(card["cache"]["detail"]["value"], 1)
        # the result of call 2 is written by call 3 and read again by calls 4 and 5, also those
        # after the part
        tokens = int(8_000 / CHARS_PER_TOKEN)
        cost = {r["key"]: r["result_cost"] for r in data["tools"]}
        self.assertEqual(cost["Bash"], round(tokens * (W_WRITE_5M + 2 * W_CACHE_READ), 1))

    def test_model_filter_sees_the_switch(self):  # B3
        data = self.store.endpoint("cache", {"model": [SONNET]})
        causes = {c["key"]: c["count"] for c in data["rebuilds"]["by_cause"]}
        self.assertEqual(causes["model"], 1)
        self.assertEqual(data["rebuilds"]["count"], 1)
        self.assertEqual(sum(data["series"]["rebuilds"]), 1)  # cache_series
        # one conversation is below MIN_SAMPLE: the count is checked without the minimum
        with mock.patch.dict(habits_module.MIN_SAMPLE, clear=True):
            card = {h["key"]: h for h in self.store.endpoint("habits", {"model": [SONNET]})["habits"]}
        self.assertEqual(card["cache"]["detail"]["value"], 1)

    def test_date_filter_keeps_later_reads(self):
        whole = {r["key"]: r["result_cost"] for r in self.store.endpoint("tools", {})["tools"]}
        day = {r["key"]: r["result_cost"]
               for r in self.store.endpoint("tools", {"to": ["2026-09-01"]})["tools"]}
        self.assertGreater(whole["Grep"], 0)
        self.assertEqual(day["Grep"], whole["Grep"])

    def test_calls_know_their_neighbours_and_repr_works(self):
        calls = self.store.by_session[self._key(SLICE_SESSION)]
        self.assertIsNone(calls[0].prev)
        self.assertIs(calls[2].prev, calls[1])
        self.assertIs(calls[1].next, calls[2])
        self.assertIsNone(calls[-1].next)
        self.assertEqual([c.later for c in calls], [5, 4, 3, 2, 1, 0])
        self.assertEqual(calls[2].ttl_before, 5)
        self.assertNotIn("prev=", repr(calls[2]))
        self.assertEqual(calls[2], calls[2])


SPLIT_SESSION = "33333333-aaaa-bbbb-cccc-000000000000"


class SessionSpanTest(unittest.TestCase):
    """C1, C2, C12a: a session begun on D1 and continued on D2, with a 1 h pause on D2"""

    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.join(cls.tmp.name, "projects")
        day = 24 * 60
        _write_jsonl(os.path.join(cls.root, PROJECT, SPLIT_SESSION + ".jsonl"), [
            _user(0, "start the work"),
            _assistant(1, "d1a", _usage(write=10_000)),
            _assistant(2, "d1b", _usage(cache_read=10_000, write=100)),
            _user(day, "continue the work"),
            _assistant(day + 1, "d2a", _usage(write=10_000)),
            _assistant(day + 2, "d2b", _usage(cache_read=10_000, write=100)),
            _assistant(day + 62, "d2c", _usage(write=10_000)),
            _assistant(day + 63, "d2d", _usage(cache_read=10_000, write=100)),
        ])
        cls.store = api.DataStore(cls.root)
        cls.d1 = api.local_day(api.datetime.datetime.fromisoformat(_ts(1)))
        cls.d2 = cls.d1 + api.datetime.timedelta(days=1)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _list(self, **q):
        return self.store.sessions_list({k: [str(v)] for k, v in q.items()})

    def test_real_start_and_continued(self):
        data = self._list(**{"from": self.d2, "to": self.d2})
        row = data["rows"][0]
        self.assertTrue(row["continued"])
        self.assertEqual(api.local_day(api.datetime.datetime.fromisoformat(row["start"])), self.d1)
        self.assertEqual(row["calls"], 4)  # the numbers stay of the range
        self.assertEqual(sum(data["series"]["sessions"]), 0)  # not started on D2
        whole = self._list()
        self.assertFalse(whole["rows"][0]["continued"])
        self.assertEqual(sum(whole["series"]["sessions"]), 1)

    def test_active_time_leaves_out_pauses(self):
        row = self._list(**{"from": self.d2, "to": self.d2})["rows"][0]
        self.assertEqual(row["duration"], 62.0)
        self.assertEqual(row["active"], 2.0)
        self.assertLess(row["active"], row["duration"])
        self.assertEqual(self._list(sort="active")["sort"], "active")
        detail = self.store.session(SPLIT_SESSION, {})["detail"]
        self.assertLess(detail["active"], detail["duration"])

    def test_offset_past_the_end(self):
        data = self._list(offset=10)
        self.assertEqual((data["total"], data["rows"]), (1, []))


if __name__ == "__main__":
    unittest.main()


def _ctx_call(minutes, context, subagent=False):
    import datetime
    from token_report.transcripts import Call
    t0 = datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.timezone.utc)
    key = ("proj", "s1")
    call = Call(time=t0 + datetime.timedelta(minutes=minutes), model="claude-opus-5",
                session_key=key, file_key=key + ("a1" if subagent else None,),
                agent_id="a1" if subagent else None, is_subagent=subagent,
                usage={"input_tokens": 10, "output_tokens": 50,
                       "cache_read_input_tokens": context, "cache_creation_input_tokens": 0})
    call._finish()
    return call


class ContextPopulationsTest(unittest.TestCase):
    """long context starts at 200k; the cost of a call on the timeline is of the main conversation"""

    def setUp(self):
        from token_report.transcripts import SessionMeta
        self.calls = [_ctx_call(0, 10_000), _ctx_call(1, 250_000), _ctx_call(2, 210_000, subagent=True),
                      _ctx_call(3, 20_000, subagent=True), _ctx_call(4, 180_000)]
        self.stats = aggregate(self.calls, {("proj", "s1"): SessionMeta("proj")}, Namer(False), hotspots=False)

    def test_avg_weighted_of_the_series_is_of_main_calls(self):
        series = api.context_series(self.stats, self.calls)
        main = [c for c in self.calls if not c.is_subagent]
        self.assertEqual(len(series["avg_weighted"]), 1)
        self.assertAlmostEqual(series["avg_weighted"][0], sum(c.weighted for c in main) / len(main),
                               places=1)

    def test_long_buckets_sub_pct(self):
        data = api.context_json(self.stats)
        sub = self.calls[2].weighted
        long_w = self.calls[1].weighted + sub
        self.assertAlmostEqual(data["long_buckets_sub_pct"], 100 * sub / long_w, places=1)
        self.assertEqual(data["long_context"]["threshold"], 200_000)
        self.assertEqual(data["long_context"]["calls"], 1)  # 180k of the main conversation is not long


class WorkTodayLeftOutTest(unittest.TestCase):
    """K7: a period that reaches today drops today's partial day and says so"""

    def test_today_left_out(self):
        i18n.set_lang("en")
        now = api.datetime.datetime.now(api.datetime.timezone.utc)
        base = int((now - _T0).total_seconds() // 60)
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "projects")
            _write_jsonl(os.path.join(root, PROJECT, SESSION + ".jsonl"), [
                _user(base - 2 * 24 * 60, "earlier work"),
                _assistant(base - 2 * 24 * 60 + 1, "a1", _usage(write=10_000)),
                _user(base - 1, "today's work"),
                _assistant(base, "a2", _usage(write=10_000)),
            ])
            data = api.DataStore(root).work({})
        self.assertTrue(data["compare"]["today_left_out"])
