"""The full video library of the AKTU channels, and a reader that turns a lecture title into a subject and unit.

data/library.json holds {channels, playlists, videos}. Each video is [id, title, channel, playlist, minutes, topic, subject].
"""
import json
import re

from . import language
from .content import DATA, SUBJECTS, TOPICS

I = re.I
# First match wins, so longer or more specific names come first.
NAMES = [(s, re.compile(p, I)) for s, p in [
    ("DSYS", r"distributed systems?|kcs-?077"),
    ("DL", r"deep learning|bai-?701|kcs-?078"),
    ("BD", r"\bbig data\b|bcs-?061|kcs-?061"),
    ("DWDM", r"data ware?house?|data mining|\bdwdm\b|bcs-?058"),
    ("SC", r"soft computing|bcs-?056|kcs-?056"),
    ("SPM", r"software project|\bspm\b|[bk]oe-?068"),
    ("OOSD", r"\boosd\b|with c ?\+\+|object oriented system design|bcs-?054|kcs-?054"),
    ("IP", r"image processing|bcs-?057|kcs-?062"),
    ("CG", r"computer graphics|bcs-?053|kcs-?053"),
    ("BC", r"block ?chain|bcs-?063|kcs-?714|bai-?071"),
    ("IOT", r"internet of things|bcs-?070|kcs-?712"),
    ("MC", r"mobile computing|kcs-?711"),
    ("DC", r"data compression|bcs-?064|kcs-?064"),
    ("RER", r"renewable energy|[bk]oe-?074"),
    ("COI", r"constitution of india|\bcoi\b|bnc-?[56]01"),
    ("ITK", r"traditional knowledge|bnc-?[56]02"),
    ("IKS", r"indian knowledge system|aas-?[12]04"),
    ("UHV", r"human values|\buhv\b|bve-?[34]01|kve-?[34]01"),
    ("TC", r"technical communication|bas-?[34]01"),
    ("ESUS", r"environment ?(and|&) ?sustain|aac-?[12]01"),
    ("EVS", r"environment ?(and|&) ?ecology|\bevs\b|bas-?[12]04"),
    ("PCTW", r"professional communication|aas-?[12]05"),
    ("SOFT", r"soft ?skills?|bas-?[12]05"),
    ("ACHEM", r"\bcse\b.*applied chemistry|aas-?[12]02d"),
    ("CHEM", r"(engineering|engg\.?|eng\.?) chemistry|bas-?[12]02"),
    ("MECH", r"ame-?[12]01a"),
    ("OME", r"(?<!& ce stream )\bfme\b|bme-?[12]01|mechanical engineering"),
    ("DE", r"digital electronics|[bk]oe-?[34]10|koe-?0[34]9"),
    ("M4", r"math(ematic)?s?[- ]?(4|iv)\b|bas-?[34]03"),
    ("M3", r"math(ematic)?s?[- ]?(3|iii)\b|bas-?[34]02"),
    ("M5", r"math(ematic)?s?[- ]?(5|v)\b|bas-?[34]04"),
    ("M2", r"math(ematic)?s?[- ]?(2|ii)\b|bas-?203|kas-?203"),
    ("CNS", r"cryptography|kcs-?074|bcs-?072"),
    ("CYB", r"cyber ?security|b?cc-?301|bcc-?401"),
    ("CC", r"cloud computing|kcs-?713|bcs-?071"),
    ("AIP", r"prompt engineering|\bai ?& ?pe\b|aai-?[12]01"),
    ("DA", r"(?<!big )data analytics|bcs-?052|kcs-?051"),
    ("ML", r"machine learning|\bmlt\b|bcs-?055|kcs-?055"),
    ("AI", r"(?<!generative )artific?i?al intelligence|bcs-?701|khu-?071|\bAI unit"),
    ("COA", r"computer organi[sz]a+tion|\bcoa\b|bcs-?302"),
    ("DM", r"\bdstl\b|discrete (structure|math)|[bk]cs-?303"),
    ("NM", r"numerical methods|aas-?203d"),
    ("EDS", r"essentials? of data struct|acs-?201"),
    ("DS", r"data stru?ct?ure|\bDS (unit|one shot|20|most)|[-I|] ?DS\b|bcs-?301"),
    ("OS", r"operating system|\bOS (unit|one shot|aktu|kapil)|bcs-?401"),
    ("TOC", r"\btafl\b|theory of automata|automata theory|theory of computation|bcs-?402"),
    ("JAVA", r"\bjava\b(?! ?script)|bcs-?403"),
    ("DBMS", r"\bdbms\b|database management|bcs-?501"),
    ("WT", r"web ?tech|bcs-?502"),
    ("DAA", r"\bdaa\b|design (and|&)? ?analysis (of )?algo|analysis (and|&|of) (design|algo)|bcs-?503"),
    ("SE", r"software engineering(?! intern)|bcs-?601|kcs-?601"),
    ("CD", r"compiler design|bcs-?602"),
    ("CN", r"computer networks?\b|bcs-?603|kcs-?603"),
    ("PY", r"\bpython\b|bcc-?[34]02"),
    ("QP", r"quantum physics|aas-?[12]01e|(applied|engineering|engg\.?) physics|bas-?[12]01\b"),
    ("EC", r"electronics eng|aec-?[12]01|bec-?[12]01|\bfec\b"),
    ("EE", r"electrical eng|a?ee-?[12]01a?|bee-?[12]01|\bfee\b"),
    ("PL", r"programm?ing langu?a?u?n?g|acs-?101|\bpps\b|programming for problem|bcs-?[12]01"),
    ("CAL", r"calculus and linear|aas-?103d|(applied|engineering|engg\.?|eng\.?) ?math(ematic)?s?[- ]?(1|i)\b|maths?[- ]?(1|i)\b|bas-?103"),
]]
# Same words, different course. These stay in the library but are not matched to an AKTU CSE unit.
OTHER = re.compile(r"\b(rgpv(?!.*(aktu|sppu))(?<!aktu i rgpv)|gen ai|mba|bca|bbc-?\d|mca|cs-?[4-6]0\d|job|jobs|internship|intern|hiring|date ?sheet|offer|podcast|"
                   r"control system|power system|"
                   r"result|counsell?ing|registration|admit card|me & ce stream|sem-?4 civil|electronic devices)\b", I)
