# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.5.0]

### Added
- Dashboard view "Agents & skills": subagents by type and run by run, skill uses over time, and for every skill
  the cost of its text and of its header (paid in every conversation and subagent, used or not), who
  loaded it, the agents started with it and its share in each session. A click on a skill or an agent type
  opens its description and details under the row, with a button that loads its whole text. The session page lists its skills too.
- Weighted and raw tokens side by side in every dashboard view: cards, tables, bars, legends and tooltips.

### Changed
- Dashboard tables show the token columns first, mark hidden columns with a shadow and keep the first
  column in place while scrolling; long hints are folded; Sessions opens on the list, charts are in a tab.
- Project names in the dashboard are shortened to the folder name (full name on hover).

### Fixed
- The dashboard could show "This view is coming" instead of the data when the page started too fast.

## [1.4.0]

### Added
- Interactive dashboard: `claude-token-report dashboard` starts a local server (127.0.0.1 only) and
  opens it in the browser; nothing starts automatically. Filters by period, project and model, with
  overview, cache, context, tools, models and projects views and charts over time (drag to zoom).
- Habit card: habits rated good / minor / needs work / bad by their share of your cost, with a
  do-first list and a one-sentence conclusion per card.
- Sessions view with a session timeline you can zoom, and a weighted/raw ratio chart.
- The dashboard opens on the last 7 days; Trend covers the whole history until you pick a period.
- Trend by week and recent-vs-earlier comparison, with your own before/after split date.
- Efficiency view: work done for the tokens spent.
- `claude-token-dashboard` command (same options as `claude-token-report dashboard`, also
  `python3 -m token_report.dashboard`).
- Default dashboard port is 8765, so a second start reuses the running dashboard; if another program holds
  8765, a free port is used (one line says so). An explicit `--port N` stays strict.
- Remembered dashboard port: `--port N --save-port` saves it (setting `dashboard_port` in the settings
  file), the env variable `CLAUDE_TOKEN_REPORT_PORT` overrides it for one run. Order: `--port` > env >
  saved > 8765; env and saved values fall back to a free port like the default. Invalid values are
  ignored with one warning line.
- GitHub Actions CI on Linux, macOS and Windows (Python 3.8 and 3.12); Windows project folder names
  (`C:\Users\x\proj` -> `C--Users-x-proj`) are matched by `--session current`.
- Starting the dashboard on a port where it already runs opens the running one instead of failing
  (a `--private` request is never served by a server without `--private`).
- `--session ID|current` opens a session directly (`current` = newest session of this directory's project).
- Language switch `PL | EN` in the dashboard header (remembered in the browser; `-l` sets the default)
  and raw token counts in brackets next to the weighted ones.
- Pricing for Fable 5.2 and Mythos 5.2; Sonnet 5.5 as a reference model.
- `--no-news` and a what's-new notice at the top of the reports (a week in the terminal, a day in HTML).

### Changed
- The overview timeline (and the sparkline) shows every day or week of the chosen period, with zeros
  for days without calls.
- One local-day rule for the text report and the dashboard; partial weeks are marked and left out
  of trend comparisons.

### Fixed
- Windows: file paths in session details and `cd` paths in hotspots use `/`, so project files are
  recognised and no backslashes appear.

Earlier versions: see the git history.
