"""Reading Claude Code transcripts (~/.claude/projects/**/*.jsonl) into model calls and sessions."""
from __future__ import annotations

import bisect
import datetime
import glob
import html
import json
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Iterator, List, NamedTuple, Optional, Set, Tuple

from .pricing import TTL_MINUTES, context_size, split_usage, ttl_after, weighted_by_type

SessionKey = Tuple[str, str]                  # (project dir, main session id)
FileKey = Tuple[str, str, Optional[str]]      # SessionKey + agent id / "sidechain" / None


class TranscriptFile(NamedTuple):
    path: str
    proj_dir: str
    session_id: str
    agent_id: Optional[str]  # None for the main conversation


class Compaction(NamedTuple):
    """one `compact_boundary` record: when, in which file, and what `compactMetadata` says
    (None where an old transcript has no such field)"""
    time: datetime.datetime
    file_key: FileKey
    trigger: Optional[str] = None  # "manual" / "auto"
    pre: Optional[int] = None  # tokens of the conversation the summary was made from
    post: Optional[int] = None  # tokens after the compaction
    duration_ms: Optional[int] = None  # how long the summarising call took


def _compaction(t: datetime.datetime, file_key: FileKey, meta: Any) -> Compaction:
    meta = meta if isinstance(meta, dict) else {}

    def num(key: str) -> Optional[int]:
        v = meta.get(key)
        return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None
    trigger = meta.get("trigger")
    return Compaction(t, file_key, trigger if isinstance(trigger, str) else None,
                      num("preTokens"), num("postTokens"), num("durationMs"))


class Prompt(NamedTuple):
    time: datetime.datetime
    kind: str  # "prompt" (typed by the user), "skill_command" (/name of a skill listed in the session,
    # e.g. /koordynator plan.md), "command" (other slash commands: /clear, /compact, /model opus)
    # or "notif" (background task notification). The kinds in REQUEST_KINDS are user requests.
    text: str


class SkillLoad(NamedTuple):
    """the text of a skill put into a conversation file: after a Skill call (tool_id), or without
    one for a typed /name and for a skill preloaded into a subagent"""
    time: datetime.datetime
    file_key: FileKey
    folder: str  # name of the skill's directory (a plugin skill has no plugin prefix here)
    chars: int
    tool_id: Optional[str]
    path: str = ""  # the transcript with the text: skill_text()


class SkillListing(NamedTuple):
    """the skill list put into a conversation file: at its start, again after a /compact, and for
    skills added later. Subagents that can use skills get one too"""
    time: datetime.datetime
    file_key: FileKey
    skills: Dict[str, int]  # skill -> chars of its line


REQUEST_KINDS = ("prompt", "skill_command")  # the Prompt kinds that count as a user request


@dataclass
class SessionMeta:
    proj_dir: str
    cwd: Optional[str] = None
    topic: str = ""  # the first real request
    prompts: List[Prompt] = field(default_factory=list)
    compactions: List[Compaction] = field(default_factory=list)
    git_branch: Optional[str] = None
    version: Optional[str] = None  # of Claude Code
    ultracode: List[datetime.datetime] = field(default_factory=list)  # when it was switched on
    skills: Dict[str, int] = field(default_factory=dict)  # skill -> chars of its listing line
    skill_loads: List[SkillLoad] = field(default_factory=list)  # skill texts put into the conversation
    listings: List[SkillListing] = field(default_factory=list)  # every skill list, subagents' too
    # ("skill" | "agent", name) -> (when, the description Claude was given), the latest one
    descriptions: Dict[Tuple[str, str], Tuple[datetime.datetime, str]] = field(default_factory=dict)
    # first call of each main conversation file, whatever the loaded window: a conversation starts
    # inside an analysed range only when its first call is there
    first_calls: Dict[FileKey, datetime.datetime] = field(default_factory=dict)
    continued: Set[FileKey] = field(default_factory=set)  # files that open with a compact summary


