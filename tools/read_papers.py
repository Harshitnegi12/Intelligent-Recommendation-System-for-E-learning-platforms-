"""How the old papers were read. The app does not need this file to run; it is here so the result can be checked or repeated with new papers.

    python tools/read_papers.py list.json texts/        writes data/papers.json

list.json   [[subject key, paper code, year, file name], ...]
texts/      one text file per paper, made with `pdftotext -layout`, or with Tesseract OCR for scanned papers (first line "#OCR")

Steps: 1. cut each paper into questions with their marks  2. drop second copies of the same paper  3. give every question a topic from
paper_topics.txt. A question that matches several topics goes to the closest one: rare words count more than common ones, and its TF-IDF vector is
compared with the average vector of each topic. A question that matches none is placed only when it is clearly similar to one topic, else left out.

paper_questions.txt holds the important questions in short words of our own: `topic number|question|paper:position ...`. Similar questions of a topic were
grouped by their TF-IDF vectors, one short line was written by hand for each big group, and the papers after it are the ones the group came from.
"""
import collections
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIRST = 2016                      # session 2016-17, so ten sessions up to 2025-26
MOVED = {"koe064": "OOSD"}        # the old "Object Oriented Programming" paper is about UML and C++, not Java
# subjects of the newest syllabus that have no papers yet -> the old subject with nearly the same content
LIKE = {"CAL": "M1", "PL": "PPS", "QP": "PHY", "EE": "OEE", "EC": "OEC", "MECH": "OME", "ACHEM": "CHEM", "ESUS": "EVS", "DAV": "DA", "IMA": "IP", "IKS": "ITK",
        "BIA": "DWDM", "CCL": "CYB", "WDS": "CYB", "DFOR": "CYB", "CFA": "CYB", "MWS": "MC"}

ITEM = re.compile(r"^\s*(?:Q?\s*\d{1,2}\s*[.,)]?\s*)?[\(\[]?([a-jA-J]|¢|[ivx]{1,4})\s*[\)\].,]\s*(\S.*)$")
NUMBERED = re.compile(r"^\s*Q?\.?\s*(\d{1,2})\s*[.)]\s*(\S.*)$")
NOT_A_QUESTION = re.compile(r"attempt|answer (any|all)|following\s*:?\s*$|note\s*:|time\s*:|total marks|roll no|paper id|printed pages|sub(ject)? code|"
                            r"theory examination|section|http|www\.|\bB\.?\s?TECH", re.I)
MARKS = re.compile(r"(\d{1,2}(?:\.5)?)\s*[xX×*]\s*(\d{1,2})\s*[=:\-]\s*(\d{1,3})")
VERB = re.compile(r"\b(Explain|Define|Discuss|Write|What|Describe|Differentiate|Compare|Illustrate|Draw|Find|Solve|Prove|Show|State|List|Give|How|Why|Evaluate|"
                  r"Analy[sz]e|Calculate|Derive|Obtain|Determine|Elaborate|Enlist|Design|Consider|Construct|Convert|Predict|Distinguish|Mention|Test|Verify|Using|"
                  r"Name|Apply|Identify|Implement|If|Demonstrate|Which|Critically|Develop|Enumerate|Interpret)\b")
STOP = set("the a an of and or in to is are for with by on at as be it its that this which what how why explain define discuss write describe differentiate between "
           "compare illustrate draw find solve prove show state list give brief briefly detail suitable example using used use any various different types type "
           "following not from do does you mean your marks".split())


def words(text, n=3):
    return len(re.findall("[a-zA-Z]{%d,}" % n, text))


