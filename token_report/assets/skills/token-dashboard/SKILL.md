---
name: token-dashboard
description: Open the claude-token-report dashboard in the browser. Local only - reads ~/.claude/projects transcripts, sends nothing anywhere, uses no model tokens.
disable-model-invocation: true
argument-hint: "[--days N] [--private]"
allowed-tools: Bash(claude-token-dashboard *) Bash(python3 -m token_report.dashboard *)
metadata:
  installed-by: claude-token-report
---

Start the token dashboard without blocking this session.

1. Run `claude-token-dashboard $ARGUMENTS` with the Bash tool in the background (`run_in_background: true`).
   If the command is not found, run `python3 -m token_report.dashboard $ARGUMENTS` instead; if that fails too,
   tell the user to install the package (`pipx install claude-token-report`) and stop.
2. Read the first lines of its output and report the dashboard URL in one line. If it says a dashboard
   is already running, say so and give that URL.

Do nothing else. Do not read transcripts yourself.
