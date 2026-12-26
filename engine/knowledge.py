"""Knowledge model: Bayesian Knowledge Tracing (BKT) over a prerequisite graph.

For each topic we keep p = probability that the student has mastered it.
Every quiz answer updates p with Bayes' rule.
"""
import math

from .content import DEPENDENTS, QUESTIONS, TOPICS

SELF_RATING = {0: 0.10, 1: 0.35, 2: 0.62, 3: 0.82}   # New, Basics, Comfortable, Strong
SLIP = {1: 0.06, 2: 0.12, 3: 0.22}    # knows the topic but answers wrong
GUESS = {1: 0.28, 2: 0.22, 3: 0.17}   # does not know it but answers right
LEARN = 0.45                           # chance that studying a topic moves it to mastered
MASTERED = 0.75
LOW, HIGH = 0.02, 0.98


def clamp(p):
    return max(LOW, min(HIGH, p))


def p_correct(p, difficulty):
    return p * (1 - SLIP[difficulty]) + (1 - p) * GUESS[difficulty]


def posterior(p, correct, difficulty):
    s, g = SLIP[difficulty], GUESS[difficulty]
    if correct:
        num, den = p * (1 - s), p * (1 - s) + (1 - p) * g
    else:
        num, den = p * s, p * s + (1 - p) * (1 - g)
    return clamp(num / den)


def entropy(p):
    return -(p * math.log2(p) + (1 - p) * math.log2(1 - p)) if 0 < p < 1 else 0.0


def _shift(p, amount):
    x = math.log(p / (1 - p)) + amount
    return clamp(1 / (1 + math.exp(-x)))


def initial_mastery(ratings, groups, semester, cgpa=None):
    """Starting beliefs from the student's own ratings; other topics use their semester."""
    from .content import SUBJECTS
    cleared = max(0.30, min(0.60, 0.45 + 0.05 * (cgpa - 7))) if cgpa else 0.45    # papers of earlier semesters
    state = {}
    for tid, t in TOPICS.items():
        sems = SUBJECTS[t["subject"]]["sems"]
        passed = bool(sems) and max(sems) < (semester or 1)
        state[tid] = cleared if passed else 0.12
    for g in groups:
        for tid in g["topics"]:
            if g["id"] in ratings:
                state[tid] = SELF_RATING[int(ratings[g["id"]])]
    return state


def update(state, qid, correct):
    """Return the topics whose belief changed: {topic: new p}. Neighbours get a small nudge."""
    q = QUESTIONS[qid]
    tid, d = q["topic"], q["difficulty"]
    changed = {tid: posterior(state[tid], correct, d)}
    if correct:                       # likely knows the basics underneath
        for pre in TOPICS[tid]["prereqs"]:
            changed[pre] = _shift(state[pre], 0.25 * d)
    else:                             # likely to struggle with what builds on it
        for dep in DEPENDENTS[tid]:
            changed[dep] = _shift(state[dep], -0.30)
    return changed


def studied(p):
    return clamp(p + (1 - p) * LEARN)