def read(text):
    """The text of one paper -> (session, [[marks, question], ...], was it scanned)."""
    scan, text = text.startswith("#OCR"), text.replace("#OCR\n", "")
    m = re.search(r"20(\d\d)\s*[-–—_]\s*(?:20)?(\d\d)", text[:2500])
    session = 2000 + int(m[1]) if m and int(m[2]) == int(m[1]) + 1 else None
    out, mark, section = [], 2, "A"
    for line in text.replace("\f", "\n").split("\n"):
        line = re.sub(r"[^\x20-\x7e¢‘’“”–°λαβγθπμωΣσ∑∫√≤≥≠→∈∩∪]", " ", line).rstrip()
        if scan:
            line = re.sub(r"^[\s|_\[\]{}!:;.~=-]+(?=\S)", " ", line)
        line = line.replace("|", " ")
        m = re.search(r"SECTION\s*[-–:]?\s*([ABC])\b", line, re.I)
        if m:
            section = m[1].upper()
            mark = 2 if section == "A" else mark if mark > 2 else 7
        m = MARKS.search(line)
        if m and float(m[1]) * int(m[2]) == int(m[3]):
            a, b = float(m[1]), int(m[2])
            if a <= 3 and b >= 7:
                mark = 2
            elif b <= 3 and a >= 5 or section != "A":
                mark = max(a, b) if section != "A" and a < 5 else a
            else:
                mark = min(a, b)
        if NOT_A_QUESTION.search(line) and len(line) < 230 and not ITEM.match(line):
            if re.search(r"attempt|section|answer any", line, re.I):
                out.append(None)
            continue
        if re.match(r"^\s*(Qno|CO\b|Q\.? ?No)", line):
            continue
        m = ITEM.match(line)
        if m and words(m[2], 2) >= 2 and not (NOT_A_QUESTION.search(m[2]) and re.search("attempt|section", m[2], re.I)):
            out.append([mark, m[2]])
            continue
        m = NUMBERED.match(line)
        if m and words(m[2]) >= 3 and not NOT_A_QUESTION.search(m[2]):
            out.append([mark, m[2]])
        elif out and out[-1] and line.strip() and len(out[-1][1]) < 900:
            out[-1][1] += " " + line.strip()
    found = []
    for x in filter(None, out):
        q = re.sub(r"(\s+\d{1,2}\s*(CO\s?\d)?(\s*K\d)?){1,3}$", "", re.sub(r"\s+", " ", x[1]).strip())
        if words(q) >= 2:
            found.append([x[0], q])
    if len(found) < 14:                 # the letters a), b) were lost in the scan, so cut at words like Explain and Define
        by_verb, mark = [], 2
        for line in text.replace("\f", "\n").split("\n"):
            m = re.search(r"SECTION\W{0,4}([ABC])\b", line, re.I)
            if m:
                mark = 2 if m[1].upper() == "A" else 10 if re.search(r"=\s*20|MARKS:?\s*100", text[:2500]) else 7
            m = VERB.search(line[:34])
            if m and not re.search("attempt", line, re.I):
                by_verb.append([mark, line[m.start():]])
            elif by_verb and words(line) >= 2 and not NOT_A_QUESTION.search(line) and len(by_verb[-1][1]) < 500:
                by_verb[-1][1] += " " + line.strip()
        by_verb = [[a, re.sub(r"\s+", " ", b)] for a, b in by_verb if words(b) >= 2]
        found = max(found, by_verb, key=len)
    return session, found, scan