@dataclass
class Call:
    """one API call (one model response), deduplicated by message id"""
    time: datetime.datetime
    model: str
    session_key: SessionKey
    file_key: FileKey
    agent_id: Optional[str]
    is_subagent: bool
    usage: Optional[Dict[str, Any]] = None
    tools: Dict[Any, Tuple[str, Dict[str, Any]]] = field(default_factory=dict)
    agent_type: Optional[str] = None
    agent_task: Optional[str] = None  # the Agent tool's description of the subagent's job
    agent_tool: Optional[str] = None  # id of the Agent tool use that started the subagent
    result_chars: Dict[Any, int] = field(default_factory=dict)  # tool id -> chars of its result
    effort: Optional[str] = None  # effort level the call ran with (low ... max)
    speed: Optional[str] = None  # "fast" in fast mode
    text_chars: int = 0  # characters of the visible text the model wrote (thinking is not stored)
    # filled in by _finish() once the last usage record of the message is known
    tokens: Dict[str, int] = field(default_factory=dict)
    weighted_by_type: Dict[str, float] = field(default_factory=dict)
    weighted: float = 0.0
    context: int = 0
    # filled in by load() from the whole loaded window, so a part of it (a filter, a slice of a
    # session) still sees the calls around it; None for a call built by hand (tests).
    # prev / next: the previous / next call of the same conversation file (None at its ends);
    # later: calls of the file after this one up to its next /compact (they re-read its results);
    # ttl_before: cache lifetime in minutes set by the last cache write before this call
    prev: Optional["Call"] = field(default=None, repr=False, compare=False)
    next: Optional["Call"] = field(default=None, repr=False, compare=False)
    later: Optional[int] = field(default=None, repr=False, compare=False)
    ttl_before: Optional[float] = field(default=None, repr=False, compare=False)

    def _finish(self) -> None:
        self.tokens = split_usage(self.usage or {})
        self.weighted_by_type = weighted_by_type(self.tokens, self.model)
        self.weighted = sum(self.weighted_by_type.values())
        self.context = context_size(self.tokens)

    @property
    def raw(self) -> int:
        return sum(self.tokens.values())


# --------------------------------------------------------------------------- files

def default_root() -> str:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    return os.path.join(base, "projects")


def _agent_id(filename: str) -> str:
    stem = filename[:-len(".jsonl")]
    return stem[len("agent-"):] if stem.startswith("agent-") else stem


def _is_agent_file(filename: str) -> bool:
    return filename != "journal.jsonl"  # a Workflow run's log, not a conversation


def transcript_files(root: str) -> Iterator[TranscriptFile]:
    """<root>/<project>/<session>.jsonl and <root>/<project>/<session>/subagents/<agent>.jsonl,
    also deeper: subagents/workflows/<run>/<agent>.jsonl for the agents of a Workflow run"""
    for path in glob.glob(os.path.join(root, "*", "**", "*.jsonl"), recursive=True):
        rel = os.path.relpath(path, root).split(os.sep)
        if len(rel) == 2:
            yield TranscriptFile(path, rel[0], rel[1][:-len(".jsonl")], None)
        elif len(rel) >= 4 and rel[2] == "subagents" and _is_agent_file(rel[-1]):
            yield TranscriptFile(path, rel[0], rel[1], _agent_id(rel[-1]))


def _main_transcripts(root: str) -> Iterator[Tuple[float, TranscriptFile]]:
    """(mtime, file) of every main conversation transcript"""
    for tf in transcript_files(root):
        if tf.agent_id:
            continue
        try:
            yield os.path.getmtime(tf.path), tf
        except OSError:
            continue


def find_session(root: str, ident: Optional[str]) -> Optional[Tuple[SessionKey, List[TranscriptFile]]]:
    """most recent main transcript whose id equals ident or starts with it (>= 6 chars) ('latest' = newest),
    together with the transcripts of its subagents"""
    ident = (ident or "latest").lower()
    best = None
    for mtime, tf in _main_transcripts(root):
        sid = tf.session_id.lower()
        if ident in ("latest", "last"):
            score = 1
        elif sid == ident:
            score = 3
        elif len(ident) >= 6 and sid.startswith(ident):
            score = 2
        else:
            continue
        if best is None or (score, mtime) > best[0]:
            best = ((score, mtime), tf)
    if not best:
        return None
    main = best[1]
    files = [main]
    pattern = os.path.join(os.path.dirname(main.path), main.session_id, "subagents", "**",
                           "*.jsonl")
    for path in sorted(glob.glob(pattern, recursive=True)):
        if not _is_agent_file(os.path.basename(path)):
            continue
        files.append(TranscriptFile(path, main.proj_dir, main.session_id,
                                    _agent_id(os.path.basename(path))))
    return (main.proj_dir, main.session_id), files


