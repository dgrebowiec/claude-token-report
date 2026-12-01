"""Display names of projects, files and prompts — anonymised with --private."""
from __future__ import annotations

import os
import re
from typing import Dict, Optional, Tuple

from .transcripts import SessionMeta

_WORKTREE = re.compile(r"^(.*?)[/\\]\.claude[/\\]worktrees[/\\]([^/\\]+)")
# subagent types that ship with Claude Code; user-defined ones are anonymised with --private
_BUILTIN_AGENTS = {"general-purpose", "Explore", "Plan", "fork", "claude", "statusline-setup",
                   "claude-code-guide", "workflow-subagent"}


def split_worktree(cwd: str) -> Tuple[str, Optional[str]]:
    """(main checkout, worktree name) of a Claude Code worktree under .claude/worktrees/"""
    match = _WORKTREE.search(cwd)
    return (match.group(1), match.group(2)) if match else (cwd, None)


class Namer:
    def __init__(self, private: bool):
        self.private = private
        self._projects: Dict[str, str] = {}
        self._files: Dict[str, str] = {}
        self._agents: Dict[str, str] = {}
        self._skills: Dict[str, str] = {}
        self._mcp: Dict[str, str] = {}

    def project(self, meta: Optional[SessionMeta], proj_dir: str) -> str:
        cwd = meta.cwd if meta else None
        name = self._project_path(cwd) if cwd else proj_dir
        if not self.private:
            return name
        base = name.replace(" [worktree]", "")
        if base not in self._projects:
            self._projects[base] = f"project-{len(self._projects) + 1}"
        return self._projects[base] + (" [worktree]" if base != name else "")

    def _project_path(self, cwd: str) -> str:
        """~-relative working directory; a Claude Code worktree counts as its main project"""
        home = os.path.expanduser("~")
        cwd, worktree = split_worktree(cwd)
        if cwd == home:
            name = "~"
        elif cwd.startswith(home + os.sep):
            name = "~/" + cwd[len(home) + 1:]
        else:
            name = cwd
        if worktree:
            name += " [worktree]" if self.private else f" [worktree {worktree}]"
        return name

    def file(self, path: str) -> str:
        base = os.path.basename(path)
        if not self.private:
            return base
        if path not in self._files:
            ext = os.path.splitext(base)[1]
            self._files[path] = f"file-{len(self._files) + 1}{ext}"
        return self._files[path]

    def agent_type(self, name: str) -> str:
        if not self.private or name in _BUILTIN_AGENTS:
            return name
        if name not in self._agents:
            self._agents[name] = f"agent-{len(self._agents) + 1}"
        return self._agents[name]

    def mcp(self, server: str) -> str:
        if not self.private:
            return server
        return self._mcp.setdefault(server, f"mcp-{len(self._mcp) + 1}")

    def activity(self, key: str) -> str:
        """an activity key (classify) with the MCP server anonymised (`mcp:mcp-N`) when private"""
        return "mcp:" + self.mcp(key[4:]) if key.startswith("mcp:") else key

    def skill(self, name: str) -> str:
        if not self.private:
            return name
        return self._skills.setdefault(name, f"skill-{len(self._skills) + 1}")

    def topic(self, text: Optional[str]) -> str:
        return "" if self.private else (text or "")
