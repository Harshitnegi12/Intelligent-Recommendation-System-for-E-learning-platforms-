"""Compares old AKTU papers and ranks what to study first.

data/papers.json holds 10 sessions of real papers. Each question was read once by tools/read_papers.py and labelled with a topic. The topic,
the marks and a short rewording of the questions that matter are kept here, never the exact text, and each paper opens on the website that hosts it.

How a topic gets its place:
  chance  the share of papers that asked it. A newer paper counts more (each year back counts 12% less), and so does a paper of today's syllabus.
          With few papers the share is pulled towards the subject's average, so one lucky paper cannot push a topic to the top.
  marks   what a paper gives on average when it asks the topic.
  score   chance x marks = the marks you can expect from this topic in the next paper.
"""
import functools
import json

from engine.content import DATA

RAW = json.loads((DATA / "papers.json").read_text(encoding="utf-8"))
SUBJECTS, LIKE = RAW["subjects"], RAW["like"]
SITE = "https://aktuquestionpaper.com"
FIRST, LAST = 2016, 2025         # sessions 2016-17 to 2025-26
FADE, PULL = 0.88, 1.5
SCHEME = {"A": 1.0, "B": 1.0, "K": 0.9}       # first letter of the paper code; older ones 0.7
MUST, NEXT = 6, 12


def session(s):
    return f"{s}-{(s + 1) % 100:02d}"


def per_paper(paper):
    """Topic -> marks it carried in this paper. Choices inside a paper make long topics look huge, so one topic is capped at 15."""
    got = {}
    for t, m in paper["q"]:
        got[t] = min(15, got.get(t, 0) + m)
    return got


def rank(topics, papers):
    if not papers:
        return []
    latest = max(p["s"] for p in papers)
    asked = [(p, FADE ** (latest - p["s"]) * SCHEME.get(p["code"][0], 0.7), per_paper(p)) for p in papers]
    total = sum(w for _, w, _ in asked)
    usual = sum(w * len(g) for _, w, g in asked) / total / len(topics)
    out = []
    for i, (unit, title) in enumerate(topics):
        hits = [(p, w, g[i]) for p, w, g in asked if i in g]
        weight = sum(w for _, w, _ in hits)
        chance = (weight + PULL * usual) / (total + PULL)
        marks = sum(w * m for _, w, m in hits) / weight if hits else 0
        if hits:
            out.append({"topic": i, "unit": unit, "title": title, "chance": chance, "marks": marks, "score": chance * marks,
                        "papers": len(hits), "sessions": sorted({p["s"] for p, _, _ in hits}, reverse=True)})
    return sorted(out, key=lambda r: (-r["score"], r["topic"]))


def questions(s):
    """Topic -> its important questions in our own short words. A question counts once in a paper; the ones asked in more and newer papers come first."""
    out = {}
    for t, text, places in s["ask"]:
        papers = sorted({p for p, _ in places})
        years = [s["papers"][p]["s"] for p in papers]
        marks = sorted(m for _, m in places)
        out.setdefault(t, []).append({"text": text, "papers": len(papers), "sessions": sorted(set(years), reverse=True), "marks": sorted({marks[0], marks[-1]}),
                                      "weight": sum(FADE ** (LAST - y) for y in years)})
    return {t: sorted(q, key=lambda x: -x["weight"]) for t, q in out.items()}


@functools.lru_cache(maxsize=None)
def subject(key):
    """The papers and the ranking of one subject. A new subject with no papers yet borrows those of the old subject it replaced."""
    of = key if key in SUBJECTS else LIKE.get(key)
    if of not in SUBJECTS:
        return None
    s = SUBJECTS[of]
    rows = rank(s["topics"], s["papers"])
    ask = questions(s)
    for n, r in enumerate(rows):
        r["ask"] = ask.get(r["topic"], [])
        r["level"] = "must" if n < MUST else "next" if n < NEXT else "later"
    return {"of": of, "borrowed": of != key, "ranking": rows, "years": sorted({p["s"] for p in s["papers"]}, reverse=True),
            "questions": sum(p["n"] for p in s["papers"]),
            "papers": [{"code": p["code"], "session": session(p["s"]), "s": p["s"], "url": f"{SITE}/paper/{p['file']}", "questions": p["n"], "scan": p["scan"],
                        "topics": sorted({t for t, _ in p["q"]})} for p in s["papers"]]}


def of_unit(key, unit):
    """What old papers asked from one unit, most important first."""
    d = subject(key)
    if not d or d["borrowed"]:
        return None
    return {"key": key, "papers": len(d["papers"]), "rows": [{k: r[k] for k in ("title", "papers", "level")} for r in d["ranking"] if r["unit"] == unit][:6]}


@functools.lru_cache(maxsize=1)
def backtest():
    """Honest check: hide a subject's newest session, rank with the older papers only, and see how many of the top topics really came.
    Compared with topics picked without any ranking. Only subjects with 14 topics or more and 3 older sessions are fair to test."""
    came = usual = n = 0
    for s in SUBJECTS.values():
        last = max(p["s"] for p in s["papers"])
        old, new = [p for p in s["papers"] if p["s"] < last], [p for p in s["papers"] if p["s"] == last]
        if len(s["topics"]) < 14 or len({p["s"] for p in old}) < 3:
            continue
        top = {r["topic"] for r in rank(s["topics"], old)[:MUST]}
        for p in new:
            asked = {t for t, _ in p["q"]}
            came, usual, n = came + len(top & asked) / len(top), usual + len(asked) / len(s["topics"]), n + 1
    return {"came": round(came / n, 3), "usual": round(usual / n, 3), "papers": n, "top": MUST}
