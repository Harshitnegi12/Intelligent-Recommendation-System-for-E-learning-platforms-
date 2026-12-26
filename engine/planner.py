"""Roadmap: skill gap -> prerequisite-aware order, nearest exam first -> dates that fit the student's time."""
import datetime as dt
import math

from .content import SUBJECTS, TOPICS
from .knowledge import MASTERED
from .personal import study_dates

BASIC_OK = 0.45        # below this a prerequisite is added to the plan
REVISION_SHARE = 0.15  # part of the time kept for final revision before an exam


def build(state, weights, done, hours_per_day, today, exam_date=None, study_days=(), enough=MASTERED, exams=None):
    """exams: {subject: date of its own exam}. A subject without one uses exam_date, if there is one."""
    exams = exams or {}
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

    # The last day for every unit: its own exam, or the earlier exam of a unit that needs it first.
    common = exam_date if exam_date and exam_date > today else None
    due = {t: exams.get(TOPICS[t]["subject"], common) if items[t]["kind"] == "goal" else None for t in items}
    stack = [t for t in items if due[t]]
    while stack:
        t = stack.pop()
        for pre in TOPICS[t]["prereqs"]:
            if pre in items and (due[pre] is None or due[pre] > due[t]):
                due[pre] = due[t]
                stack.append(pre)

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

        first = min(due[t] or dt.date.max for t in ready)
        pick = max((t for t in ready if (due[t] or dt.date.max) == first), key=lambda t: (score(t), t))
        order.append(pick)
        placed.add(pick)
        last = TOPICS[pick]["subject"]

    def time_until(date):
        """Study hours before this day."""
        n = (date - today).days
        return hours_per_day * (sum((today + dt.timedelta(days=i)).weekday() in study_days for i in range(n)) if study_days else n)

    ends = sorted({d for d in due.values() if d})
    days = (ends[-1] - today).days if ends else (exam_date - today).days if exam_date else None
    capacity = time_until(ends[-1]) * (1 - REVISION_SHARE) if ends else None
    later, size = set(), {}
    for t in order:
        size[TOPICS[t]["subject"]] = size.get(TOPICS[t]["subject"], 0) + 1
    for end in ends:       # everything due by this exam has to fit before it, together with the exams before
        room = time_until(end) * (1 - REVISION_SHARE)
        while True:
            left = [t for t in order if t not in later]
            kept = [t for t in left if due[t] and due[t] <= end]
            needed = {p for t in left for p in TOPICS[t]["prereqs"]}
            unused = [t for t in kept if items[t]["kind"] == "foundation" and t not in needed]
            if unused:           # what needed it was dropped
                later.update(unused)
                continue
            if len(kept) < 2 or sum(items[t]["hours"] for t in kept) <= room:
                break
            count = {}
            for t in left:
                if items[t]["kind"] == "goal":
                    count[TOPICS[t]["subject"]] = count.get(TOPICS[t]["subject"], 0) + 1
            goals = [t for t in kept if items[t]["kind"] == "goal"]
            # first units nothing else needs, then the basics; the last unit of a subject only when there is not even an hour for each
            free = [t for t in goals if t not in needed and count[TOPICS[t]["subject"]] > 1] or [t for t in kept if t not in goals] \
                or (goals if len(goals) > room else [])
            if not free:
                break

            def value(t):      # the fewer units a subject has left, the more each one counts, so no paper is dropped whole
                s = TOPICS[t]["subject"]
                return items[t]["weight"] * items[t]["gap"] / items[t]["hours"] * size[s] / count.get(s, 1)

            later.add(min(free, key=value))

    calendar, dates = study_dates(today, study_days), []

    def date_at(hours):
        k = int(max(0, hours) // hours_per_day)
        while len(dates) <= k:
            dates.append(next(calendar))
        return dates[k]

    plan, used, must = [], 0.0, [t for t in order if t not in later]
    for n, tid in enumerate(must + [t for t in order if t in later]):
        it, t = items[tid], TOPICS[tid]
        row = {"topic": tid, "title": t["title"], "subject": SUBJECTS[t["subject"]]["name"],
               "code": SUBJECTS[t["subject"]]["code"], "unit": t["unit"], "keywords": t["keywords"],
               "hours": it["hours"], "mastery": round(state[tid], 3), "kind": it["kind"],
               "optional": tid in later}
        if tid not in later:
            row["start"] = date_at(used).isoformat()
            if due[tid]:             # never past the exam, and an hour stays for each unit that is still to come before it
                others = sum(1 for t in must[n + 1:] if due[t] and due[t] <= due[tid])
                it["hours"] = row["hours"] = min(it["hours"], max(1.0, math.floor((time_until(due[tid]) - used - others) * 2) / 2))
            used += it["hours"]
            row["end"] = date_at(used - 0.01).isoformat()
            row["week"] = (dt.date.fromisoformat(row["start"]) - today).days // 7 + 1
        row["why"] = _why(tid, it, state, items)
        own = exams.get(t["subject"]) if it["kind"] == "goal" else None
        row["exam"] = own.isoformat() if own else None
        plan.append(row)

    finish = date_at(used - 0.01) if used else today
    return {"items": plan, "known": known, "hours": round(used, 1), "finish": finish.isoformat(),
            "days_left": days, "skipped": len(later), "capacity": round(capacity, 1) if capacity else None}


def _why(tid, it, state, items):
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
