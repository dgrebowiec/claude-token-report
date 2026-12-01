"""Habit trend: the habit card computed for every ISO week of the selected calls, and the last
weeks compared with the weeks before them.

A week's card comes from `aggregate(..., hotspots=False)` (fast), so the areas that need the
project map and the waste analysis (`NEEDS_HOTSPOTS`) are left out of the trend. The weeks are
local calendar weeks (Monday to Sunday); a week is aggregated on its own calls, but every call
knows its predecessor from the whole conversation (`Call.prev`), so a rebuild whose previous call
is in the week before is seen (the reports and the store load the period before the selected one).
"""
from __future__ import annotations

import collections
import datetime
from dataclasses import dataclass, field
from typing import (TYPE_CHECKING, Any, Dict, List, Mapping, Optional, OrderedDict, Sequence,
                    Tuple)

from ..habits import NA, NEEDS_HOTSPOTS, STATUS_ORDER, Habit, habit_score, habits
from ..i18n import L
from ..periods import local_day
from ..stats import FEW_CALLS, aggregate, week_key
from ..waste import _skill_usage

if TYPE_CHECKING:
    from ..naming import Namer
    from ..transcripts import Call, SessionKey, SessionMeta

COMPARE_WEEKS = 4  # "the last 4 weeks vs the 4 before"
MIN_WEEKS = 2  # fewer weeks in the range: too little history for a trend
# "no change": a difference within STABLE_SHARE of the smaller value, but at least STABLE_ABS and
# at most STABLE_CAP in the metric's unit (an assumption: the week-to-week noise of the owner's
# history is 0.3-2.0 p.p., so 1 p.p. is its middle; the cap keeps 84% -> 93% a change)
STABLE_SHARE = 0.1
STABLE_ABS = {"%": 1.0, "count": 0.5, "tokens": 1000.0, "points": 3.0}
STABLE_CAP = {"%": 3.0, "points": 5.0}
BETTER, WORSE, SAME = "better", "worse", "same"


def week_start(call: "Call") -> datetime.date:
    """the Monday of the local calendar week of a call"""
    day = local_day(call.time)
    return day - datetime.timedelta(days=day.weekday())


def split_weeks(calls: Sequence["Call"]) -> "OrderedDict[datetime.date, List[Call]]":
    """calls (in time order) by the Monday of their week, every week from the first to the last
    one present (weeks without calls get an empty list)"""
    out: "OrderedDict[datetime.date, List[Call]]" = collections.OrderedDict()
    for c in calls:
        out.setdefault(week_start(c), []).append(c)
    if not out:
        return out
    first, last = min(out), max(out)
    full: "OrderedDict[datetime.date, List[Call]]" = collections.OrderedDict()
    day = first
    while day <= last:
        full[day] = out.get(day, [])
        day += datetime.timedelta(days=7)
    return full


@dataclass
class WeekCard:
    """the habit card of one week, reduced to what the trend shows"""
    calls: int
    weighted: float
    score: Optional[int]
    counts: Dict[str, int]
    areas: List[Habit] = field(default_factory=list)  # without the NEEDS_HOTSPOTS areas
    skipped: List[Tuple[str, str]] = field(default_factory=list)  # (key, title) left out


def card_of(calls: Sequence["Call"], sessions: Mapping["SessionKey", "SessionMeta"],
            namer: "Namer", span: Tuple[Optional[datetime.date], Optional[datetime.date]] = (None, None),
            by_model: bool = False) -> WeekCard:
    """the habit card of a set of calls without the project map (fast); the Namer is used, so the
    caller holds the DataStore lock"""
    stats = aggregate(list(calls), sessions, namer, hotspots=False, span=span)
    _skill_usage(calls, sessions, stats.waste, span)  # cheap: the overhead area subtracts its cost
    full = habits(stats, calls, sessions, namer, hotspots=False, by_model=by_model)
    card = [h for h in full if h.key not in NEEDS_HOTSPOTS]
    sc = habit_score(card, stats.weighted)
    return WeekCard(len(calls), stats.weighted, sc.score, sc.counts, card,
                    [(h.key, h.title) for h in full if h.key in NEEDS_HOTSPOTS])