def topics():
    out = {}
    for line in (ROOT / "tools" / "paper_topics.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            now = out[line[2:].strip()] = []
        elif line.strip():
            unit, title, *patterns = line.split("|")
            now.append((int(unit), title, re.compile("|".join(patterns), re.I)))
    return out


def asked(key):
    """The important questions of one subject, with the papers and positions each one came from."""
    now, out = None, []
    for line in (ROOT / "tools" / "paper_questions.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            now = line[2:]
        elif now == key:
            topic, text, places = line.split("|")
            out.append((int(topic), text, [(p.rsplit(":", 1)[0], int(p.rsplit(":", 1)[1])) for p in places.split()]))
    return out


def tokens(text):
    return [w[:-1] if len(w) > 3 and w[-1] == "s" and w[-2] != "s" else w for w in re.findall(r"[a-z][a-z0-9]+", text.lower()) if w not in STOP]


def unique(papers):
    """Without second copies: same session and nearly the same words. The clean text wins over a scan."""
    out = []
    for p in sorted(papers, key=lambda p: 0 if p["scan"] else -len(p["q"])):
        p["w"] = set(tokens(" ".join(q for _, q in p["q"])))
        if not any(p["s"] == o["s"] and len(p["w"] & o["w"]) > .8 * min(len(p["w"]), len(o["w"])) and abs(len(p["w"]) - len(o["w"])) < .5 * max(len(p["w"]), len(o["w"])) for o in out):
            out.append(p)
    return out


def unit_length(v):
    size = math.sqrt(sum(x * x for x in v.values())) or 1
    return {w: x / size for w, x in v.items()}


def label(papers, topic_list):
    """Adds p["got"], the [topic, marks] pairs of each paper."""
    questions = [(p, m, q) for p in papers for m, q in p["q"]]
    n, split = len(questions), [tokens(q) for _, _, q in questions]
    seen = collections.Counter(w for t in split for w in set(t))
    vectors = [unit_length({w: (1 + math.log(c)) * math.log((n + 1) / (seen[w] + .5)) for w, c in collections.Counter(t).items()}) for t in split]
    hits = [{i: s for i, t in enumerate(topic_list) if (s := {x.group(0).lower().strip() for x in t[2].finditer(q)} - {""})} for _, _, q in questions]
    common, size = collections.Counter((i, x) for h in hits for i, s in h.items() for x in s), collections.Counter(i for h in hits for i in h)
    points = [{i: sum(min(4, math.log((n + 1) / common[(i, x)])) for x in s) + math.log((n + 1) / size[i]) for i, s in h.items()} for h in hits]
    middle = [collections.Counter() for _ in topic_list]
    for v, p in zip(vectors, points):
        if p:
            for w, x in v.items():
                middle[max(p, key=p.get)][w] += x
    middle = [unit_length(c) for c in middle]
    for p in papers:
        p["got"] = []
    for (paper, marks, q), v, p in zip(questions, vectors, points):
        close = [sum(x * c.get(w, 0) for w, x in v.items()) for c in middle]
        if p:
            total = {i: p[i] * (0.4 + close[i]) for i in p}
            best = sorted(total, key=total.get, reverse=True)
            pick = best[:2] if len(best) > 1 and total[best[1]] > .85 * total[best[0]] and len(q) > 90 else best[:1]
        else:
            best = max(range(len(close)), key=close.__getitem__)
            pick = [best] if close[best] > .3 and len(v) >= 2 else []
        paper["got"] += [[i, int(marks)] for i in pick]


def main(listing, folder):
    by_subject = collections.defaultdict(list)
    for key, code, year, name in sorted(map(tuple, json.loads(pathlib.Path(listing).read_text(encoding="utf-8")))):
        f = pathlib.Path(folder) / (name + ".txt")
        if year <= FIRST or not f.exists():
            continue
        session, questions, scan = read(f.read_text(encoding="utf-8"))
        if len(questions) >= 5:
            by_subject[MOVED.get(code, key)].append({"code": code, "s": session or year - 1, "file": name, "scan": scan, "q": questions})
    out, listed = {}, topics()
    for key, topic_list in listed.items():
        papers = unique(by_subject[key])
        label(papers, topic_list)
        marks = {(p["file"], i): int(m) for p in papers for i, (m, _) in enumerate(p["q"])}
        rows = [{"code": p["code"].upper(), "s": p["s"], "file": p["file"], "scan": p["scan"], "n": len(p["q"]), "q": sorted(p["got"])} for p in papers if len(p["got"]) >= 4 and p["s"] >= FIRST]
        if rows:
            rows.sort(key=lambda r: (-r["s"], r["code"], r["file"]))
            place = {r["file"]: i for i, r in enumerate(rows)}
            ask = [[t, text, sorted([place[f], marks[f, i]] for f, i in found if f in place and (f, i) in marks)] for t, text, found in asked(key)]
            out[key] = {"topics": [t[:2] for t in topic_list], "papers": rows, "ask": [a for a in ask if a[2]]}
    every = [p for s in out.values() for p in s["papers"]]
    (ROOT / "data" / "papers.json").write_text(json.dumps({"questions": sum(p["n"] for p in every), "papers": len(every), "like": LIKE, "subjects": out},
                                                          separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{len(every)} papers, {sum(p['n'] for p in every)} questions, {len(out)} subjects")


if __name__ == "__main__":
    main(*sys.argv[1:3])
