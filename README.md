# claude_token_report

Shows **where your Claude Code tokens actually go**: which activities, models, projects and sessions.
It also shows how much long conversations and an expired cache add to your usage, and what Claude keeps
looking up in every new conversation.

- reads only local transcripts (`~/.claude/projects/**/*.jsonl`)
- sends nothing and calls no API, so it uses **0 tokens**
- Python 3.8+, standard library only, no dependencies
- English by default, Polish with `-l pl`
- Linux (tested by hand); macOS and Windows are covered by CI
  ([![tests](https://github.com/dgrebowiec/claude-token-report/actions/workflows/tests.yml/badge.svg)](https://github.com/dgrebowiec/claude-token-report/actions/workflows/tests.yml))

## Dashboard

An interactive dashboard in the browser: a local server recalculates the data on the fly and runs as long
as the command does (Ctrl+C stops it). It has filters, charts over time and a habit card that tells you
what to change to use fewer tokens.

![Dashboard](docs/screenshots/dashboard-overview.png)

<table>
<tr>
<td><img src="docs/screenshots/dashboard-skills.png" alt="Skills"><br><sub>Agents &amp; skills: what each skill costs and starts</sub></td>
<td><img src="docs/screenshots/dashboard-session.png" alt="One session"><br><sub>One session: context, compactions, cache rewrites</sub></td>
</tr>
</table>

<sub>Screenshots use synthetic demo data.</sub>

Views: Overview, Habits, Efficiency, Cache, Context, Tools, Agents & skills, Models and projects, Sessions, Trend.
The header has a PL | EN switch, and weighted and raw tokens stand side by side in every view.

- **Overview**: weighted tokens, cache hit, calls, sessions and the top signals.
- **Habits**: per area good / needs work / bad, what it costs and what to do first.
- **Agents & skills**: every subagent run and every skill with its cost. A skill also costs when nobody uses it,
  because its name and description go into each conversation. Click a row for its description, the agents started
  with it, its share in each session and its whole text.
- **Sessions**: a searchable list; open one for its timeline of calls, context and cache rewrites.
- **Trend**: the habit card week by week, and recent weeks against earlier ones.

```bash
claude-token-report dashboard                 # starts the server and opens the browser
claude-token-dashboard --session current      # shortcut command, opens the newest session here
claude-token-report dashboard --no-browser --port 9000 --days 30 --private
```

Main options: `--days N` (load only the last N days), `--port N` (default `8765`), `--private` (hide project,
agent and skill names and prompt text), `-l en|pl`. The server listens on `127.0.0.1` only and sends nothing anywhere;
use `--private` before sharing a screenshot. All options, the views and privacy details:
[docs/usage.md](docs/usage.md#dashboard-options-and-details) and [docs/references/dashboard.md](docs/references/dashboard.md).

## Install

Works on Linux, macOS and Windows, anywhere Claude Code keeps its transcripts in
`~/.claude/projects` (on Windows `%USERPROFILE%\.claude\projects`).

**As a command** (recommended), with [pipx](https://pipx.pypa.io) or [uv](https://docs.astral.sh/uv/):

```bash
pipx install git+https://github.com/dgrebowiec/claude-token-report
# or: uv tool install git+https://github.com/dgrebowiec/claude-token-report
claude-token-report --help
```

Update with `pipx upgrade claude-token-report` (or `uv tool upgrade claude-token-report`);
`claude-token-report --version` shows which version you have.
Try it once without installing: `uvx --from git+https://github.com/dgrebowiec/claude-token-report claude-token-report`

**Or just clone it**, since there is nothing to install:

```bash
git clone https://github.com/dgrebowiec/claude-token-report.git
cd claude-token-report
python3 claude_token_report.py --help
```

Examples below use `claude-token-report`; from a clone type `python3 claude_token_report.py` instead
(on Windows usually `py claude_token_report.py`).

## Report

```bash
claude-token-report                        # last 7 days in the terminal
claude-token-report --daily --days 14      # + each day's rise/fall
claude-token-report --short                # main numbers, activities, models, heaviest conversations
claude-token-report --list                 # recent sessions
claude-token-report --session 1a2b3c       # one session in detail
claude-token-report --html report.html --private   # shareable HTML, no names or prompts
claude-token-report --md report.md         # Markdown for Claude to analyze
claude-token-report --explain              # what raw and weighted tokens mean
```

![HTML report](docs/screenshots/report-html.png)

Terminal example, report options, presets and the interactive configurator:
[docs/usage.md](docs/usage.md#example-report).

## What it measures

**Raw tokens** count all text that went through the model equally, so the number is huge and mostly cheap
cache reads. **Weighted tokens** are the main measure: each token counted by how heavily it uses your limit
(cache read x0.1, new input x1, cache write x1.25 / x2, output x5, times the model weight). The weights are
Anthropic's public price ratios, an approximation and not an official limit formula. This report is for
subscriptions, so it shows tokens, not money. Details: [docs/usage.md](docs/usage.md#two-measures).

## More

[docs/usage.md](docs/usage.md): all options, one session in detail, project map for `CLAUDE.md`, Bash noise
and skills, expired cache and long conversations, development. Changes: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
