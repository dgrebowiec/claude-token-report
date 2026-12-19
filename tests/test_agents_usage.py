"""The "Agents & skills" view: runs, types and what the loaded text of a skill costs."""
import json
import os
from urllib.parse import urlencode

from tests.test_dashboard_api import _ServerCase
from tests.test_end_to_end import PROJECT, SESSION, _assistant, _usage, _user, _write_jsonl, _ts

from token_report.definitions import _candidates
from token_report.transcripts import load
from token_report.waste import CHARS_PER_TOKEN, kept_weight

BODY = "Base directory for this skill: /home/user/.claude/skills/%s\n\n" + "step " * 2000


IDLE_LINE = "- secret-idle: Never used, but its description is in every conversation."
LISTING = {"type": "attachment", "attachment": {
    "type": "skill_listing", "isInitial": True,
    "content": "- login-check: Checks the login.\n- planner: Runs plans.\n" + IDLE_LINE}}


def _body(minutes, skill, **extra):
    return _user(minutes, [{"type": "text", "text": BODY % skill}], isMeta=True, **extra)


def make_agents(root):
    """a skill called with the Skill tool, the same one preloaded into a subagent, and a typed one"""
    _write_jsonl(os.path.join(root, PROJECT, SESSION + ".jsonl"), [
        dict(LISTING, timestamp=_ts(0)),
        {"type": "attachment", "timestamp": _ts(0), "attachment": {
            "type": "agent_listing_delta", "addedTypes": ["login-scout"],
            "addedLines": ["- login-scout: Scouts: the &lt;login&gt;. (Tools: *)"]}},
        _user(0.5, "check it"),
        _assistant(1, "m1", _usage(write=10_000), tools=[("Skill", {"skill": "login-check"})]),
        _user(1.5, [{"type": "tool_result", "tool_use_id": "tu-m1-0", "content": "Launching skill"}]),
        _body(1.6, "login-check", sourceToolUseID="tu-m1-0"),
        _assistant(2, "m2", _usage(cache_read=10_000, write=5_000)),
        _assistant(3, "m3", _usage(cache_read=15_000, write=100)),
        _user(4, "<command-name>/planner</command-name>"),
        _body(4.1, "planner"),
        _assistant(5, "m4", _usage(cache_read=15_100, write=5_000), tools=[("Agent", {"subagent_type": "login-scout"})]),
    ])
    sub = os.path.join(root, PROJECT, SESSION, "subagents")
    for name, first in (("agent-aaaa1111", 2.1), ("agent-bbbb2222", 10)):
        records = [_user(first, "look around", isSidechain=True)]
        if name == "agent-aaaa1111":
            records.append(_body(first + 0.1, "login-check", isSidechain=True))
            records.append(dict(LISTING, timestamp=_ts(first + 0.1), isSidechain=True))
        records += [_assistant(first + 1, name + "-1", _usage(write=8_000), model="claude-haiku-4-5", isSidechain=True),
                    _assistant(first + 2, name + "-2", _usage(cache_read=8_000, write=200), model="claude-haiku-4-5",
                               isSidechain=True)]
        _write_jsonl(os.path.join(sub, name + ".jsonl"), records)
        with open(os.path.join(sub, name + ".meta.json"), "w", encoding="utf-8") as f:
            json.dump({"agentType": "login-scout", "description": "confidential look",
                       "toolUseId": "tu-m4-0" if name == "agent-bbbb2222" else "tu-gone"}, f)


