"""Tests the AI on simulated students and writes data/evaluation.json.

The simulated students do NOT follow our own knowledge model: they answer by an item-response curve,
so the test is not simply the model agreeing with itself. They are still simulated, so treat the
numbers as a sanity check, not as proof of real classroom results.
Assumption: a unit is learned more slowly while its prerequisites are missing.
"""
import json
import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from engine import knowledge, planner, quiz                                    # noqa: E402
from engine.content import DATA, Q_BY_TOPIC, QUESTIONS, SUBJECTS, TOPICS, goal_groups, goal_weights  # noqa: E402
import datetime as dt                                                          # noqa: E402

N, HOURS, SEED = 400, 40, 7
SETS = [(3, ["DS", "COA", "DM", "PY"]), (4, ["OS", "TOC", "JAVA", "CYB"]), (5, ["DBMS", "WT", "DAA", "ML"]), (6, ["SE", "CD", "CN"])]


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def make_student(rng, subjects):
    """True skill per unit on a scale where above 0 means mastered."""
    skill, general = {}, rng.gauss(-0.3, 0.7)
    for s in SUBJECTS:
        sub = general + rng.gauss(0, 0.9)
        for t in SUBJECTS[s]["topics"]:
            pre = [skill[p] for p in TOPICS[t]["prereqs"] if p in skill]
            skill[t] = sub + rng.gauss(0, 0.8) - 0.25 * TOPICS[t]["unit"] + (0.3 * min(pre) if pre else 0)
    ratings = {s: min(3, max(0, round(1.5 + mean(skill[t] for t in SUBJECTS[s]["topics"]) + rng.gauss(0, 0.8)))) for s in subjects}
    return skill, ratings


def answers(rng, skill, qid):
    q = QUESTIONS[qid]
    p = 0.25 + 0.75 / (1 + math.exp(-2.2 * (skill[q["topic"]] - (q["difficulty"] - 1.6) * 0.5)))
    return rng.random() < p


def run_quiz(rng, skill, state, weights, adaptive):
    state, asked = dict(state), []
    pool = [q for t in weights for q in Q_BY_TOPIC[t]]
    rng.shuffle(pool)
    while len(asked) < 12:
        if adaptive:
            qid, _ = quiz.next_question(state, weights, asked, 12)
            if qid is None:
                break
        else:
            qid = pool[len(asked)]
        asked.append(qid)
        state.update(knowledge.update(state, qid, answers(rng, skill, qid)))
    return state


def study(rng, skill, order):
    """Spend HOURS on the units in order. Returns units mastered afterwards."""
    skill, left = dict(skill), HOURS
    for t in order:
        if left <= 0:
            break
        ready = all(skill[p] > 0 for p in TOPICS[t]["prereqs"])
        need = TOPICS[t]["hours"] * (0.3 if skill[t] > 0 else 1.0)
        spent = min(need, left)
        left -= spent
        skill[t] += (1.8 if ready else 0.8) * spent / TOPICS[t]["hours"] + rng.gauss(0, 0.15)
    return skill


def main():
    rng = random.Random(SEED)
    diag = {k: [] for k in ("Student's own rating only", "Random quiz, 12 questions", "Our adaptive quiz, up to 12 questions")}
    learn = {k: [] for k in ("Syllabus order, same for everyone", "Random order", "Our personal roadmap")}
    for i in range(N):
        sem, subs = SETS[i % len(SETS)]
        groups = goal_groups("semester", sem, subs)
        weights = goal_weights(groups)
        skill, ratings = make_student(rng, subs)
        base = knowledge.initial_mastery(ratings, groups, sem)
        states = [base, run_quiz(rng, skill, base, weights, False), run_quiz(rng, skill, base, weights, True)]
        for k, st in zip(diag, states):
            diag[k] += [(st[t], skill[t] > 0) for t in weights]
        plan = planner.build(states[2], weights, [], 2, dt.date(2027, 1, 1), dt.date(2027, 1, 1) + dt.timedelta(days=24))
        orders = [list(weights), rng.sample(list(weights), len(weights)), [x["topic"] for x in plan["items"]]]
        before = sum(skill[t] > 0 for t in weights)
        for k, o in zip(learn, orders):
            after = study(rng, skill, o)
            learn[k].append((sum(after[t] > 0 for t in weights), before))
    out = {"students": N, "hours": HOURS, "seed": SEED, "diagnosis": [], "learning": []}
    for k, rows in diag.items():
        out["diagnosis"].append({"name": k, "accuracy": round(mean((p > 0.5) == y for p, y in rows), 3), "brier": round(mean((p - y) ** 2 for p, y in rows), 3)})
    for k, rows in learn.items():
        out["learning"].append({"name": k, "mastered": round(mean(a for a, _ in rows), 2), "gain": round(mean(a - b for a, b in rows), 2)})
    (DATA / "evaluation.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