UNIT = re.compile(r"\b(?:unit|module|u)\s*[-–—:.]?\s*(iii|ii|iv|v|i|[1-5])\b|\blec(?:ture)?[- .]*([1-5])\.\d", I)
# A second unit number (Unit-1 to 5, UNIT-1 & 2, All Units) means the video covers the whole subject.
MANY = re.compile(r"\ball[- ]units?\b|unit\s*[-–]?\s*\d\s*(?:to|&|,|\+|and)\s*(?:unit)?\s*[-–]?\s*\d", I)
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5}
# First-year units were rearranged in 2026-27. Older lectures are matched by their words, not their unit number.
NEW_CODES = re.compile(r"2026-27|aas-?103d|acs-?101|aas-?[12]01e|aee-?[12]01|aec-?[12]01|aai-?[12]01|calculus and linear|"
                       r"quantum physics|programm?ing langu?a?u?n?g|prompt engineering|\bcse\b.*\bfec\b", I)
OLD_PAPER = {"CAL": "M1", "PL": "PPS", "QP": "PHY", "EE": "OEE", "EC": "OEC"}       # new first-year paper -> the one it replaced
FIRST_YEAR = {"CAL", "PL", "QP", "EE", "EC", "AIP"}
REARRANGED = [("CAL.4", r"matri(x|ces)"), ("CAL.1", r"differential calculus|jacobian|partial deriv"), ("CAL.2", r"multiple integra|beta|gamma"),
              ("CAL.3", r"vector calculus"), ("CAL.5", r"vector space"), ("QP.1", r"quantum mech|schrodinger|uncertainty"),
              ("QP.4", r"laser|fib(re|er) optic"), ("QP.5", r"superconduct|nano"), ("QP.2", r"quantum theory of solid|energy band"),
              ("EE.1", r"\bdc circuit"), ("EE.2", r"\bac circuit|ac fundamental"), ("EE.4", r"transformer|magnetic circuit"),
              ("EE.5", r"electrical machine|dc motor|induction motor"), ("EC.1", r"diode|rectifier|clipper|zener"),
              ("EC.2", r"\bbjt\b|transistor|\bfet\b|mosfet"), ("EC.3", r"op-?amp|operational amp"), ("EC.4", r"k-?map|logic gate|number system|digital elec"),
              ("PL.3", r"\barrays?\b|pointer|structure"), ("PL.2", r"\bloop|function|recursion"), ("PL.1", r"operator|data type|basics? of c")]
