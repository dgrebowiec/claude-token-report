"""Tool usage: how often each tool ran, how large its results were and what they cost.

A result's size is estimated from its text (`CHARS_PER_TOKEN` ≈ 2.1 characters per token, measured). The
"result cost" counts that the result stays in the conversation: it is written to the cache once
and read again on every later call of the same conversation file (the same method as the shell
noise in waste.py). The "weighted" column is the tool's share of the weighted tokens of the calls
that used it, split between a call's tools like the activities are.
"""
from __future__ import annotations

import heapq
import os
import statistics
from dataclasses import dataclass, field
from typing import (TYPE_CHECKING, Any, Dict, Iterable, Iterator, List, Mapping, NamedTuple,
                    Optional, Set, Tuple)

from .classify import call_activities, classify_tool
from .waste import ToolResult, iter_tool_results, result_raw, result_weight

if TYPE_CHECKING:
    from .naming import Namer
    from .transcripts import Call, SessionKey

INPUT_CHARS = 120  # a command or pattern in top_results is cut to this length
_PATH_KEYS = ("file_path", "notebook_path", "path")


def tool_key(name: Any, namer: Optional["Namer"] = None) -> Tuple[str, str, Optional[str]]:
    """(key, display name, MCP server) of a tool; MCP tools are told apart by server and tool.
    With a private namer the server is anonymised (`mcp-N`) in all three."""
    name = str(name or "?")
    if name.startswith("mcp__"):
        parts = name.split("__", 2)
        server = parts[1] if len(parts) > 1 else name
        tool = parts[2] if len(parts) > 2 else ""
        if namer and namer.private:
            server = namer.mcp(server)
            name = f"mcp__{server}__{tool}" if len(parts) > 2 else f"mcp__{server}"
        return name, f"MCP {server}: {tool}" if tool else f"MCP {server}", server
    return name, name, None


@dataclass
class ToolRow:
    key: str  # the tool's name in the transcript, e.g. "Read", "mcp__github__search"
    name: str  # display name
    activity: str  # activity key of classify_tool (for Bash: the most common over its uses)
    server: Optional[str] = None  # MCP server
    uses: int = 0
    session_keys: Set["SessionKey"] = field(default_factory=set)
    sizes: List[int] = field(default_factory=list)  # estimated tokens of the known results
    weighted: float = 0.0  # share of the weighted tokens of the calls that used it
    raw: float = 0.0  # the same share of their raw tokens
    result_cost: float = 0.0  # weighted tokens of writing and re-reading its results
    result_raw: float = 0.0  # raw tokens of the same
    details: Dict[str, int] = field(default_factory=dict)  # Skill: skill -> uses; Agent: type
    activities: Dict[str, int] = field(default_factory=dict, repr=False)  # activity -> uses

    @property
    def sessions(self) -> int:
        return len(self.session_keys)

    def top_activities(self, n: int = 3) -> List[Tuple[str, float]]:
        """the n most common activities of the tool's uses with their share of all its uses, in
        percent (only Bash is told apart into sub-activities; the shares sum to at most 100)"""
        if not self.uses:
            return []
        top = sorted(self.activities.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
        return [(k, 100.0 * c / self.uses) for k, c in top]

    @property
    def results(self) -> int:
        """uses with a known result size"""
        return len(self.sizes)

    @property
    def tokens(self) -> int:
        return sum(self.sizes)

    @property
    def median(self) -> float:
        return statistics.median(self.sizes) if self.sizes else 0.0

    @property
    def max(self) -> int:
        return max(self.sizes) if self.sizes else 0


def _detail(res: ToolResult, namer: Optional["Namer"]) -> Optional[str]:
    if res.name == "Skill":
        skill = str(res.input.get("skill") or "")
        return (namer.skill(skill) if namer else skill) if skill else None
    if res.name in ("Agent", "Task"):
        kind = str(res.input.get("subagent_type") or "")
        return (namer.agent_type(kind) if namer else kind) if kind else None
    return None


def iter_tool_shares(calls: Iterable["Call"], sessions: Optional[Mapping[Any, Any]] = None
                     ) -> Iterator[Tuple[ToolResult, float]]:
    """(tool result, its share of its call, 0..1) for every tool use"""
    shares: Dict[int, Dict[Any, float]] = {}  # id(call) -> tool id -> share of the call
    for res in iter_tool_results(calls, sessions):
        call = res.call
        if id(call) not in shares:
            shares[id(call)] = {tid: share for tid, (_, share)
                                in zip(call.tools, call_activities(call))}
        yield res, shares[id(call)][res.tool_id]


def tool_usage(calls: Iterable["Call"], namer: Optional["Namer"] = None,
               sessions: Optional[Mapping[Any, Any]] = None) -> List[ToolRow]:
    """one row per tool, the most expensive results first"""
    rows: Dict[str, ToolRow] = {}
    for res, share in iter_tool_shares(calls, sessions):
        call = res.call
        key, name, server = tool_key(res.name, namer)
        row = rows.get(key)
        if row is None:
            activity = classify_tool(res.name, res.input)
            if server and activity.startswith("mcp:") and namer and namer.private:
                activity = "mcp:" + server
            row = rows[key] = ToolRow(key, name, activity, server)
        row.uses += 1
        if res.name == "Bash":
            act = classify_tool(res.name, res.input)
            row.activities[act] = row.activities.get(act, 0) + 1
            row.activity = max(row.activities, key=lambda k: row.activities[k])
        row.session_keys.add(call.session_key)
        row.weighted += call.weighted * share
        row.raw += call.raw * share
        if res.tokens is not None:
            row.sizes.append(res.tokens)
            row.result_cost += result_weight(res.tokens, res)
            row.result_raw += result_raw(res.tokens, res)
        detail = _detail(res, namer)
        if detail:
            row.details[detail] = row.details.get(detail, 0) + 1
    return sorted(rows.values(), key=lambda r: (-r.result_cost, -r.weighted, r.key))


# --------------------------------------------------------------------------- largest results

class TopResult(NamedTuple):
    tool: str  # key as in ToolRow
    name: str
    call: "Call"
    tokens: int
    result_cost: float
    input: str  # short description of the input ("" when hidden)
    hidden: bool  # the input is hidden by --private
    result_raw: float = 0.0


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= INPUT_CHARS else text[:INPUT_CHARS - 1] + "…"


def _home_path(path: str) -> str:
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + os.sep) else path


