"""Hybrid resource recommender.

score = sigmoid(w . x). x describes how well a resource fits this student and topic
(TF-IDF similarity, level, language, format, what other students said). Each like or dislike is
one step of online logistic regression on w, so the ranking becomes personal.
"""
import re
from urllib.parse import quote_plus

from . import library, personal
from .content import RESOURCES, SUBJECTS, TOPICS
from .ml import Tfidf, dot, sigmoid

FEATURES = ["bias", "topic match", "right level", "your language", "liked by students",
            "video", "notes", "practice", "course"]
PRIOR = [-2.2, 2.4, 1.3, 1.1, 1.0, 0.2, 0.0, 0.0, -0.1]
TYPES = ["video", "notes", "practice", "course"]
RATE, PULL = 0.6, 0.02
ONE_SHOT = re.compile(r"one.?shot|quick revision", re.I)
CHANNELS = {"hi": {"default": "Gate Smashers", "CAL": "Dr Gajendra Purohit", "NM": "Dr Gajendra Purohit",
                   "PL": "CodeWithHarry", "PY": "CodeWithHarry", "JAVA": "CodeWithHarry", "WT": "CodeWithHarry",
                   "SK": "Hindi tutorial", "EE": "Hindi lecture", "EC": "Hindi lecture", "QP": "Hindi lecture",
                   "AIP": "Hindi", "ML": "CampusX", "DA": "Hindi lecture", "GX": "Hindi GATE"},
            "en": {"default": "Neso Academy", "CAL": "engineering mathematics lecture", "NM": "engineering mathematics lecture",
                   "ML": "StatQuest", "DAA": "Abdul Bari", "SK": "freeCodeCamp", "WT": "freeCodeCamp", "PY": "freeCodeCamp",
                   "JAVA": "Telusko", "AIP": "IBM Technology", "CC": "IBM Technology", "QP": "physics lecture",
                   "DA": "lecture", "AI": "lecture", "SE": "lecture", "CYB": "lecture", "GX": "GATE lecture"}}


def _topic_text(t):
    return f"{t['title']} {' '.join(t['keywords'])} {SUBJECTS[t['subject']]['name']}"


_vec = Tfidf().fit(_topic_text(t) for t in TOPICS.values())
_T = {tid: _vec.transform(_topic_text(t)) for tid, t in TOPICS.items()}
_R = [_vec.transform(f"{r['title']} {r['tags']}") for r in RESOURCES]


def embed_of(url):
    """What the in-app player needs: a playlist id or a single video id."""
    m = re.search(r"youtube\.com/playlist\?list=([\w-]+)", url)
    if m:
        return {"list": m.group(1)}
    m = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{11})", url)
    return {"video": m.group(1)} if m else None


def thumb(r):
    """Picture for a card: a video's own id, or the first video of a playlist (kept in data/resources.json)."""
    return r.get("thumb") or (embed_of(r["url"]) or {}).get("video")


def topic_match(tid, idx):
    r, t = RESOURCES[idx], TOPICS[tid]
    if tid in r["covers"]:
        base = 0.8
    elif t["subject"] in r["covers"]:
        base = 0.62
    else:
        return 0.0
    return min(1.0, base + 0.6 * dot(_T[tid], _R[idx]))


def _features(match, level, lang, kind, profile, mastery, votes):
    if "concepts" in personal.picks(profile.get("difficulty")):      # start one step easier
        mastery -= 0.2
    want = 1 if mastery < 0.4 else 2 if mastery < 0.7 else 3
    likes, dislikes = votes
    community = (likes + 2) / (likes + dislikes + 4)
    lang_fit = 1.0 if profile["language"] in (lang, "any") else 0.35 if kind != "video" else 0.1
    fmt = [1.0 if kind == k else 0.0 for k in TYPES]
    return [1.0, match, 1 - abs(want - level) / 2, lang_fit, community, *fmt]


def _asked_for(r, profile):
    """Head start for what the student asked for in the starting questions. Returns (points, reason)."""
    points, why = 0.0, None
    problems, extra = personal.picks(profile.get("difficulty")), profile.get("extra") or {}
    if r["type"] in personal.picks(profile.get("format")):
        points, why = 0.8, {"video": "you prefer videos", "notes": "you prefer notes", "practice": "you prefer practice"}.get(r["type"])
    late = extra.get("start") in ("night", "week")
    if ("time" in problems or late) and ONE_SHOT.search(r["title"]):
        points, why = points + 0.6, "one shot, because your time is short" if "time" in problems else "one shot, because you start close to the exam"
    if ("exam" in problems or {"important", "time"} & set(extra.get("trouble") or [])) and r["type"] == "practice":
        points, why = points + 0.6, "practice, because exams are your weak spot"
    if extra.get("net") in ("data", "weak") and r["type"] == "notes":
        points, why = points + 0.5, why or "light on your internet"
    return points, why


def _chance(w, x, head_start=0.0):
    """Logistic regression: how likely this student is to find the resource useful."""
    return sigmoid(head_start + sum(a * b for a, b in zip(w, x)))


def _search_card(tid, lang):
    """A YouTube search for this exact unit, because playlists cover whole subjects."""
    t = TOPICS[tid]
    channel = CHANNELS[lang].get(t["subject"], CHANNELS[lang]["default"])
    subject = "" if t["subject"] in ("GX", "SK") else SUBJECTS[t["subject"]]["name"].split(" (")[0]
    q = f"{t['title']} {subject} {channel}"
    return {"id": f"yt-{tid}-{lang}", "title": f"Videos on: {t['title']}", "provider": f"YouTube search, {channel}",
            "url": "https://www.youtube.com/results?search_query=" + quote_plus(q),
            "type": "video", "lang": lang, "level": 1}