# Units of different papers that teach the same thing, so their lectures are shared.
SAME = {}
for _group in ("CAL.4 M1.1", "CAL.1 M1.3 M1.2", "CAL.2 M1.4", "CAL.3 M1.5", "QP.1 PHY.1", "QP.4 PHY.4", "QP.5 PHY.5", "EE.1 OEE.1", "EE.2 OEE.2",
               "EE.4 OEE.3", "EE.5 OEE.4", "EC.1 OEC.1", "EC.2 OEC.2", "EC.3 OEC.3", "EC.4 OEC.4", "PL.1 PPS.1 PPS.2", "PL.2 PPS.4", "PL.3 PPS.5 PPS.3",
               "M3.1 M4.1", "M3.2 M4.2", "M3.3 M4.3"):
    for _t in _group.split():
        SAME[_t] = [x for x in _group.split() if x != _t]
REARRANGED = [(t, re.compile(p, I)) for t, p in REARRANGED]
# Maths units were renumbered more than once, so the words in the title decide first.
MATHS = [(t, re.compile(p, I)) for t, p in [
    ("M1.1", r"\bmatri(x|ces)"), ("M1.3", r"jacobian|lagrange|taylor|maclaurin|maxima|differential calculus[- ]?(2|ii)\b"),
    ("M1.2", r"leibnitz|successive|partial diff|partial deriv|curve tracing|differential calculus[- ]?(1|i)\b"),
    ("M1.4", r"multiple integra|double integra|triple integra|\bbeta\b|\bgamma\b"), ("M1.5", r"vector calculus|\bgradient|stoke|divergence"),
    ("M2.2", r"laplace transform"), ("M2.3", r"fourier series|sequence|convergence"), ("M2.1", r"differential equation"),
    ("M2.4", r"analytic function|complex.*differentiation|conformal|cauchy.?riemann"), ("M2.5", r"complex.*integra|residue|laurent")]]


def _subject(text):
    """The subject named in words wins over a course code, because uploaders sometimes mistype the code."""
    found = [(s, p.search(text)) for s, p in NAMES]
    found = [(s, m.group(0)) for s, m in found if m]
    words = [s for s, m in found if not re.fullmatch(r"[a-z]{2,3}-?\d{2,3}[a-z]?", m, I)]
    return words[0] if words else found[0][0] if found else None


