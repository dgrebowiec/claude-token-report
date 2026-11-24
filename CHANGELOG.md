# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
- Pricing for Fable 5.2 and Mythos 5.2; Sonnet 5.5 as a reference model.
- `--no-news` and a one-time what's-new notice at the top of the reports.

### Changed
- One local-day rule for the text report and the dashboard; partial weeks are marked and left out
  of trend comparisons.

Earlier versions: see the git history.