class AgentsApiTest(_ServerCase):
    make = staticmethod(make_agents)

    def test_runs_and_types(self):
        d = self.get_json("/api/agents")
        calls, _sessions = load(self.root, None, None)
        sub = [c for c in calls if c.is_subagent]
        self.assertEqual(d["sub"]["raw"], sum(c.raw for c in sub))
        self.assertAlmostEqual(d["sub"]["weighted"], sum(c.weighted for c in sub), delta=0.2)
        self.assertEqual(d["total_raw"], sum(c.raw for c in calls))
        self.assertEqual([(t["name"], t["runs"], t["calls"]) for t in d["types"]], [("login-scout", 2, 4)])
        self.assertEqual(d["types"][0]["raw"], d["sub"]["raw"])
        self.assertEqual(d["types"][0]["per_run_raw"], round(d["sub"]["raw"] / 2))
        self.assertEqual(d["n_runs"], 2)
        self.assertEqual({r["task"] for r in d["runs"]}, {"confidential look"})
        self.assertEqual(sum(r["raw"] for r in d["runs"]), d["sub"]["raw"])

    def test_skill_cost_is_its_text(self):
        skills = {r["name"]: r for r in self.get_json("/api/agents")["skills"]["rows"]}
        self.assertEqual({n for n, r in skills.items() if r["uses"]}, {"login-check", "planner"})
        check, planner = skills["login-check"], skills["planner"]
        self.assertEqual((check["main"], check["sub"], check["loads"]), (1, 1, 2))
        self.assertEqual((planner["main"], planner["sub"], planner["loads"]), (1, 0, 1))  # typed: one use
        tokens = int(len(BODY % "login-check") / CHARS_PER_TOKEN)
        self.assertEqual(check["body"], tokens)
        # in the context of 3 later calls of the main conversation and of 2 calls of the subagent
        self.assertEqual(check["text_raw"], tokens * 5)
        calls = load(self.root, None, None)[0]
        main = next(c for c in calls if c.tokens["cache_write_5m"] == 5_000)
        scout = next(c for c in calls if c.is_subagent)
        self.assertAlmostEqual(check["text_weighted"], kept_weight(tokens, 3, main) + kept_weight(tokens, 2, scout), delta=0.2)
        self.assertEqual(planner["text_raw"], int(len(BODY % "planner") / CHARS_PER_TOKEN))

    def test_unused_skill_is_listed(self):
        skills = self.get_json("/api/agents")["skills"]
        self.assertIn("secret-idle", {r["name"] for r in skills["unused"]})
        self.assertEqual(skills["uses"], 3)


    def test_header_costs_without_a_use(self):
        """in the 4 calls of the main conversation and the 2 of the subagent that got the list"""
        skills = self.get_json("/api/agents")["skills"]
        idle = next(r for r in skills["rows"] if r["name"] == "secret-idle")
        tokens = int(len(IDLE_LINE) / CHARS_PER_TOKEN)
        self.assertEqual((idle["uses"], idle["listing"], idle["contexts"]), (0, tokens, 2))
        self.assertEqual((idle["raw"], idle["head_raw"], idle["text_raw"]), (tokens * 6, tokens * 6, 0))
        calls = load(self.root, None, None)[0]
        main, scout = (next(c for c in calls if c.is_subagent is sub) for sub in (False, True))
        self.assertAlmostEqual(idle["weighted"], kept_weight(tokens, 4, main) + kept_weight(tokens, 2, scout), delta=0.2)
        self.assertEqual(skills["idle_raw"], idle["raw"])
        self.assertAlmostEqual(skills["weighted"], skills["text_weighted"] + skills["head_weighted"], delta=0.2)
        self.assertEqual(skills["raw"], sum(r["raw"] for r in skills["rows"]))

    def test_who_loaded_and_what_it_started(self):
        d = self.get_json("/api/agents")
        skills = {r["name"]: r for r in d["skills"]["rows"]}
        self.assertEqual(skills["login-check"]["loaded_by"], [{"name": "", "uses": 1}, {"name": "login-scout", "uses": 1}])
        run = next(r for r in d["runs"] if r["id"] == "bbbb2222")
        planner = skills["planner"]
        self.assertEqual((planner["agents"], planner["agents_raw"]), ([{"name": "login-scout", "uses": 1}], run["raw"]))
        self.assertEqual(skills["login-check"]["agents"], [])  # loaded for an earlier request
        self.assertEqual(d["types"][0]["skills"], [{"name": "login-check", "uses": 1}])

    def test_descriptions(self):
        d = self.get_json("/api/agents")
        self.assertEqual(d["types"][0]["description"], "Scouts: the <login>. (Tools: *)")
        skills = {r["name"]: r["description"] for r in d["skills"]["rows"]}
        self.assertEqual(skills["planner"], "Runs plans.")
        self.assertEqual(skills["secret-idle"], IDLE_LINE.split(": ", 1)[1])

    def definition(self, kind, name):
        return self.request("/api/definition?" + urlencode({"kind": kind, "name": name}))

    def test_full_text_of_a_used_skill_is_what_was_loaded(self):
        d = self.get_json("/api/definition?kind=skill&name=login-check")
        self.assertEqual((d["text"], d["source"]), (BODY % "login-check", "transcript"))

    def test_full_text_from_a_file(self):
        home = os.path.dirname(self.root)
        for path, text in (("skills/secret-idle/SKILL.md", "# idle"), ("agents/scout-file.md", "---\nname: login-scout\n---\nGo")):
            path = os.path.join(home, path)
            self.assertIsNone(self.get_json("/api/definition?kind=%s&name=%s" % (
                ("skill", "secret-idle") if "idle" in path else ("agent", "login-scout")))["text"])
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text)
        idle, scout = (self.get_json("/api/definition?kind=%s&name=%s" % x)
                       for x in (("skill", "secret-idle"), ("agent", "login-scout")))
        self.assertEqual((idle["text"], idle["source"]), ("# idle", "file"))
        self.assertTrue(scout["text"].endswith("Go"))

    def test_only_known_names(self):
        for name in ("nobody", "../../etc/passwd", "/etc/passwd"):
            self.assertEqual(self.definition("skill", name)[0].status, 404, name)
        self.assertEqual(self.definition("file", "login-check")[0].status, 400)

    def test_a_name_is_not_a_path(self):
        for name in ("..", "../x", "a/b", "a\\b", ".hidden", "plug:../x"):
            self.assertEqual(_candidates("skill", name, self.root, ["/p"]), [], name)

    def test_share_in_the_session(self):
        row = next(r for r in self.get_json("/api/agents")["skills"]["rows"] if r["name"] == "login-check")
        part, = row["in_sessions"]
        s = self.get_json("/api/session/" + SESSION)
        same = next(r for r in s["skills"]["rows"] if r["name"] == "login-check")
        self.assertEqual(part["session"], SESSION)
        for key in ("uses", "weighted", "raw", "share", "agents"):
            self.assertEqual(part[key], same[key], key)
        self.assertAlmostEqual(part["share"], 100 * part["weighted"] / s["detail"]["weighted"], delta=0.01)


class PrivateAgentsApiTest(_ServerCase):
    private = True
    make = staticmethod(make_agents)

    def test_no_full_text(self):
        for name in ("login-check", "skill-1"):
            self.assertEqual(self.request("/api/definition?kind=skill&name=" + name)[0].status, 404)

    def test_no_names_leak(self):
        body = self.request("/api/agents")[1]
        for secret in ("login", "planner", "secret-idle", "confidential", "Runs plans", "myproj", "/home/user"):
            self.assertNotIn(secret, body)
        self.assertEqual(json.loads(body)["n_runs"], 2)
