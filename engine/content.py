"""Loads the syllabus, question bank, goals and resources from data/."""
import json
import pathlib
import re

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"


def _split(line):
    return [part.strip() for part in line.split(" | ")]


def load():
    subjects, topics = {}, {}
    current = None
    for raw in (DATA / "syllabus.txt").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            # also: old names and codes a student may search for. scheme: "new" or "old" first-year paper, empty for both
            key, code, name, sems, also, scheme = ([p.strip() for p in line[1:].split("|")] + ["", ""])[:6]
            current = key
            subjects[key] = {"key": key, "code": code, "name": name, "sems": [int(s) for s in sems.split(",") if s != "0"],
                             "also": [a.strip() for a in also.split(",") if a.strip()], "scheme": scheme, "topics": []}
            continue
        parts = [p.strip() for p in line.split("|")]
        unit, title, keywords, hours, pre = (parts + [""])[:5]
        tid = f"{current}.{unit}"
        topics[tid] = {"id": tid, "subject": current, "unit": int(unit), "title": title,
                       "keywords": [k.strip() for k in keywords.split(",") if k.strip()],
                       "hours": float(hours), "prereqs": [p for p in pre.split(",") if p]}
        subjects[current]["topics"].append(tid)

    questions, by_topic, seen = {}, {}, {}
    for raw in (DATA / "questions.txt").read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        tid, diff, text, *options = _split(raw)
        seen[tid] = seen.get(tid, 0) + 1
        qid = f"{tid}-{seen[tid]}"
        questions[qid] = {"id": qid, "topic": tid, "difficulty": int(diff), "text": text,
                          "correct": options[0], "options": options}
        by_topic.setdefault(tid, []).append(qid)

    goals = json.loads((DATA / "goals.json").read_text(encoding="utf-8"))
    resources = json.loads((DATA / "resources.json").read_text(encoding="utf-8"))
    return subjects, topics, questions, by_topic, goals, resources


SUBJECTS, TOPICS, QUESTIONS, Q_BY_TOPIC, GOALS, RESOURCES = load()
BRANCHES = json.loads((DATA / "branches.json").read_text(encoding="utf-8"))
SCHEME = {b["name"]: b["scheme"] for b in BRANCHES["branches"]}
DEPENDENTS = {t: [d for d, v in TOPICS.items() if t in v["prereqs"]] for t in TOPICS}


def topic_label(tid):
    return TOPICS[tid]["title"]


def goal_groups(goal, semester=None, subjects=None, track=None):
    """Groups the student rates themselves on. Each has an id, a name, a weight and topics."""
    if goal == "semester":
        chosen = [s for s in (subjects or []) if s in SUBJECTS]
        return [{"id": s, "name": SUBJECTS[s]["name"], "code": SUBJECTS[s]["code"], "weight": 1.0,
                 "topics": SUBJECTS[s]["topics"]} for s in chosen]
    if goal == "gate":
        return [{"id": "gate:" + re.sub(r"\W+", "-", s["name"].lower()), "name": s["name"], "code": "",
                 "weight": s["weight"], "topics": s["topics"]} for s in GOALS["gate"]["sections"]]
    if goal == "skill" and track in GOALS["skills"]:
        return [{"id": t, "name": TOPICS[t]["title"], "code": "", "weight": 1.0, "topics": [t]}
                for t in GOALS["skills"][track]["topics"]]
    return []


def goal_weights(groups):
    """Spread each group's weight over its topics; the result sums to 1."""
    raw = {}
    for g in groups:
        for t in g["topics"]:
            raw[t] = raw.get(t, 0) + g["weight"] / len(g["topics"])
    total = sum(raw.values()) or 1
    return {t: w / total for t, w in raw.items()}


def first_year_scheme(semester, grad_year=None):
    """AKTU changed the first-year papers for students who joined in 2026. Older students keep the old papers."""
    if grad_year:
        return "new" if grad_year - 4 >= 2026 else "old"
    return "new" if (semester or 1) <= 2 else "old"


def papers_for(branch, semester, grad_year=None):
    """The official paper list of one branch and semester, in groups: core papers, then each set of electives."""
    if semester <= 2:
        return BRANCHES["first"][first_year_scheme(semester, grad_year)][str(semester)]
    if semester <= 4:
        return BRANCHES["second"][str(semester)]
    return BRANCHES["later"][SCHEME.get(branch, "cse")][str(semester)]


def paper_code(key, branch, semester, grad_year=None):
    """The code this branch uses for a paper, for example Compiler Design is BIT052 in IT and BCS602 in CSE."""
    for sem in dict.fromkeys([semester, *SUBJECTS[key]["sems"]]):
        for grp in papers_for(branch, sem, grad_year):
            for code, k in grp["papers"]:
                if k == key:
                    return code
    return SUBJECTS[key]["code"].split(" / ")[0]


def syllabus_link(key, branch, semester, grad_year=None):
    """The official AKTU PDF that has this paper."""
    pdf, s = BRANCHES["pdf"], SUBJECTS[key]
    if key in pdf["papers"]:
        return pdf["papers"][key]
    sem = semester if semester in s["sems"] else s["sems"][0] if s["sems"] else 0
    if sem in (1, 2):
        return pdf["first"][s["scheme"] or first_year_scheme(semester, grad_year)]
    if sem in (3, 4):
        return pdf["second"]
    if sem in (5, 6):
        return pdf["third"][SCHEME.get(branch, "cse")]
    return pdf["fourth"][SCHEME.get(branch, "cse")] if sem == 7 else pdf["index"]
