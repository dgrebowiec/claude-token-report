---
name: token-session
description: Summarize token usage of the current Claude Code session and name its costliest habit. Local only - reads ~/.claude/projects transcripts, sends nothing anywhere, changes nothing.
disable-model-invocation: true
allowed-tools: Bash(claude-token-report skill-data *) Bash(python3 -m token_report skill-data *) Bash(claude-token-dashboard *) Bash(python3 -m token_report.dashboard *)
metadata:
  installed-by: claude-token-report
---

1. Run `claude-token-report skill-data session` (fallback: `python3 -m token_report skill-data session`).
   It prints about 5 lines for this directory's newest session. Do not read transcripts or JSON yourself.
2. In the background (`run_in_background: true`) run `claude-token-dashboard --session current` (fallback
   `python3 -m token_report.dashboard --session current`) so the dashboard opens on this session.
3. Answer in 3-4 sentences, no headings: how much this session used (weighted tokens, calls, time), the
   costliest problem with its percentage of usage, and one concrete action the user can take now. Add the
   dashboard URL in one short line if it printed one.
