---
name: token-optimize
description: Propose concrete changes (CLAUDE.md lines, settings, skills to disable, Bash output limits) that cut token use in this project. Local only - reads ~/.claude/projects transcripts, sends nothing anywhere, and changes nothing without your explicit OK for each change.
disable-model-invocation: true
allowed-tools: Bash(claude-token-report skill-data *) Bash(python3 -m token_report skill-data *) Read Glob Grep
metadata:
  installed-by: claude-token-report
---

1. Run `claude-token-report skill-data optimize` (fallback: `python3 -m token_report skill-data optimize`).
   It lists this project's habits that cost the most, each with its share of usage and a suggested action.
2. Read only what you need to make the changes concrete: this project's `CLAUDE.md`, `.claude/settings.json`,
   and the list of installed skills. Do not edit anything yet.
3. Propose a numbered list of concrete changes, for example a line to add to `CLAUDE.md`, a setting, a skill
   to disable (`disable-model-invocation: true`), a limit on Bash output. For each: the exact diff, which
   habit it addresses, and the expected saving (use the habit's percentage as an upper bound, say so).
4. Ask which numbers to apply. Edit NOTHING until the user explicitly agrees to that specific change, and
   apply only the agreed ones. Nothing is sent anywhere.