def classify(title, playlist=""):
    """'DBMS UNIT-3 ONE SHOT' -> ('DBMS', 'DBMS.3'). Either part can be None."""
    if OTHER.search(title) or OTHER.search(playlist):
        return None, None
    subject = _subject(title)
    unit = UNIT.search(title)
    if not subject and (unit or re.search(r"\blec", title, I)):
        subject = _subject(playlist)
    if not subject:
        return None, None
    if subject == "OME" and re.search(r"2026-27|cse, ec, ee", f"{title} {playlist}", I):
        subject = "MECH"
    if subject == "DE" and re.search(r"electronics engg|\bfec\b|bec-?[12]01", f"{title} {playlist}", I):
        subject = "OEC"
    # an older first-year lecture follows the units of the old paper
    if subject in OLD_PAPER and not NEW_CODES.search(title + " " + playlist) and (unit or MANY.search(title)):
        subject = OLD_PAPER[subject]
    if MANY.search(title):
        return subject, None
    if subject in ("M1", "M2"):
        named = next((t for t, p in MATHS if t.startswith(subject + ".") and p.search(title)), None)
        if named:
            return subject, named
    if unit and (subject not in FIRST_YEAR or NEW_CODES.search(title + " " + playlist)):
        n = (unit.group(1) or unit.group(2)).lower()
        topic = f"{subject}.{ROMAN.get(n) or n}"
        return subject, topic if topic in TOPICS else None
    if subject in FIRST_YEAR:
        return subject, next((t for t, p in REARRANGED if t.startswith(subject + ".") and p.search(title)), None)
    named = [t for t in language.find_topics(title, strict=True) if t.startswith(subject + ".")]
    return subject, named[0] if len(named) == 1 else None


def _load():
    raw = json.loads((DATA / "library.json").read_text(encoding="utf-8"))
    out = []
    for vid, title, ch, pl, minutes, topic, subject in raw["videos"]:
        out.append({"id": "l-" + vid, "title": title, "provider": raw["channels"][ch], "playlist": raw["playlists"][pl] if pl is not None else "",
                    "url": "https://www.youtube.com/watch?v=" + vid, "minutes": minutes, "topic": topic, "subject": subject,
                    "type": "video", "lang": "hi", "level": 1 if minutes < 60 else 2, "tags": "aktu"})
    return raw["channels"], out


CHANNELS, VIDEOS = _load()
BY_ID = {v["id"]: v for v in VIDEOS}
_BY_TOPIC = {}
for _v in VIDEOS:
    if _v["topic"]:
        _BY_TOPIC.setdefault(_v["topic"], []).append(_v)
_WORDS = [f"{v['title']} {v['playlist']}".lower() for v in VIDEOS]


def _quality(v):
    """Full unit videos first, then normal lectures, then question lists and very short clips. Newer first on a tie."""
    t = v["title"].lower()
    return (2 if "one shot" in t or "one-shot" in t else 0) + (1 if v["minutes"] >= 20 else -1) - (2 if re.search(r"important|imp |2 marks|pyq series|strategy", t) else 0)


def _of(tid):
    return _BY_TOPIC.get(tid, []) + [v for t in SAME.get(tid, []) for v in _BY_TOPIC.get(t, [])]


def for_topic(tid, per_channel=1):
    """The best videos for a unit, taking each channel in turn so that no channel hides the others."""
    picked, count = [], {}
    for v in sorted(_of(tid), key=lambda v: -_quality(v)):
        family = "Multi Atoms" if v["provider"].startswith("Multi Atoms") else v["provider"]
        if count.get(family, 0) < per_channel:
            count[family] = count.get(family, 0) + 1
            picked.append(v)
    return picked


def count(tid):
    return len(_of(tid))


def search(q="", channel="", subject="", topic="", page=0, size=30):
    words, units = q.lower().split(), {topic, *SAME.get(topic, [])}
    hits = [v for v, w in zip(VIDEOS, _WORDS)
            if (not channel or v["provider"] == channel) and (not topic or v["topic"] in units)
            and (not subject or v["subject"] == subject or (subject == "other" and not v["subject"]))
            and all(x in w for x in words)]
    return len(hits), hits[page * size:(page + 1) * size]


def subjects():
    have = {v["subject"] for v in VIDEOS}
    return [{"id": s, "name": SUBJECTS[s]["name"]} for s in SUBJECTS if s in have]
