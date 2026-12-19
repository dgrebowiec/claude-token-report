"""The full text of one skill or agent, read only when it is asked for.

A skill that was used: the text Claude was given, from the transcript of its last load. Otherwise,
and for an agent, the file on this disk: of the user, of a project where it was listed, or of an
installed plugin. Built-in ones have no file. Only names seen in the transcripts are looked up and
a name is never used as a path before _SAFE accepts it.
"""
from __future__ import annotations

import glob
import json
import os
import re
from typing import TYPE_CHECKING, Any, Dict, List, Mapping, NamedTuple, Optional

from .agents_usage import _full_name
from .transcripts import skill_text

if TYPE_CHECKING:
    from .transcripts import SessionKey, SessionMeta

KINDS = ("skill", "agent")
MAX_CHARS = 400_000  # a longer text is cut
_SAFE = re.compile(r"[\w-][\w. -]*")  # one file or folder name: no separators, no leading dot


class Definition(NamedTuple):
    text: str
    source: str  # "transcript" or "file"
    time: Optional[Any]  # when it was loaded (transcript)
    path: str  # "" for a transcript
    cut: bool


def _loaded(name: str, sessions: Mapping["SessionKey", "SessionMeta"]) -> Optional[Definition]:
    loads = [x for m in sessions.values() for x in m.skill_loads if _full_name(x.folder, m.skills) == name]
    for load in sorted(loads, key=lambda x: x.time, reverse=True):
        text = skill_text(load)
        if text:
            return Definition(text[:MAX_CHARS], "transcript", load.time, "", len(text) > MAX_CHARS)
    return None


def _plugin_dirs(home: str, plugin: str) -> List[str]:
    """the folders of the installed plugin with this name (its manifest's, not the folder's)"""
    out = []
    try:
        with open(os.path.join(home, "plugins", "installed_plugins.json"), encoding="utf-8") as f:
            plugins = json.load(f)["plugins"]
        folders = [str(x["installPath"]) for installs in plugins.values() for x in installs]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []
    for folder in folders:
        for manifest in (os.path.join(".claude-plugin", "plugin.json"), "plugin.json"):
            try:
                with open(os.path.join(folder, manifest), encoding="utf-8") as f:
                    if json.load(f).get("name") == plugin:
                        out.append(folder)
                        break
            except (OSError, ValueError, AttributeError):
                continue
    return out


def _candidates(kind: str, name: str, home: str, cwds: List[str]) -> List[str]:
    plugin, _, short = name.rpartition(":")
    if not _SAFE.fullmatch(short):
        return []
    if plugin:
        bases = _plugin_dirs(home, plugin)
    else:  # a project's own definition goes before the user's
        bases = [os.path.join(c, ".claude") for c in cwds] + [home]
    tails = ([("skills", short, "SKILL.md"), ("commands", short + ".md")] if kind == "skill"
             else [("agents", short + ".md")])
    paths = [os.path.join(b, *tail) for b in bases for tail in tails]
    if kind == "agent":  # the file can have another name than the agent
        paths += [p for b in bases for p in sorted(glob.glob(os.path.join(glob.escape(b), "agents", "**", "*.md"),
                                                             recursive=True)) if _declares(p, short)]
    return paths


def _declares(path: str, name: str) -> bool:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            head = f.read(4000)
    except OSError:
        return False
    return re.search(r"^name:\s*[\"']?" + re.escape(name) + r"[\"']?\s*$", head, re.M) is not None


def definition(kind: str, name: str, sessions: Mapping["SessionKey", "SessionMeta"], home: str
               ) -> Optional[Definition]:
    """`home`: the Claude config folder (~/.claude); None when there is no text to show"""
    if kind == "skill":
        loaded = _loaded(name, sessions)
        if loaded:
            return loaded
    seen: Dict[str, Any] = {}  # project folder -> when it last listed the name
    for meta in sessions.values():
        listed = meta.descriptions.get((kind, name))
        if listed and meta.cwd and (meta.cwd not in seen or listed[0] > seen[meta.cwd]):
            seen[meta.cwd] = listed[0]
    for path in _candidates(kind, name, home, sorted(seen, key=lambda c: seen[c], reverse=True)):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read(MAX_CHARS + 1)
        except OSError:
            continue
        return Definition(text[:MAX_CHARS], "file", None, path, len(text) > MAX_CHARS)
    return None