def change(earlier: Optional[float], recent: Optional[float], unit: str,
           higher_is_better: bool = False) -> Optional[str]:
    """BETTER / WORSE / SAME from earlier to recent, None when one of them is unknown"""
    if earlier is None or recent is None:
        return None
    delta = recent - earlier
    tol = STABLE_SHARE * min(abs(earlier), abs(recent))
    tol = max(min(tol, STABLE_CAP.get(unit, tol)), STABLE_ABS.get(unit, 0.0))
    if abs(delta) <= tol:
        return SAME
    return BETTER if (delta > 0) == higher_is_better else WORSE


def _value(h: Optional[Habit]) -> Optional[float]:
    if h is None or h.status == NA:
        return None
    v = h.metric.get("value")
    return None if v is None else round(float(v), 2)


def _side(card: Optional[WeekCard], key: str) -> Dict[str, Any]:
    h = next((x for x in card.areas if x.key == key), None) if card else None
    return {"value": _value(h), "status": h.status if h else NA}


def _point(key: str, h: Optional[Habit]) -> Dict[str, Any]:
    return {"week": key, "value": _value(h), "status": h.status if h else NA}


def _now(keys: Sequence[str], partial: Sequence[bool], by_week: Sequence[Optional[Habit]]
         ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """(now, current) of an area: `now` is the last week that is not partial and has a value
    (the number, the status and the footer all come from it), `current` the last week when it
    is partial (the week in progress, shown apart), else None"""
    now = next((_point(k, h) for k, p, h in reversed(list(zip(keys, partial, by_week)))
                if not p and _value(h) is not None), None)
    current = _point(keys[-1], by_week[-1]) if keys and partial[-1] else None
    return now, current


def _range(mondays: Sequence[datetime.date]) -> Dict[str, str]:
    return {"from": mondays[0].isoformat(),
            "to": (mondays[-1] + datetime.timedelta(days=6)).isoformat(), "weeks": len(mondays)}


def compare_windows(mondays: Sequence[datetime.date], split: Optional[datetime.date] = None
                    ) -> Optional[Tuple[List[datetime.date], List[datetime.date]]]:
    """(earlier, recent) weeks: the last min(COMPARE_WEEKS, n // 2) weeks and as many before
    them; None with fewer than MIN_WEEKS weeks. With `split` (the user's own date): every week
    that ends before it, and every week that starts on or after it (the week containing the date
    belongs to neither); None when one side has no week."""
    if split is not None:
        week = datetime.timedelta(days=6)
        earlier = [m for m in mondays if m + week < split]
        recent = [m for m in mondays if m >= split]
        return (earlier, recent) if earlier and recent else None
    n = len(mondays)
    if n < MIN_WEEKS:
        return None
    k = min(COMPARE_WEEKS, n // 2)
    return list(mondays[n - 2 * k:n - k]), list(mondays[n - k:])


def partial_weeks(weeks: Mapping[datetime.date, Sequence["Call"]],
                  start: Optional[datetime.date] = None, end: Optional[datetime.date] = None
                  ) -> Dict[datetime.date, Tuple[int, bool]]:
    """Monday -> (days with data, partial): a week is partial when the period (`start`..`end`)
    begins or ends inside it, so a project first used on a Friday is not a short week. Such weeks
    are drawn marked and left out of the comparison windows, so they do not look like a drop.
    Without a period it is the first and last day with data."""
    days = {m: len({local_day(c.time) for c in calls}) for m, calls in weeks.items()}
    if start is None or end is None:
        seen = [d for calls in weeks.values() for d in {local_day(c.time) for c in calls}]
        if not seen:
            return {m: (0, False) for m in weeks}
        start, end = min(seen), max(seen)
    week = datetime.timedelta(days=6)
    return {m: (days[m], m < start or m + week > end) for m in weeks}


def trends_json(weeks: Sequence[Tuple[datetime.date, WeekCard]],
                earlier: Optional[WeekCard], recent: Optional[WeekCard],
                windows: Optional[Tuple[List[datetime.date], List[datetime.date]]],
                coverage: Optional[Mapping[datetime.date, Tuple[int, bool]]] = None,
                split: Optional[datetime.date] = None) -> Dict[str, Any]:
    """the /api/trends answer (without its filters): one point per week for the overall score
    and for every area, and the comparison of the two windows"""
    week_rows = []
    for monday, w in weeks:
        y, n, _ = monday.isocalendar()
        week_rows.append({
            "key": f"{y}-W{n:02d}",
            "label": week_key(datetime.datetime.combine(monday, datetime.time(12))),
            "start": monday.isoformat(),
            "end": (monday + datetime.timedelta(days=6)).isoformat(),
            "calls": w.calls, "weighted": round(w.weighted, 1),
            "uncertain": w.calls < FEW_CALLS,
            "days": (coverage or {}).get(monday, (7, False))[0],
            "partial": (coverage or {}).get(monday, (7, False))[1],
            "score": w.score,
            # the score comes from the rated areas only (the rest is "na": no data or below MIN_SAMPLE)
            "rated": sum(1 for h in w.areas if h.status != NA), "areas": len(w.areas),
            "counts": {s: w.counts.get(s, 0) for s in STATUS_ORDER},
        })
    # titles, units and limits from any week that has the areas (they are the same every week)
    template = next((w.areas for _, w in reversed(weeks) if w.areas), [])
    skipped = next((w.skipped for _, w in reversed(weeks) if w.skipped), [])
    keys = [r["key"] for r in week_rows]
    partial = [r["partial"] for r in week_rows]
    areas = []
    for t in template:
        by_week = [next((x for x in w.areas if x.key == t.key), None) for _, w in weeks]
        up = bool(t.thresholds.get("higher_is_better"))
        unit = t.metric.get("unit", "")
        e = _side(earlier, t.key) if windows else {"value": None, "status": NA}
        r = _side(recent, t.key) if windows else {"value": None, "status": NA}
        now, current = _now(keys, partial, by_week)
        areas.append({
            "key": t.key, "title": t.title, "unit": unit, "thresholds": t.thresholds,
            "values": [_value(h) for h in by_week],
            "statuses": [h.status if h else NA for h in by_week],
            "costs": [round(h.cost_weighted, 1) if h else 0.0 for h in by_week],
            "earlier": e, "recent": r, "now": now, "current": current,
            "change": change(e["value"], r["value"], unit, up),
        })
    score = None
    if windows:
        a = earlier.score if earlier else None
        b = recent.score if recent else None
        score = {"earlier": a, "recent": b, "change": change(a, b, "points", True)}
    enough = windows is not None
    if split is not None:
        message = L(f"Brak pełnych tygodni po obu stronach daty {split.isoformat()} . Niepełne tygodnie się nie liczą. Wybierz inną datę albo wróć do domyślnego porównania.",
                    f"No full weeks on both sides of {split.isoformat()} . Partial weeks do not count. Pick another date or reset to the default comparison.")
    else:
        message = L(
            f"Za mało historii: trend potrzebuje co najmniej {MIN_WEEKS} pełnych tygodni danych. Niepełne tygodnie się nie liczą.",
            f"Too little history: a trend needs at least {MIN_WEEKS} full weeks of data. Partial weeks do not count.")
    return {
        "weeks": week_rows,
        "areas": areas,
        "compare": {"earlier": _range(windows[0]), "recent": _range(windows[1]),
                    "score": score, "split": split.isoformat() if split else None} if windows else None,
        "split": split.isoformat() if split else None,
        "enough_history": enough,
        "message": None if enough else message,
        "skipped": [{"key": k, "title": t} for k, t in skipped],
        "few_calls": FEW_CALLS,
    }