def project_slug(cwd: str) -> str:
    """the folder name Claude Code gives a working directory under <root>: every character
    other than a letter or digit becomes '-' (/home/me/my.app -> -home-me-my-app,
    C:\\Users\\x\\proj -> C--Users-x-proj)"""
    if not re.match(r"^(?:[A-Za-z]:[\\/]|[\\/])", cwd):  # /home/x, C:\\Users\\x, \\\\server: already absolute
        cwd = os.path.abspath(cwd)
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def current_session(root: str, cwd: str) -> Optional[str]:
    """id of the newest main conversation of the project at `cwd` (subagent files excluded)"""
    slug = project_slug(cwd)
    found = [(m, tf) for m, tf in _main_transcripts(root) if tf.proj_dir == slug]
    return max(found, key=lambda x: x[0])[1].session_id if found else None


def recent_sessions(root: str, n: int) -> List[Tuple[float, TranscriptFile]]:
    """the n most recently used main transcripts, newest first"""
    return sorted(_main_transcripts(root), reverse=True)[:n]


# --------------------------------------------------------------------------- prompts

_STRIP_BLOCKS = re.compile(
    r"<(system-reminder|local-command-stdout|local-command-stderr|local-command-caveat)>"
    r".*?</\1>", re.S)
_AGENT_ID = re.compile(r"agentId:\s*([0-9a-zA-Z_-]{6,40})")
_SKILL_LINE = re.compile(r"^- ([^\s:][^:\n]*): ", re.M)  # "- name: description" in skill_listing


def _user_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(x.get("text", "") for x in content
                        if isinstance(x, dict) and x.get("type") == "text")
    return ""


def _clean_prompt(txt: str) -> str:
    txt = _STRIP_BLOCKS.sub(" ", txt or "")
    command = re.search(r"<command-name>(.*?)</command-name>", txt, re.S)
    args = re.search(r"<command-args>(.*?)</command-args>", txt, re.S)
    if command:
        txt = command.group(1).strip() + " " + (args.group(1).strip() if args else "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


_SKILL_BODY = re.compile(r"Base directory for this skill: *([^\n]+)")  # first line of a loaded skill


def skill_text(load: SkillLoad) -> str:
    """the text of a loaded skill, read again from its transcript; "" when it is gone"""
    try:
        with open(load.path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "Base directory for this skill" not in line:
                    continue
                try:
                    record = json.loads(line)
                    if not record.get("isMeta") or _parse_time(record["timestamp"]) != load.time:
                        continue
                    text = _user_text(record["message"].get("content"))
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if len(text) == load.chars and _SKILL_BODY.match(text):
                    return text
    except OSError:
        pass
    return ""


def _is_tool_result(x: Any) -> bool:
    return isinstance(x, dict) and x.get("type") == "tool_result"


# --------------------------------------------------------------------------- parsing

def _parse_time(value: Any) -> datetime.datetime:
    return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))


