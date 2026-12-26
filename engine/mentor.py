"""AI mentor: understands the message, then answers from the student's own data (no made-up facts)."""
import datetime as dt
import re

from . import language, personal, pyq
from .content import SUBJECTS, TOPICS
from .knowledge import SELF_RATING

OLD_PAPERS = re.compile(r"\b(imp|important|pyqs?|repeated|(old|purane|purana|previous|last|pichle)\s+(year\w*\s+|saal\w*\s+)?(question\s+)?(papers?|questions?)|baar\s*baar)\b", re.I)
HINGLISH = re.compile(r"\b(kya|hai|hain|mujhe|mera|meri|mere|nahi|nahin|nhi|kaise|kaun\w*|kab|kyu|kyun|aaj|bhai|batao|karu|karun|padh\w*|aata|aati|"
                      r"samajh\w*|chahiye|raha|rahi|ho|kitn\w*|ka|ke|ki|se|do|yeh|ye|ab|namaste|shukriya)\b", re.I)


def _date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {d:%b}"


def _hm(seconds):
    h, m = divmod(round(seconds / 60), 60)
    return f"{h}h {m}m" if h else f"{m}m"


def _sessions(p, say):
    n = max(1, round(p["hours"] * 60 / p["session"]))
    text = say(f" {p['session']} minute ke {n} session karo, beech mein 5 minute ka break.", f" Do {n} session{'s' if n > 1 else ''} of {p['session']} minutes with short breaks.")
    if "focus" in personal.picks(p.get("difficulty")):
        text += say(" Phone door rakhna.", " Keep your phone away while you study.")
    return text


def important(message, topics, items, say):
    """The topics that old papers of one subject asked most."""
    key = TOPICS[topics[0]]["subject"] if topics else next((TOPICS[i["topic"]]["subject"] for i in items if pyq.subject(TOPICS[i["topic"]]["subject"])), None)
    if not key or not SUBJECTS[key]["sems"]:
        return {"text": say("Subject ka naam bhi likho, jaise \"DBMS ke important questions\".", "Write the subject too, like \"important questions of DBMS\".")}
    d, name = pyq.subject(key), SUBJECTS[key]["name"]
    if not d:
        return {"text": say(f"{name} ka koi purana paper nahi mila, isliye main andaza nahi lagaunga.", f"I found no old paper of {name}, so I will not guess."), "papers": key}
    rows = d["ranking"]
    if len(topics) == 1:                   # one unit was named
        rows = [r for r in rows if r["unit"] == TOPICS[topics[0]]["unit"]] or rows
    n = len(d["papers"])
    listed = "; ".join(f"{i}. {r['ask'][0]['text'] if r['ask'] else r['title']} ({r['title']}, {r['papers']}/{n})" for i, r in enumerate(rows[:5], 1))
    return {"papers": key, "text": say(f"{name} ke {n} purane papers mein yeh sabse zyada kaam ke hain: {listed}. Bracket mein topic hai aur woh kitne papers mein aaya.",
                                       f"From {n} old papers of {name}, do these first: {listed}. The bracket shows the topic and how many papers asked it.")}


