"""Roadmap: skill gap -> prerequisite-aware order -> dates that fit the student's time."""
import datetime as dt

from .content import SUBJECTS, TOPICS
from .knowledge import MASTERED
from .personal import study_dates

BASIC_OK = 0.45        # below this a prerequisite is added to the plan
REVISION_SHARE = 0.15  # part of the time kept for final revision before an exam


def build(state, weights, done, hours_per_day, today, exam_date=None, study_days=(), enough=MASTERED):
    done = set(done)
    items = {}
    for tid, w in weights.items():
        if tid not in done and state[tid] < enough:
            items[tid] = {"weight": w, "kind": "goal"}
    known = [t for t in weights if t not in items]

    # pull in weak prerequisites, however deep
    stack = list(items)
    while stack:
        tid = stack.pop()
        for pre in TOPICS[tid]["prereqs"]:
            if pre not in items and pre not in done and state[pre] < BASIC_OK:
                items[pre] = {"weight": weights.get(pre, items[tid]["weight"] * 0.5), "kind": "foundation"}
                stack.append(pre)

    for tid, it in items.items():
        full = TOPICS[tid]["hours"] * (0.5 if it["kind"] == "foundation" else 1)
        it["hours"] = max(1.0, round(full * max(0.3, 1 - state[tid]) * 2) / 2)
        it["gap"] = max(0.0, 1 - state[tid])

    order, placed, last = [], set(), None
    while len(order) < len(items):
        ready = [t for t in items if t not in placed
                 and all(p not in items or p in placed for p in TOPICS[t]["prereqs"])]

        def score(t):
            it = items[t]
            unlocks = sum(items[d]["weight"] for d in items
                          if d not in placed and t in TOPICS[d]["prereqs"])
            s = (it["weight"] * it["gap"] + 0.4 * unlocks) / it["hours"] ** 0.5   # big gaps first, long units a little later
            return s * (1.35 if TOPICS[t]["subject"] == last else 1)

        pick = max(ready, key=lambda t: (score(t), t))
        order.append(pick)
        placed.add(pick)
        last = TOPICS[pick]["subject"]

    days = (exam_date - today).days if exam_date else None
    has_deadline = days is not None and days > 0
    on = sum((today + dt.timedelta(days=i)).weekday() in study_days for i in range(days)) if has_deadline and study_days else days
    capacity = on * hours_per_day * (1 - REVISION_SHARE) if has_deadline else None
    later = set()
    if capacity is not None:
        total = sum(items[t]["hours"] for t in order)
        size = {}
        for t in order:
            size[TOPICS[t]["subject"]] = size.get(TOPICS[t]["subject"], 0) + 1
        while total > capacity and len(order) - len(later) > 1:
            kept = [t for t in order if t not in later]
            free = [t for t in kept if not any(t in TOPICS[d]["prereqs"] for d in kept)]
            left = {}
            for t in kept:
                left[TOPICS[t]["subject"]] = left.get(TOPICS[t]["subject"], 0) + 1

            def value(t):      # the fewer units a subject has left, the more each one counts, so no paper is dropped whole
                s = TOPICS[t]["subject"]
                return items[t]["weight"] * items[t]["gap"] / items[t]["hours"] * size[s] / left[s]

            drop = min(free, key=value)
            later.add(drop)
            total -= items[drop]["hours"]

    calendar, dates = study_dates(today, study_days), []

    def date_at(hours):
        k = int(max(0, hours) // hours_per_day)
        while len(dates) <= k:
            dates.append(next(calendar))
        return dates[k]

    plan, used = [], 0.0
    for tid in [t for t in order if t not in later] + [t for t in order if t in later]:
        it, t = items[tid], TOPICS[tid]
        row = {"topic": tid, "title": t["title"], "subject": SUBJECTS[t["subject"]]["name"],
               "code": SUBJECTS[t["subject"]]["code"], "unit": t["unit"], "keywords": t["keywords"],
               "hours": it["hours"], "mastery": round(state[tid], 3), "kind": it["kind"],
               "optional": tid in later}
        if tid not in later:
            row["start"] = date_at(used).isoformat()
            used += it["hours"]
            row["end"] = date_at(used - 0.01).isoformat()
            row["week"] = (dt.date.fromisoformat(row["start"]) - today).days // 7 + 1
        row["why"] = _why(tid, it, state, items, days if has_deadline else None)
        plan.append(row)

    finish = date_at(used - 0.01) if used else today
    return {"items": plan, "known": known, "hours": round(used, 1), "finish": finish.isoformat(),
            "days_left": days, "skipped": len(later), "capacity": round(capacity, 1) if capacity else None}


def _why(tid, it, state, items, days):
    pct = round(state[tid] * 100)
    unlocked = [TOPICS[d]["title"] for d in items if tid in TOPICS[d]["prereqs"]]
    if it["kind"] == "foundation":
        text = f"Added because you need it first for {unlocked[0]}." if unlocked else "Added as a basic you need first."
    elif pct < 30:
        text = f"Your estimated mastery is only {pct}%, so this is a big gap."
    elif pct < 60:
        text = f"You know part of this ({pct}%), so it needs less time than a new topic."
    else:
        text = f"You are close to mastering this ({pct}%). A short push finishes it."
    if unlocked and it["kind"] == "goal":
        text += f" It also unlocks {unlocked[0]}."
    return text
