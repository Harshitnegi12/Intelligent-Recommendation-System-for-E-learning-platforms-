"""Turns the answers from the starting questions into numbers the AI can use."""
import datetime as dt

from .content import GOALS, SUBJECTS, TOPICS
from .knowledge import MASTERED, SELF_RATING

SKILLS = {  # what a student can tick, and the units it tells us about
    "c": ("C", ["PL.1", "PL.2", "PL.3"]), "cpp": ("C++", ["PL.1", "PL.2", "PL.3"]),
    "java": ("Java", ["JAVA.1", "JAVA.2", "JAVA.4"]), "python": ("Python", ["PL.4", "PL.5", "PY.1", "PY.2", "PY.3"]),
    "html": ("HTML and CSS", ["WT.1", "WT.2"]), "js": ("JavaScript", ["WT.3"]), "react": ("React", ["SK.2"]),
    "node": ("Node and APIs", ["WT.4", "SK.3"]), "sql": ("SQL", ["DBMS.2"]), "dsa": ("DSA", ["DS.1", "DS.2", "DS.3", "DS.4", "DS.5"]),
    "git": ("Git and GitHub", ["SK.1"]), "linux": ("Linux", ["SK.10"]), "pandas": ("NumPy and Pandas", ["PY.5", "SK.6"]),
    "ml": ("Machine learning", ["ML.1", "ML.2", "ML.3"]), "excel": ("Excel", ["SK.4"]), "docker": ("Docker", ["SK.11"]),
    "cloud": ("Cloud", ["CC.1", "CC.5"]), "apti": ("Aptitude", ["GX.1", "GX.2"])}
CAREERS = {"job": "Get placed in a company", "higher": "MTech or MS", "govt": "PSU or government job", "startup": "Start something of my own",
           "freelance": "Freelance work", "unsure": "Not sure yet"}
TIMES = {"morning": (5, 11), "afternoon": (12, 16), "evening": (17, 20), "night": (21, 23)}
SESSIONS = (25, 45, 60, 90)
TARGETS = {"pass": 0.60, "good": MASTERED, "top": 0.85}       # how sure we must be before a unit counts as known
PROBLEMS = {"start": "I don't know where to start", "focus": "I lose focus quickly", "concepts": "Concepts feel hard",
            "forget": "I forget what I studied", "time": "I have very little time", "exam": "I get stuck in exams"}
COMPANIES = {"service": "TCS, Infosys, Wipro type", "product": "Product companies", "startup": "Startups", "core": "Government or PSU", "remote": "Remote or freelance", "any": "Any good job"}
# The extra questions: {id: (choices, can pick several)}. Every one changes a recommendation, a tip or the profile.
EXTRA = {
    "companies": (COMPANIES, True),
    "device": ({"phone": "Phone", "laptop": "Laptop or PC", "tablet": "Tablet", "lab": "College lab"}, True),
    "net": ({"good": "Good Wi-Fi", "data": "Mobile data, limited", "weak": "Slow or breaks often"}, False),
    "place": ({"home": "At home", "room": "Hostel or PG room", "library": "Library", "class": "Empty classroom", "travel": "While travelling"}, True),
    "help": ({"youtube": "YouTube", "coaching": "Coaching", "seniors": "Seniors and friends", "quantum": "Quantum or guess books", "pyq": "Old papers", "ai": "AI tools", "none": "Nothing yet"}, True),
    "start": ({"daily": "All through the semester", "month": "One month before", "week": "One week before", "night": "One night before"}, False),
    "trouble": ({"time": "Time runs out", "blank": "I go blank", "long": "Long answers", "numerical": "Numericals", "important": "I don't know what is important", "nervous": "I get nervous", "none": "Nothing special"}, True),
    "distract": ({"phone": "Phone and reels", "games": "Games", "friends": "Friends", "sleep": "Sleep", "noise": "Noise", "stress": "Tension", "none": "Nothing much"}, True)}