def _web_card(tid, kind):
    """Papers without a hand-picked list still get notes and old questions: a web search for the exact unit."""
    t, s = TOPICS[tid], SUBJECTS[TOPICS[tid]["subject"]]
    name, code = s["name"].split(" (")[0], s["code"].split(" / ")[0]
    q, title = (f"AKTU {name} {code} unit {t['unit']} notes pdf", "Notes") if kind == "notes" else (f"AKTU {name} {code} previous year question paper", "Old AKTU papers")
    return {"id": f"web-{tid}-{kind}", "title": f"{title}: {name if kind == 'practice' else t['title']}", "provider": "Google search",
            "url": "https://www.google.com/search?q=" + quote_plus(q), "type": kind, "lang": "en", "level": 2 if kind == "practice" else 1, "tags": "aktu"}


def find(resource_id, tid=None, extra=()):
    """Look a resource up by id. Returns (resource, match with tid) or (None, 0)."""
    for i, r in enumerate(RESOURCES):
        if r["id"] == resource_id:
            return r, topic_match(tid, i) if tid else 0.0
    for r in extra:
        if r["id"] == resource_id:
            return r, 0.95
    if (resource_id or "") in library.BY_ID:
        v = library.BY_ID[resource_id]
        return v, 1.0 if tid and v["topic"] == tid else 0.5
    m = re.fullmatch(r"yt-(.+)-(hi|en)", resource_id or "")
    if m and m.group(1) in TOPICS:
        return _search_card(m.group(1), m.group(2)), 0.9
    m = re.fullmatch(r"web-(.+)-(notes|practice)", resource_id or "")
    if m and m.group(1) in TOPICS:
        return _web_card(m.group(1), m.group(2)), 0.6
    return None, 0.0


def recommend(tid, profile, mastery, weights=None, votes=None, mine=None, extra=(), limit=6):
    w = weights or PRIOR
    votes, mine = votes or {}, mine or {}
    langs = ["hi", "en"] if profile["language"] == "any" else [profile["language"]]
    pool = [(r, topic_match(tid, i)) for i, r in enumerate(RESOURCES)]
    pool = [(r, m) for r, m in pool if m > 0] + [(_search_card(tid, l), 0.55) for l in langs]
    if TOPICS[tid]["subject"] not in ("GX", "SK"):
        have = {r["type"] for r, _ in pool}
        pool += [(_web_card(tid, k), 0.6) for k in ("notes", "practice") if k not in have]
    pool += [(r, 0.95) for r in extra]
    # AKTU lecture channels teach to the semester syllabus, so they lead for an exam goal
    college = 1.12 if profile.get("goal") == "semester" else 0.75
    pool += [(r, college) for r in library.for_topic(tid)]
    out, seen = [], set()
    for r, match in sorted(pool, key=lambda x: -x[1]):
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        x = _features(match, r["level"], r["lang"], r["type"], profile, mastery, votes.get(r["id"], (0, 0)))
        if mine.get(r["id"]) == -1:
            continue
        points, asked = _asked_for(r, profile)
        out.append({**{k: r[k] for k in ("id", "title", "provider", "url", "type", "lang", "level")},
                    "score": round(_chance(w, x, points), 3), "vote": mine.get(r["id"], 0),
                    "embed": embed_of(r["url"]), "thumb": thumb(r), "new": bool(r.get("new")),
                    "why": _reason(x, w, r, mastery, votes.get(r["id"], (0, 0)), asked)})
    out.sort(key=lambda r: -r["score"])
    # keep the list varied: no more than two of one format in the top results
    top, count = [], {}
    for r in out:
        if count.get(r["type"], 0) < 2:
            top.append(r)
            count[r["type"]] = count.get(r["type"], 0) + 1
    return (top + [r for r in out if r not in top])[:limit]


def _reason(x, w, r, mastery, votes, asked=None):
    bits = [asked] if asked else []
    if "aktu" in r.get("tags", ""):
        bits.append("made for the AKTU syllabus")
    if x[1] >= 0.8:
        bits.append("covers this unit directly")
    if x[2] >= 0.99:
        bits.append({1: "starts from the basics", 2: "matches your current level", 3: "exam-level challenge"}[r["level"]])
    if x[3] >= 0.99:
        bits.append("in Hindi" if r["lang"] == "hi" else "in English")
    if votes[0] > votes[1]:
        bits.append(f"liked by {votes[0]} student{'s' if votes[0] > 1 else ''}")
    k = 5 + TYPES.index(r["type"])
    if w[k] - PRIOR[k] > 0.15:
        bits.append(f"you have liked {r['type']} resources")
    text = ", ".join(bits[:3]) or "covers the whole subject"
    return text[0].upper() + text[1:]


def learn(weights, resource, match, profile, mastery, value, votes=(0, 0)):
    """One online update from a like (+1) or dislike (-1). Returns the new weights."""
    w = weights or PRIOR
    r = resource
    x = _features(match, r["level"], r["lang"], r["type"], profile, mastery, votes)
    error = (1 if value > 0 else 0) - _chance(w, x, _asked_for(r, profile)[0])
    return [round(a + RATE * error * b - PULL * (a - p), 4) for a, b, p in zip(w, x, PRIOR)]