def describe_input(name: str, tool_input: Mapping[str, Any],
                   namer: Optional["Namer"] = None) -> Tuple[str, bool]:
    """(short description, hidden) of a tool's input: the path, the command, the pattern ...
    With a private namer only file names are shown (anonymised); commands and text are hidden."""
    private = bool(namer and namer.private)
    path = next((str(tool_input[k]) for k in _PATH_KEYS if tool_input.get(k)), "")
    if name == "Skill":
        skill = str(tool_input.get("skill") or "")
        return (namer.skill(skill) if namer else skill), False
    if name in ("Agent", "Task"):
        kind = str(tool_input.get("subagent_type") or "")
        kind = namer.agent_type(kind) if namer else kind
        if private:
            return kind, False
        task = str(tool_input.get("description") or "")
        return _short(" — ".join(x for x in (kind, task) if x)), False
    if name in ("Grep", "Glob"):
        if private:
            return (namer.file(path) if path else ""), True
        pattern = str(tool_input.get("pattern") or "")
        return _short(pattern + (f"  ({_home_path(path)})" if path else "")), False
    if path:
        return (namer.file(path) if private else _home_path(path)), False
    if private:
        return "", any(isinstance(v, str) and v for v in tool_input.values())
    for key in ("command", "url", "query", "pattern", "prompt"):
        if tool_input.get(key):
            return _short(str(tool_input[key])), False
    text = next((str(v) for v in tool_input.values() if isinstance(v, str) and v), "")
    return _short(text), False


def top_results(calls: Iterable["Call"], n: int, namer: Optional["Namer"] = None,
                sessions: Optional[Mapping[Any, Any]] = None) -> List[TopResult]:
    """the n largest single tool results, the largest first"""
    best = heapq.nlargest(n, (r for r in iter_tool_results(calls, sessions) if r.tokens),
                          key=lambda r: (r.tokens, r.call.time))
    out = []
    for res in best:
        key, name, _ = tool_key(res.name, namer)
        text, hidden = describe_input(str(res.name), res.input, namer)
        out.append(TopResult(key, name, res.call, res.tokens or 0,
                             result_weight(res.tokens or 0, res),
                             text, hidden, result_raw(res.tokens or 0, res)))
    return out


def tool_totals(rows: Iterable[ToolRow]) -> Dict[str, Any]:
    rows = list(rows)
    return {"uses": sum(r.uses for r in rows), "results": sum(r.results for r in rows),
            "tokens": sum(r.tokens for r in rows),
            "result_cost": sum(r.result_cost for r in rows),
            "result_raw": sum(r.result_raw for r in rows), "raw": sum(r.raw for r in rows),
            "weighted": sum(r.weighted for r in rows)}