def answer(message, ctx, weights):
    """Returns (reply, mastery changes). reply = {text, topic?, resources?, intent, confidence}."""
    hi = len(HINGLISH.findall(message)) >= 1
    say = lambda h, e: h if hi else e
    kind, conf = language.intent(message)
    topics = language.find_topics(message, weights)
    plan, stats, state = ctx["plan"], ctx["stats"], ctx["state"]
    items = [i for i in plan["items"] if not i["optional"]] or plan["items"]
    out, changes = {"intent": kind, "confidence": round(conf, 2)}, {}

    if OLD_PAPERS.search(message):
        return {**out, **important(message, topics, items, say), "intent": "papers"}, changes

    neg, pos = language.NEGATIVE.search(message), language.POSITIVE.search(message)
    if topics and kind not in ("resource", "explain", "why"):
        if neg:
            kind = "struggle"
        elif pos:
            kind = "known"
        elif conf < 0.45:
            kind = "explain"
    if kind in ("struggle", "known", "explain") and not topics:
        kind = "weak" if kind == "struggle" and conf >= 0.45 else "unknown"
    elif not topics and conf < 0.3:
        kind = "unknown"
    out["intent"] = kind
    tid = topics[0] if topics else None
    if topics and len(topics) > 1:          # a whole subject: start from its weakest unit
        tid = min(topics, key=lambda t: (state[t], t))

    if kind == "struggle":
        weak_pre = [p for p in TOPICS[tid]["prereqs"] if state[p] < 0.45]
        changes = {t: min(state[t], SELF_RATING[0] + 0.05) for t in topics}
        new = {**state, **changes}
        t = TOPICS[tid]
        text = say(f"Koi baat nahi, {t['title']} ko main tumhare roadmap mein aage la raha hoon.",
                   f"No problem. I have marked {t['title']} as weak, so your roadmap will give it more time.")
        if weak_pre:
            text += say(f" Pehle {TOPICS[weak_pre[0]]['title']} dekh lo, uske bina yeh mushkil lagega.",
                        f" Look at {TOPICS[weak_pre[0]]['title']} first, because this topic builds on it.")
        text += say(" Yahan se shuru karo:", " Start here:")
        out.update(text=text, topic=tid, topic_title=t["title"], resources=ctx["resources"](tid, new)[:3])
    elif kind == "known":
        changes = {t: max(state[t], SELF_RATING[2]) for t in topics}
        name = SUBJECTS[TOPICS[tid]["subject"]]["name"] if len(topics) > 1 else TOPICS[tid]["title"]
        out.update(text=say(f"Badhiya! {name} ko maine kam time diya hai. Pakka karne ke liye ek chhota test de do.",
                            f"Great. I have reduced the time for {name}. Take a short check to confirm it."), topic=tid, topic_title=TOPICS[tid]["title"], check=True)
    elif kind == "explain":
        t = TOPICS[tid]
        out.update(text=say(f"{t['title']} mein yeh cheezein aati hain: {', '.join(t['keywords'][:7])}. Tumhara abhi ka level {round(state[tid] * 100)}% hai. Samajhne ke liye yeh dekho:",
                            f"{t['title']} covers {', '.join(t['keywords'][:7])}. Your current level is {round(state[tid] * 100)}%. These explain it well:"),
                   topic=tid, topic_title=t["title"], resources=ctx["resources"](tid)[:3])
    elif kind == "resource":
        tid = tid or (items[0]["topic"] if items else next(iter(weights)))
        out.update(text=say(f"{TOPICS[tid]['title']} ke liye tumhare level ke hisaab se yeh best hain:", f"Best matches for {TOPICS[tid]['title']} at your level:"),
                   topic=tid, topic_title=TOPICS[tid]["title"], resources=ctx["resources"](tid)[:4])
    elif kind == "next":
        if ctx["reviews"]:
            r = ctx["reviews"][0]
            first = say(f"Pehle 10 minute {r['title']} revise karo. ", f"First revise {r['title']} for 10 minutes. ")
        else:
            first = ""
        if items:
            i = items[0]
            out.update(text=first + say(f"Aaj {i['title']} padho ({i['subject']}). {i['hours']:g} ghante lagenge. Yeh isliye: tumhara level abhi {round(i['mastery'] * 100)}% hai.",
                                        f"Study {i['title']} today ({i['subject']}). It needs about {i['hours']:g} hours. {i['why']}")
                       + _sessions(ctx["profile"], say),
                       topic=i["topic"], topic_title=i["title"], resources=ctx["resources"](i["topic"])[:2])
        else:
            out["text"] = first + say("Tumhara roadmap poora ho gaya hai! Ab previous papers karo ya naya goal chuno.", "Your roadmap is complete. Practise previous papers or set a new goal.")
    elif kind == "weak":
        rows = sorted((t for grp in ctx["gaps"] for t in grp["topics"]), key=lambda t: t["mastery"])
        low = ", ".join(f"{t['title']} ({round(t['mastery'] * 100)}%)" for t in rows[:3])
        high = [t for t in rows if t["mastery"] >= 0.6][-2:]
        text = say(f"Sabse kamzor: {low}.", f"Weakest right now: {low}.")
        if high:
            names = ", ".join(t["title"] for t in high)
            text += say(f" Strong: {names}.", f" Strong: {names}.")
        out.update(text=text, topic=rows[0]["id"], topic_title=rows[0]["title"])
    elif kind == "streak":
        left = max(0, stats["target"] - stats["today"])
        text = say(f"Tumhari streak {stats['streak']} din ki hai. Aaj {_hm(stats['today'])} padha, is hafte {_hm(stats['week'])}.",
                   f"Your streak is {stats['streak']} days. Today {_hm(stats['today'])}, this week {_hm(stats['week'])}.")
        text += say(f" Aaj ka target poora karne ke liye {_hm(left)} aur padho.", f" Study {_hm(left)} more to meet today's target.") if left else \
            say(" Aaj ka target poora ho gaya!", " Today's target is done!")
        out["text"] = text
    elif kind == "time":
        if not items:
            out["text"] = say("Roadmap poora ho chuka hai.", "Your roadmap is already complete.")
        else:
            text = say(f"{plan['pace']:g} ghante roz ke hisaab se roadmap {_date(plan['finish'])} tak poora hoga.", f"At {plan['pace']:g} hours a day you finish on {_date(plan['finish'])}.")
            if plan.get("exams"):
                x = plan["exams"][0]
                text += say(f" Sabse pehla exam {x['name']} ka hai, {_date(x['date'])} ko.", f" Your next exam is {x['name']} on {_date(x['date'])}.")
            elif plan["days_left"] and plan["days_left"] > 0:
                text += say(f" Exam mein {plan['days_left']} din bache hain.", f" You have {plan['days_left']} days until the exam.")
            if plan["skipped"]:
                text += say(f" Sab kuch fit nahi ho raha, isliye {plan['skipped']} topics 'time bache toh' list mein hain.", f" Not everything fits, so {plan['skipped']} topics are marked 'if time is left'.")
            out["text"] = text
    elif kind == "why":
        i = next((x for x in items if x["topic"] in topics), items[0] if items else None)
        out["text"] = say("Main har topic ke liye quiz se tumhara level nikalta hoon, phir dekhta hoon kitna gap hai, kitne ghante lagenge aur uske baad kaunse topics khulte hain.",
                          "I estimate your level from the quiz, then weigh the gap, the hours needed and which later topics it unlocks.")
        if i:
            out["text"] += say(f" {i['title']} abhi isliye upar hai: tumhara level {round(i['mastery'] * 100)}% hai.", f" {i['title']}: {i['why']}")
            out.update(topic=i["topic"], topic_title=i["title"])
    elif kind == "motivate":
        out["text"] = say(f"Aisa sabke saath hota hai. Bas 15 minute ka chhota target rakho, phir break lo. Tum ab tak {_hm(stats['total'])} padh chuke ho. Agar tension zyada ho rahi hai, toh kisi dost ya ghar wale se zaroor baat karo.",
                          f"This happens to everyone. Try just 15 minutes, then take a break. You have already studied {_hm(stats['total'])}. If the stress feels heavy, talk to a friend or family member.")
        if items:
            out.update(topic=items[0]["topic"], topic_title=items[0]["title"])
    elif kind == "greet":
        out["text"] = say(f"Hi {ctx['name']}! Mujhse poocho: \"aaj kya padhu\", \"mera weak topic\", \"normalization ka video do\" ya \"streak kitni hai\".",
                          f"Hi {ctx['name']}! Ask me \"what should I study today\", \"my weak topics\", \"video for normalization\" or \"my streak\".")
    else:
        out["text"] = say("Yeh main samajh nahi paya. Main padhai ke plan, topics, videos aur streak mein madad kar sakta hoon. Admin se poochne ke liye Help page use karo.",
                          "I did not understand that. I can help with your plan, topics, videos and streak. For anything else, ask the admin on the Help page.")
    return out, changes