TIPS = {   # what the answers turn into: one small tip a day
    "trouble:time": "Write one old question today with a clock: 7 minutes for a short answer, 20 for a long one.",
    "trouble:blank": "After each unit, close the book and write five points from memory. That is what stops a blank mind.",
    "trouble:long": "Break one long answer into heading, diagram, four points and an example.",
    "trouble:numerical": "Solve two numericals by hand today before you watch any solution.",
    "trouble:important": "Look at the last three AKTU papers of this subject and mark the questions that repeat.",
    "trouble:nervous": "Sit for one full old paper this week at the real exam time. The hall feels normal after that.",
    "distract:phone": "Keep the phone in another room for one sitting. Watch lectures in full screen here.",
    "distract:games": "Play only after today's target turns green.",
    "distract:friends": "Tell your friends your study time, or study the same unit together.",
    "distract:sleep": "Study the hardest topic first, and sit near light. Sleep 7 hours, it helps memory.",
    "distract:noise": "Use earphones, or do reading work in the library.",
    "distract:stress": "Do only the first 15 minutes. If the tension stays, talk to a friend, family or your mentor.",
    "start:night": "You usually start one night before. Do just one unit today and that night becomes revision.",
    "start:week": "You usually start one week before. Two short sittings a day from now removes that rush.",
    "net:data": "Download notes on Wi-Fi and save long videos for home.",
    "net:weak": "Your internet is slow, so notes come a little higher in your list."}
LIVING = {"home": "Home", "hostel": "Hostel", "pg": "PG or flat"}
REVIEW_DAYS = {"normal": [3, 10, 30, 60], "forget": [2, 5, 12, 30, 60]}


def picks(value):
    """Answers that were one choice earlier can be several now. Old rows hold a plain word, new ones a list."""
    if not value:
        return []
    return list(value) if isinstance(value, (list, tuple)) else [value]


def tip_of_the_day(p, day):
    extra = p.get("extra") or {}
    keys = [f"{q}:{a}" for q in ("trouble", "distract", "start", "net") for a in picks(extra.get(q)) if f"{q}:{a}" in TIPS]
    return TIPS[keys[day.toordinal() % len(keys)]] if keys else None


def bar(p):
    return TARGETS.get(p.get("target"), MASTERED) if p["goal"] != "skill" else MASTERED


def weights(base, groups, p):
    """Subjects the student finds hard, and backlog papers, get more room in the plan. The result sums to 1."""
    hard, back = set(p.get("hard") or []), set(p.get("backlogs") or [])
    extra = {}
    for grp in groups:
        k = (1.6 if grp["id"] in hard else 1) * (1.4 if grp["id"] in back else 1)
        for t in grp["topics"]:
            extra[t] = max(extra.get(t, 1), k)
    out = {t: w * extra.get(t, 1) for t, w in base.items()}
    total = sum(out.values()) or 1
    return {t: w / total for t, w in out.items()}


def said(groups, p):
    """The student's own words behind a place in the roadmap: {topic: reason}."""
    out = {}
    for grp in groups:
        why = "This is one of your backlog papers." if grp["id"] in (p.get("backlogs") or []) else \
            f"You told us {grp['name']} is hard for you, so it gets more time." if grp["id"] in (p.get("hard") or []) else None
        if why:
            out.update({t: why for t in grp["topics"]})
    return out


def apply_answers(state, skills, backlogs):
    """Adjust the starting beliefs: an uncleared paper counts as weak, a ticked skill as known."""
    for s in backlogs or []:
        for t in SUBJECTS[s]["topics"]:
            state[t] = SELF_RATING[0]
    for key, level in (skills or {}).items():
        for t in SKILLS[key][1]:
            state[t] = max(state[t], SELF_RATING[level])
    return state


def level_hints(groups, skills):
    """Fill the self-rating for a group when the ticked skills cover at least half of it."""
    known = {}
    for key, level in (skills or {}).items():
        for t in SKILLS[key][1]:
            known[t] = max(level, known.get(t, 0))
    out = {}
    for grp in groups:
        have = [known[t] for t in grp["topics"] if t in known]
        if have and len(have) >= len(grp["topics"]) / 2:
            out[grp["id"]] = {"level": min(have), "phrase": "from your skills"}
    return out


def is_study_day(p, day):
    return not p.get("study_days") or day.weekday() in p["study_days"]


def career_step(p, state):
    """One small thing for the future, next to the main goal."""
    if p["goal"] == "skill" or not p.get("interests"):
        return None
    track = GOALS["skills"][p["interests"][0]]
    tid = next((t for t in track["topics"] if state[t] < 0.6), None)
    return {"track": track["name"], "aim": ", ".join(CAREERS[c] for c in picks(p.get("career")) if c in CAREERS) or None, "topic": tid, "title": TOPICS[tid]["title"]} if tid else None


def reminder_due(p, day, hour):
    """The name of the study time that is on now, or None."""
    if not is_study_day(p, day):
        return None
    return next((t for t in picks(p.get("best_time")) if t in TIMES and TIMES[t][0] <= hour <= TIMES[t][1]), None)


def study_dates(start, study_days):
    """Endless list of the dates on which this student studies."""
    d = start
    while True:
        if not study_days or d.weekday() in study_days:
            yield d
        d += dt.timedelta(days=1)
