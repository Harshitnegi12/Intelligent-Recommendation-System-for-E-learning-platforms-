"""Understands short Hinglish or English messages: intent, topic and known/unknown polarity."""
import json
import re

from .content import DATA, SUBJECTS, TOPICS
from .ml import SoftmaxRegression, Tfidf, dot

INTENTS = json.loads((DATA / "intents.json").read_text(encoding="utf-8"))
ALIASES = {"dbms": "DBMS", "database": "DBMS", "databases": "DBMS", "os": "OS", "operating system": "OS",
           "operating systems": "OS", "cn": "CN", "computer network": "CN", "computer networks": "CN", "networking": "CN",
           "toc": "TOC", "tafl": "TOC", "automata": "TOC", "daa": "DAA", "algorithms": "DAA", "algorithm": "DAA",
           "ds": "DS", "dsa": "DS", "data structure": "DS", "data structures": "DS", "coa": "COA",
           "computer organization": "COA", "discrete": "DM", "discrete maths": "DM", "dstl": "DM",
           "python": "PY", "java": "JAVA", "oop": "JAVA", "oops": "JAVA", "c": "PL", "c programming": "PL", "c language": "PL",
           "compiler": "CD", "compiler design": "CD", "software engineering": "SE", "web technology": "WT", "web": "WT",
           "machine learning": "ML", "ml": "ML", "ai": "AI", "artificial intelligence": "AI", "cloud": "CC",
           "cloud computing": "CC", "cryptography": "CNS", "cyber security": "CYB", "cybersecurity": "CYB",
           "maths": "CAL", "math": "CAL", "calculus": "CAL", "aptitude": "GX.1", "reasoning": "GX.2",
           "digital logic": "GX.3", "digital electronics": "EC.4", "probability": "GX.5", "statistics": "SK.5",
           "html": "WT.1", "css": "WT.2", "javascript": "WT.3", "js": "WT.3", "node": "WT.4", "nodejs": "WT.4",
           "mongodb": "WT.4", "react": "SK.2", "git": "SK.1", "github": "SK.1", "docker": "SK.11", "linux": "SK.10",
           "excel": "SK.4", "pandas": "SK.6", "numpy": "PY.5", "sql": "DBMS.2", "joins": "DBMS.2", "power bi": "SK.7",
           "leetcode": "SK.14", "pointers": "PL.3", "arrays": "DS.1", "array": "DS.1", "linked list": "DS.1", "stack": "DS.2",
           "queue": "DS.2", "recursion": "DS.2", "sorting": "DS.3", "searching": "DS.3", "trees": "DS.4", "tree": "DS.4",
           "graphs": "DS.5", "graph": "DS.5", "dp": "DAA.4", "er diagram": "DBMS.1", "normalisation": "DBMS.3",
           "deadlocks": "OS.3", "threads": "OS.3", "scheduling": "OS.3", "spring": "JAVA.5", "numericals methods": "NM",
           "maths 1": "M1", "m1": "M1", "maths 2": "M2", "m2": "M2", "maths 3": "M3", "m3": "M3", "maths 4": "M4", "m4": "M4", "maths 5": "M5", "m5": "M5",
           "pps": "PPS", "uhv": "UHV", "human values": "UHV", "soft computing": "SC", "big data": "BD", "deep learning": "DL", "dwdm": "DWDM",
           "data mining": "DWDM", "image processing": "IP", "computer graphics": "CG", "blockchain": "BC", "iot": "IOT", "nlp": "NLP", "oosd": "OOSD",
           "c++": "OOSD", "generative ai": "GAI", "physics": "PHY", "chemistry": "CHEM", "ethical hacking": "EH", "technical communication": "TC"}
NEGATIVE = re.compile(r"\b(nahi|nahin|nhi|nai|not|no|don'?t|dont|can'?t|cannot|never|weak|kamzor|zero|hard|tough|difficult|dikkat|"
                      r"confus\w*|struggl\w*|kam|bhool|bhul|forgot|new to|beginner)\b", re.I)
POSITIVE = re.compile(r"\b(aata|aati|aate|aa jata|know|knows|good|strong|comfortable|achh?a|achh?e|achh?i|expert|confident|done|"
                      r"complete\w*|finish\w*|ho gaya|ho gayi|seekh|learn(ed|t)|theek|thik)\b", re.I)
CLAUSE = re.compile(r"[,.;!?\n]|\b(?:but|lekin|par|magar|and|aur|while|jabki)\b", re.I)

# phrase -> topic ids (aliases first, then the syllabus keywords)
_PHRASES = {}
for _tid, _t in TOPICS.items():
    for _k in [*_t["keywords"], _t["title"]]:
        _PHRASES.setdefault(_k.lower(), []).append(_tid)
_words = re.compile(r"[a-z0-9+#./']+")

_x = [s for v in INTENTS.values() for s in v]
_y = [k for k, v in INTENTS.items() for _ in v]
_letters = Tfidf(letters=(2, 5)).fit(_x)
_clf = SoftmaxRegression().fit([_letters.transform(s) for s in _x], _y)
_ids = list(TOPICS)
_texts = [f"{t['title']} {t['title']} {' '.join(t['keywords'])}" for t in TOPICS.values()]
_vec = Tfidf().fit(_texts)
_docs = [_vec.transform(s) for s in _texts]


def intent(text):
    probs = _clf.scores(_letters.transform(text))
    best = max(probs)
    return _clf.classes[probs.index(best)], best


def _in(phrase, text):
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", text) is not None


def find_topics(text, prefer=(), strict=False):
    """Best matching topic ids. A subject name gives all its units. `prefer` = the student's goal topics.
    `strict` needs a clearly named topic, with no guess from similar wording."""
    low = " ".join(_words.findall(text.lower()))
    prefer = set(prefer)
    hits = [(len(p), ids) for p, ids in _PHRASES.items() if len(p) > 2 and _in(p, low)]
    alias = [(len(a), a) for a in ALIASES if _in(a, low)]
    if strict:
        hits, alias = [h for h in hits if h[0] >= 7], [a for a in alias if a[0] >= 4]
    if alias and (not hits or max(alias)[0] >= max(h[0] for h in hits)):
        target = ALIASES[max(alias)[1]]
        return [target] if "." in target else list(SUBJECTS[target]["topics"])
    if hits:
        best = max(h[0] for h in hits)
        ids = [t for n, group in hits if n == best for t in group]
        return ([t for t in ids if t in prefer] or ids)[:3]
    if strict:
        return []
    query = _vec.transform(low)
    ranked = sorted(((dot(d, query), tid) for d, tid in zip(_docs, _ids)), key=lambda x: -x[0])
    if ranked[0][0] > 0.22:
        return [next((tid for _, tid in ranked[:3] if tid in prefer), ranked[0][1])]
    return []


def read_profile(text):
    """'python aata hai par sql nahi aati' -> [{topics, level, phrase}]. Level: 0 new .. 3 strong."""
    found = []
    pending = []
    for clause in CLAUSE.split(text or ""):
        clause = (clause or "").strip()
        if not clause:
            continue
        topics = find_topics(clause)
        neg, pos = NEGATIVE.search(clause), POSITIVE.search(clause)
        if topics:
            pending.append((topics, clause))
        if (neg or pos) and pending:
            level = 0 if neg else 3 if re.search(r"strong|expert|achh?e|very good|confident", clause, re.I) else 2
            found += [{"topics": t, "level": level, "phrase": c} for t, c in pending]
            pending = []
    return found