class _Loader:
    def __init__(self, start: Optional[datetime.datetime], end: Optional[datetime.datetime]):
        self.start, self.end = start, end
        self.calls: Dict[str, Call] = {}
        self.sessions: Dict[SessionKey, SessionMeta] = {}
        # subagent type: from <agent>.meta.json, or matched Agent tool_use -> its result's agentId
        self.type_by_agent_meta: Dict[str, str] = {}
        self.task_by_agent_meta: Dict[str, str] = {}
        self.tool_by_agent_meta: Dict[str, str] = {}
        self.type_by_tool_use: Dict[str, str] = {}
        self.agent_by_tool_use: Dict[str, str] = {}
        self.task_by_tool_use: Dict[str, str] = {}
        self.result_chars: Dict[str, int] = {}  # tool_use id -> size of the tool result
        self.seen_loads: Set[Any] = set()  # skill loads and listings already counted (a resumed file repeats them)

    def in_window(self, t: datetime.datetime) -> bool:
        return (self.start is None or t >= self.start) and (self.end is None or t <= self.end)

    def read_file(self, tf: TranscriptFile, skip_old: bool) -> None:
        try:
            if skip_old and self.start and datetime.datetime.fromtimestamp(
                    os.path.getmtime(tf.path), datetime.timezone.utc) < self.start:
                return  # file not touched inside the window
        except OSError:
            return
        if tf.agent_id:
            self._read_agent_meta(tf)
        sess = self.sessions.setdefault((tf.proj_dir, tf.session_id), SessionMeta(tf.proj_dir))
        try:
            fh = open(tf.path, encoding="utf-8", errors="replace")
        except OSError:
            return
        with fh:
            for line in fh:
                if '"timestamp"' not in line:
                    continue
                try:
                    record = json.loads(line)
                    t = _parse_time(record["timestamp"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                self._record(record, t, tf, sess)

    def _read_agent_meta(self, tf: TranscriptFile) -> None:
        try:
            with open(tf.path[:-len(".jsonl")] + ".meta.json", encoding="utf-8") as f:
                meta = json.load(f)
            if meta.get("agentType"):
                self.type_by_agent_meta[tf.agent_id] = meta["agentType"]
            if meta.get("description"):
                self.task_by_agent_meta[tf.agent_id] = str(meta["description"])
            if meta.get("toolUseId"):
                self.tool_by_agent_meta[tf.agent_id] = str(meta["toolUseId"])
        except (OSError, ValueError):
            pass

    def _record(self, record: Dict[str, Any], t: datetime.datetime, tf: TranscriptFile,
                sess: SessionMeta) -> None:
        if not sess.cwd and record.get("cwd"):
            sess.cwd = record["cwd"]
        if not tf.agent_id:
            sess.git_branch = record.get("gitBranch") or sess.git_branch
            sess.version = record.get("version") or sess.version
        message = record.get("message") or {}
        if not isinstance(message, dict):
            message = {}
        sidechain = bool(record.get("isSidechain"))
        file_key = (tf.proj_dir, tf.session_id, tf.agent_id or ("sidechain" if sidechain else None))
        kind = record.get("type")
        if file_key[2] is None and file_key not in sess.first_calls:
            if kind == "user" and record.get("isCompactSummary"):
                sess.continued.add(file_key)  # a continuation after a compact / resume
        if kind == "system" and record.get("subtype") == "compact_boundary":
            sess.compactions.append(_compaction(t, file_key, record.get("compactMetadata")))
        elif kind == "assistant":
            self._assistant(message, record, t, tf, file_key, bool(tf.agent_id) or sidechain)
        elif kind == "user":
            self._skill_load(message, record, t, file_key, sess, tf.path)
            self._user(message, record, t, sess, bool(tf.agent_id) or sidechain)
        elif kind == "attachment" and isinstance(record.get("attachment"), dict) and \
                record["attachment"].get("type") == "ultra_effort_enter" and not tf.agent_id:
            sess.ultracode.append(t)
        elif kind == "attachment" and isinstance(record.get("attachment"), dict) and \
                record["attachment"].get("type") == "skill_listing" and self.in_window(t):
            lines = self._skill_listing(record["attachment"])
            skills = {name: len(line) for name, line in lines.items()}
            self._describe(sess, "skill", t, lines)
            if not tf.agent_id:
                sess.skills.update(skills)
            seen = ("listing", record.get("uuid") or (file_key, t))
            if skills and seen not in self.seen_loads:
                self.seen_loads.add(seen)
                sess.listings.append(SkillListing(t, file_key, skills))

        elif kind == "attachment" and isinstance(record.get("attachment"), dict) and \
                record["attachment"].get("type") == "agent_listing_delta" and self.in_window(t):
            names, lines = record["attachment"].get("addedTypes"), record["attachment"].get("addedLines")
            if isinstance(names, list) and isinstance(lines, list):
                self._describe(sess, "agent", t, dict(zip(map(str, names), map(str, lines))))

    @staticmethod
    def _describe(sess: SessionMeta, kind: str, t: datetime.datetime, lines: Dict[str, str]) -> None:
        """remembers the text after "- name: " of each listing line"""
        for name, line in lines.items():
            old = sess.descriptions.get((kind, name))
            if old is None or t >= old[0]:
                prefix = f"- {name}: "
                text = line[len(prefix):] if line.startswith(prefix) else line
                # the listing has &lt; for <; the same text is in every conversation: one copy in memory
                sess.descriptions[(kind, name)] = (t, sys.intern(html.unescape(text).strip()))

    @staticmethod
    def _skill_listing(attachment: Dict[str, Any]) -> Dict[str, str]:
        """the skills Claude was told about in the conversation (the first listing is complete,
        later ones add new skills); each is a line "- name: description" """
        text = attachment.get("content") if isinstance(attachment.get("content"), str) else ""
        names = attachment.get("names")
        if isinstance(names, list):  # exact: a plugin skill's name has a colon, a bullet inside
            starts = []          # a description looks like a skill line
            for name in names:
                at = ("\n" + text).find(f"\n- {name}: ")
                if at >= 0:
                    starts.append((at, name))
        else:
            starts = [(m.start(), m.group(1).strip()) for m in _SKILL_LINE.finditer(text)]
        starts.sort()
        ends = [at for at, _ in starts[1:]] + [len(text)]
        return {name: text[at:end] for (at, name), end in zip(starts, ends)}

    def _assistant(self, message: Dict[str, Any], record: Dict[str, Any], t: datetime.datetime,
                   tf: TranscriptFile, file_key: FileKey, is_subagent: bool) -> None:
        content = message.get("content") if isinstance(message.get("content"), list) else []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_use" and \
                    block.get("name") in ("Agent", "Task") and block.get("id"):
                tool_input = block.get("input") or {}
                self.type_by_tool_use[block["id"]] = tool_input.get(
                    "subagent_type") or "general-purpose"
                self.task_by_tool_use[block["id"]] = str(tool_input.get("description") or "")
        model = message.get("model") or "?"
        msg_id = message.get("id") or record.get("requestId") or record.get("uuid")
        if not is_subagent and file_key[2] is None and model != "<synthetic>" and msg_id:
            sess = self.sessions[(tf.proj_dir, tf.session_id)]
            if file_key not in sess.first_calls or t < sess.first_calls[file_key]:
                sess.first_calls[file_key] = t
        if not self.in_window(t) or model == "<synthetic>" or not msg_id:
            return
        call = self.calls.get(msg_id)
        if call is None:
            call = self.calls[msg_id] = Call(
                time=t, model=model, session_key=(tf.proj_dir, tf.session_id),
                file_key=file_key, agent_id=tf.agent_id, is_subagent=is_subagent,
                effort=record.get("effort"))
        if message.get("usage"):
            call.usage = message["usage"]  # a message is logged in parts; the last usage wins
            call.speed = call.usage.get("speed") or call.speed
        for i, block in enumerate(content):
            if isinstance(block, dict) and block.get("type") == "text" and \
                    isinstance(block.get("text"), str):
                call.text_chars += len(block["text"])
            if isinstance(block, dict) and block.get("type") == "tool_use":
                call.tools[block.get("id") or (len(call.tools), i)] = (
                    block.get("name"), block.get("input") or {})

    def _user(self, message: Dict[str, Any], record: Dict[str, Any], t: datetime.datetime,
              sess: SessionMeta, is_subagent: bool) -> None:
        content = message.get("content")
        is_result = isinstance(content, list) and any(_is_tool_result(x) for x in content)
        if is_result:
            self._remember_agent_ids(content)
            self._remember_result_sizes(content)
        if is_result or is_subagent or record.get("isMeta") or record.get("isCompactSummary"):
            return
        raw = _user_text(content)
        if "<task-notification>" in raw:
            summary = re.search(r"<summary>(.*?)(</summary>|$)", raw, re.S)
            text, kind = _clean_prompt(summary.group(1) if summary else raw), "notif"
        else:
            text, kind = _clean_prompt(raw), "prompt"
            if "<command-name>" in raw or (text.startswith("/") and len(text.split()) == 1):
                kind = "command"
        if not text or text.startswith(("Caveat:", "[Request interrupted")):
            return
        bare_command = text.startswith("/") and len(text.split()) == 1
        if kind == "prompt" and not sess.topic and not bare_command:  # (commands never are)
            sess.topic = text[:150]
        if self.in_window(t):
            sess.prompts.append(Prompt(t, kind, text[:300]))

    def _skill_load(self, message: Dict[str, Any], record: Dict[str, Any], t: datetime.datetime,
                    file_key: FileKey, sess: SessionMeta, path: str) -> None:
        if not record.get("isMeta") or not self.in_window(t):
            return
        text = _user_text(message.get("content"))
        match = _SKILL_BODY.match(text)
        if not match:
            return
        tool_id = record.get("sourceToolUseID")
        seen = tool_id or (file_key, t)
        if seen in self.seen_loads:
            return
        self.seen_loads.add(seen)
        folder = re.split(r"[\\/]", match.group(1).strip().rstrip("\\/"))[-1]
        sess.skill_loads.append(SkillLoad(t, file_key, folder, len(text), tool_id, path))

    def _remember_result_sizes(self, content: List[Any]) -> None:
        """how much text each tool result put into the conversation (images are not counted)"""
        for x in content:
            if _is_tool_result(x) and x.get("tool_use_id"):
                self.result_chars[x["tool_use_id"]] = len(_user_text(x.get("content")))

    def _remember_agent_ids(self, content: List[Any]) -> None:
        """an Agent tool result says which subagent transcript (agentId) it came from"""
        for x in content:
            if _is_tool_result(x) and x.get("tool_use_id") in self.type_by_tool_use:
                match = _AGENT_ID.search(_user_text(x.get("content")))
                if match:
                    self.agent_by_tool_use[x["tool_use_id"]] = match.group(1)

    def result(self) -> Tuple[List[Call], Dict[SessionKey, SessionMeta]]:
        type_by_agent = dict(self.type_by_agent_meta)
        task_by_agent = dict(self.task_by_agent_meta)
        for tool_use_id, agent_id in self.agent_by_tool_use.items():
            type_by_agent.setdefault(agent_id, self.type_by_tool_use.get(tool_use_id))
            task_by_agent.setdefault(agent_id, self.task_by_tool_use.get(tool_use_id, ""))
        tool_by_agent = {agent_id: tool_id for tool_id, agent_id in self.agent_by_tool_use.items()}
        tool_by_agent.update(self.tool_by_agent_meta)
        out = []
        for call in self.calls.values():
            if not call.usage:
                continue
            call.agent_type = type_by_agent.get(call.agent_id) if call.is_subagent else None
            call.agent_task = task_by_agent.get(call.agent_id) if call.is_subagent else None
            call.agent_tool = tool_by_agent.get(call.agent_id) if call.is_subagent else None
            call.result_chars = {tid: self.result_chars[tid] for tid in call.tools
                                 if tid in self.result_chars}
            call._finish()
            out.append(call)
        out.sort(key=lambda c: c.time)
        _link_calls(out, self.sessions)
        for sess in self.sessions.values():
            _mark_skill_commands(sess)
        return out, self.sessions


def _mark_skill_commands(sess: SessionMeta) -> None:
    """a slash command naming a skill of the session is a request (`skill_command`); done after
    loading, because the skill listing can come later in the file than the command"""
    if not sess.skills:
        return
    sess.prompts = [p._replace(kind="skill_command")
                    if p.kind == "command" and p.text.startswith("/")
                    and p.text.split()[0].lstrip("/") in sess.skills else p
                    for p in sess.prompts]


def _link_calls(calls: List[Call], sessions: Dict[SessionKey, SessionMeta]) -> None:
    """fills prev, next, later and ttl_before of the calls (sorted by time), file by file"""
    compactions: Dict[FileKey, List[datetime.datetime]] = {}
    for meta in sessions.values():
        for comp_item in meta.compactions:
            compactions.setdefault(comp_item[1], []).append(comp_item[0])
    by_file: Dict[FileKey, List[Call]] = {}
    for call in calls:
        by_file.setdefault(call.file_key, []).append(call)
    for file_key, file_calls in by_file.items():
        comp = sorted(compactions.get(file_key, []))
        times = [c.time for c in file_calls]
        ttl: float = TTL_MINUTES["5m"]
        for index, call in enumerate(file_calls):
            call.prev = file_calls[index - 1] if index else None
            call.next = file_calls[index + 1] if index + 1 < len(file_calls) else None
            later = len(file_calls) - index - 1
            i = bisect.bisect_right(comp, call.time)  # the first /compact after the call
            if i < len(comp):
                later = min(later, max(0, bisect.bisect_left(times, comp[i]) - index - 1))
            call.later = later
            call.ttl_before = ttl
            ttl = ttl_after(call.tokens, ttl)


def load(root: str, start: Optional[datetime.datetime], end: Optional[datetime.datetime],
         files: Optional[Iterable[TranscriptFile]] = None
         ) -> Tuple[List[Call], Dict[SessionKey, SessionMeta]]:
    """Parses transcripts (all under root, or just `files`).
    Returns the calls inside [start, end] sorted by time, and metadata of every session read."""
    loader = _Loader(start, end)
    for tf in (files if files is not None else transcript_files(root)):
        loader.read_file(tf, skip_old=files is None)
    return loader.result()
