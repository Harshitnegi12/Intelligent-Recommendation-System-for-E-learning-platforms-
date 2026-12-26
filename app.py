"""Intelligent Recommendation System for E-Learning Platforms: Flask backend."""
import datetime as dt
import functools
import hashlib
import json
import math
import os
import pathlib
import random
import re
import secrets
import socket
import time

import packages

packages.ensure()

import waitress                                                                  # noqa: E402
from flask import Flask, g, jsonify, render_template, request, session           # noqa: E402
from werkzeug.security import check_password_hash, generate_password_hash        # noqa: E402

import circulars
import db
import feeds
import mailer
from engine import knowledge, language, library, mentor, personal, planner, pyq, quiz, recommender
from engine.content import (BRANCHES as PLAN, DATA, GOALS, Q_BY_TOPIC, QUESTIONS, RESOURCES, SUBJECTS, TOPICS, goal_groups, goal_weights,
                            paper_code, papers_for, syllabus_link)

ENV = pathlib.Path(__file__).with_name(".env")
if ENV.exists():
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

COLLEGES = json.loads((DATA / "colleges.json").read_text(encoding="utf-8"))
BRANCHES = [b["name"] for b in PLAN["branches"]]
SHOW_TO = {"college": "Everyone in my college", "class": "Only my branch and semester", "none": "Nobody"}
MILESTONES = [7, 30, 50, 100, 150, 200, 250, 300, 365]
ADMIN_ID = re.compile(r"[a-z0-9][a-z0-9._-]{3,39}")
EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
DUMMY = generate_password_hash("not-a-real-password")


ONLINE = bool(os.environ.get("VERCEL"))        # Vercel sets this by itself; on your laptop it is never there


def secret_key():
    """The key that signs logins. Made once and kept in instance/, or in the database when there are no files online."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    if db.URL:
        con = db.connect()
        try:
            con.execute("INSERT INTO facts VALUES('secret',?) ON CONFLICT DO NOTHING", (secrets.token_hex(32),))
            con.commit()
            return con.execute("SELECT value FROM facts WHERE key='secret'").fetchone()["value"]
        finally:
            con.close()
    if ONLINE:
        return secrets.token_hex(32)     # no database yet, so nobody can log in anyway
    f = db.INSTANCE / "secret.key"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text(encoding="utf-8").strip()


NO_DATABASE = ONLINE and not db.URL
if not NO_DATABASE:
    db.init()
app = Flask(__name__)
app.json.sort_keys = False      # choices keep the order they are written in
app.config.update(SECRET_KEY=secret_key(), SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=ONLINE or os.environ.get("HTTPS") == "1", MAX_CONTENT_LENGTH=64 * 1024,
                  PERMANENT_SESSION_LIFETIME=dt.timedelta(days=30))


# ---------- helpers ----------
class Fail(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status


@app.errorhandler(Fail)
def on_fail(e):
    return jsonify(error=e.message), e.status


@app.errorhandler(db.Error)
def on_db_error(e):
    """A value of the wrong kind in a request is the sender's mistake. Everything else is logged for the owner, without details for the visitor."""
    app.logger.exception("database error")
    return jsonify(error="That could not be saved. Please check it and try again."), 400 if db.bad_value(e) else 500


@app.errorhandler(404)
def on_404(e):
    return (jsonify(error="Not found"), 404) if request.path.startswith("/api/") else (render_template("index.html"), 404)


@app.teardown_appcontext
def close(exc):
    con = g.pop("db", None)
    if con:
        if exc is None:
            con.commit()
        con.close()


@app.before_request
def guard():
    if NO_DATABASE:
        return ("The app is online, but its database is not connected yet. In Vercel open Storage, create a Neon database, "
                "connect it to this project and deploy again."), 503
    # every change must come from our own page: browsers do not let other sites send this header
    if request.method != "GET" and request.headers.get("X-App") != "1":
        raise Fail("Request blocked", 403)


@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' https://www.youtube.com https://s.ytimg.com; "
        "frame-src https://www.youtube.com https://www.youtube-nocookie.com; img-src 'self' data: https://i.ytimg.com; "
        "style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
    if ONLINE:
        r.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r


def visitor():
    """The visitor's address. Vercel stands in between and writes the real one in this header, replacing anything the visitor sent."""
    if ONLINE:
        return request.headers.get("X-Forwarded-For", "").split(",")[0].strip()[:45]
    return request.remote_addr or ""


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def today():
    """The student's own date (sent by the browser), accepted only within a day of the server's date."""
    server = dt.datetime.now(dt.timezone.utc).date()
    try:
        day = dt.date.fromisoformat(request.headers.get("X-Date", ""))
        return day if abs((day - server).days) <= 1 else server
    except ValueError:
        return server


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise Fail("Send JSON")
    return data


def text(data, key, limit=200, required=False, label=None):
    v = data.get(key)
    v = v.strip() if isinstance(v, str) else ""
    if required and not v:
        raise Fail(f"Please fill in {label or key}")
    if len(v) > limit:
        raise Fail(f"{label or key} is too long")
    return v


def number(data, key, low, high, default=None, kind=float, label=None):
    v = data.get(key)
    if v in (None, ""):
        return default
    try:
        v = kind(v)
    except (TypeError, ValueError):
        raise Fail(f"{label or key} must be a number")
    if not (low <= v <= high):
        raise Fail(f"{label or key} must be between {low} and {high}")
    return v


def user_row():
    if "user" not in g:
        u = db.one("SELECT * FROM users WHERE id=?", session.get("uid", 0))
        g.user = u if u and u["active"] and u["ver"] == session.get("ver") else None
    return g.user


def login_required(fn):
    @functools.wraps(fn)
    def inner(*a, **k):
        if not user_row():
            raise Fail("Please log in", 401)
        return fn(*a, **k)
    return inner


def student(fn):
    @functools.wraps(fn)
    @login_required
    def inner(*a, **k):
        if g.user["role"] != "student":
            raise Fail("This page is for students", 403)
        return fn(*a, **k)
    return inner


def admin(fn):
    @functools.wraps(fn)
    @login_required
    def inner(*a, **k):
        if g.user["role"] != "admin":
            raise Fail("Admins only", 403)
        return fn(*a, **k)
    return inner


def limit(key, count, seconds, message):
    t = time.time()
    db.run("DELETE FROM attempts WHERE ts<?", t - 86400)
    n = db.one("SELECT COUNT(*) n FROM attempts WHERE key=? AND ts>?", key, t - seconds)["n"]
    if n >= count:
        raise Fail(message, 429)


def hit(key):
    db.run("INSERT INTO attempts VALUES(?,?)", key, time.time())
    db.get().commit()


def first_ver():
    """A random start, so a browser that was logged in to a deleted account can never open a new account with the same number."""
    return secrets.randbelow(2**31) + 1


def sign_in(u):
    session.clear()
    session.permanent = True
    session["uid"], session["ver"] = u["id"], u["ver"]
    db.run("UPDATE users SET last_seen=? WHERE id=?", now(), u["id"])


def check_password_rule(pw):
    if not isinstance(pw, str) or len(pw) < 8:
        raise Fail("Password needs at least 8 characters")
    if len(pw) > 200:
        raise Fail("Password is too long")
    return pw


def college_key(name):
    base = re.sub(r"\(.*?\)", "", name.lower())
    return re.sub(r"[^a-z0-9]", "", base.replace("&", "and"))


def match_college(name):
    """'IET Lucknow' or 'akgec' -> the full name in our list, so classmates end up together."""
    words = set(re.findall(r"[a-z0-9]+", name.lower()))
    for full in COLLEGES:
        if college_key(full) == college_key(name):
            return full
    for full in COLLEGES:
        m = re.search(r"\((.*?)\)", full)
        if not m:
            continue
        short = m.group(1).lower()
        city = re.findall(r"[a-z]+", full.rsplit(",", 1)[-1].lower())
        clash = sum(f"({short})" in c.lower() for c in COLLEGES) > 1
        if set(short.split()) <= words and words <= set(short.split()) | set(city) and (not clash or words & set(city)):
            return full
    return re.sub(r"\s+", " ", name)


def profile(uid=None):
    row = db.one("SELECT * FROM profiles WHERE user_id=?", uid or g.user["id"])
    if not row:
        return None
    p = dict(row)
    for k in ("interests", "subjects", "ratings", "weights", "backlogs", "skills", "study_days", "hard", "basis", "papers", "extra", "exam_dates"):
        p[k] = json.loads(p[k]) if p[k] else None
    for k in ("difficulty", "best_time", "format", "career"):         # one word in old rows, a list in new ones
        p[k] = json.loads(p[k]) if (p[k] or "").startswith("[") else personal.picks(p[k])
    p["papers"], p["extra"], p["exam_dates"] = p["papers"] or [], p["extra"] or {}, p["exam_dates"] or {}
    p["show_to"] = p["show_to"] or ("college" if p["share"] else "none")
    return p


def need_goal():
    p = profile()
    if not p or not p["goal"]:
        raise Fail("Set your goal first", 409)
    return p


def groups_of(p):
    return goal_groups(p["goal"], p["semester"], p["subjects"], p["track"])


def subjects_of(p):
    """The student's subjects with their back papers, each once."""
    return [k for k in dict.fromkeys((p["papers"] or []) + (p["backlogs"] or []) + (p["subjects"] or [])) if k in SUBJECTS and SUBJECTS[k]["sems"]]


def exams_of(p):
    """The exam dates this student knows: {subject: date}."""
    return {k: dt.date.fromisoformat(p["exam_dates"][k]) for k in subjects_of(p) if p["exam_dates"].get(k)}


def coming_groups(p, day):
    """The goal without the subjects whose exam is over."""
    over = {k for k, d in exams_of(p).items() if d < day} if p["goal"] == "semester" else set()
    return [x for x in groups_of(p) if x["id"] not in over]


def read_exam_dates(given, p, allowed):
    """{subject: "2027-01-05", or "" while AKTU has not announced it}. A date that has passed may stay, but not be added."""
    out = {k: v for k, v in p["exam_dates"].items() if k in allowed}
    for k, v in given.items() if isinstance(given, dict) else ():
        if k not in allowed or (v or "") == out.get(k):
            continue
        if v:
            name = SUBJECTS[k]["name"]
            try:
                date = dt.date.fromisoformat(v)
            except (ValueError, TypeError):
                raise Fail(f"The exam date of {name} is not valid")
            if not today() <= date <= today() + dt.timedelta(days=1100):
                raise Fail(f"The exam date of {name} must be today or later" if date < today() else f"Check the year in the exam date of {name}")
            v = date.isoformat()
        out[k] = v or ""
    return out


def mastery(uid):
    state = {t: 0.12 for t in TOPICS}
    state.update({r["topic"]: r["p"] for r in db.all("SELECT topic,p FROM mastery WHERE user_id=?", uid) if r["topic"] in TOPICS})
    return state


def save_mastery(uid, changes):
    db.many("INSERT INTO mastery VALUES(?,?,?) ON CONFLICT(user_id,topic) DO UPDATE SET p=excluded.p", [(uid, t, p) for t, p in changes.items()])


# ---------- notifications ----------
def notify(uid, kind, message, link=""):
    db.run("INSERT INTO notifications(user_id,kind,text,link,created) VALUES(?,?,?,?,?)", uid, kind, message, link, now())


def once(uid, kind, key):
    return db.run("INSERT INTO events VALUES(?,?,?,?) ON CONFLICT DO NOTHING", uid, kind, key, now()).rowcount == 1


def tell_classmates(uid, kind, message, close_only=True):
    """Tell students of the same college. close_only keeps it to the same semester, goal or track."""
    me = profile(uid)
    if not me or not me["share"] or me["show_to"] == "none" or not me["college_key"]:
        return 0
    sql = ("SELECT p.user_id,p.college_key,p.branch,p.semester FROM profiles p JOIN users u ON u.id=p.user_id "
           "WHERE p.college_key=? AND p.user_id<>? AND p.notify_class=1 AND u.active=1")
    args = [me["college_key"], uid]
    if close_only:
        sql += " AND (p.semester=? OR (p.goal=? AND p.goal='gate') OR (p.track=? AND p.goal='skill'))"
        args += [me["semester"], me["goal"], me["track"] if me["goal"] == "skill" else None]
    blocked = blocked_with(uid)
    rows = [r for r in db.all(sql, *args) if r["user_id"] not in blocked and shows_to(me, r)]
    for r in rows:
        notify(r["user_id"], kind, message, "friends")
    return len(rows)


def shows_to(owner, viewer):
    """The owner decides who sees their profile: the whole college, their own class, or nobody."""
    if not owner["college_key"] or owner["college_key"] != viewer["college_key"]:
        return False
    show = owner["show_to"] or ("college" if owner["share"] else "none")
    return show == "college" or (show == "class" and (owner["branch"], owner["semester"]) == (viewer["branch"], viewer["semester"]))


def blocked_with(uid):
    """Everyone this student blocked, and everyone who blocked them."""
    return {r["other"] if r["user_id"] == uid else r["user_id"] for r in db.all("SELECT * FROM blocks WHERE user_id=? OR other=?", uid, uid)}


def first_name(name):
    return name.split()[0]


def add_videos(videos, source):
    """Store new videos and tell students whose goal or interests include the topic."""
    fresh = []
    for v in videos:
        if v["topic"] in TOPICS and re.fullmatch(r"[\w-]{11}", v["id"]):
            if db.run("INSERT INTO videos VALUES(?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING", v["id"], v["title"][:200], v["channel"][:80],
                      v["topic"], v["lang"], v["published"], source, now()).rowcount:
                fresh.append(v)
    recent = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=7)).isoformat()
    fresh = [v for v in fresh if v["published"] >= recent]
    if not fresh:
        return 0
    sent = 0
    for r in db.all("SELECT p.user_id FROM profiles p JOIN users u ON u.id=p.user_id WHERE p.notify_videos=1 AND u.active=1 AND u.role='student' AND p.goal IS NOT NULL"):
        p = profile(r["user_id"])
        wanted = interest_topics(p)
        mine = [v for v in fresh if v["topic"] in wanted and p["language"] in (v["lang"], "any")]
        for v in mine[:3]:     # at most three popups per refresh
            notify(p["user_id"], "video", f"New video for {TOPICS[v['topic']]['title']}: {v['title']} ({v['channel']})", f"topic/{v['topic']}")
            sent += 1
    return sent


def interest_topics(p):
    wanted = {t for grp in groups_of(p) for t in grp["topics"]}
    for track in p["interests"] or []:
        if track in GOALS["skills"]:
            wanted |= set(GOALS["skills"][track]["topics"])
    return wanted


# ---------- study time and streak ----------
def add_study(uid, day, seconds, topic, source, hours):
    d = day.isoformat()
    db.run("INSERT INTO day_target VALUES(?,?,?) ON CONFLICT DO NOTHING", uid, d, hours * 3600)
    row = db.one("SELECT id FROM study WHERE user_id=? AND day=? AND topic IS NOT DISTINCT FROM ? AND source=?", uid, d, topic, source) if source == "video" else None
    if row:
        db.run("UPDATE study SET seconds=seconds+? WHERE id=?", seconds, row["id"])
    else:
        db.run("INSERT INTO study(user_id,day,seconds,topic,source) VALUES(?,?,?,?,?)", uid, d, seconds, topic, source)
    celebrate(uid)


def study_stats(uid, day, hours):
    """Streak and totals. The student's chosen rest days neither add to a streak nor break it."""
    row = db.one("SELECT study_days FROM profiles WHERE user_id=?", uid)
    chosen = json.loads(row["study_days"] or "[]") if row else []
    rest = lambda d: bool(chosen) and d.weekday() not in chosen
    totals = {r["day"]: r["s"] for r in db.all("SELECT day,SUM(seconds) s FROM study WHERE user_id=? GROUP BY day", uid)}
    targets = {r["day"]: r["seconds"] for r in db.all("SELECT day,seconds FROM day_target WHERE user_id=?", uid)}
    met = {d for d, s in totals.items() if s >= targets.get(d, hours * 3600) - 1}
    cursor = day if day.isoformat() in met else day - dt.timedelta(days=1)
    streak, start, oldest = 0, None, min(met, default="9")
    while cursor.isoformat() >= oldest and (cursor.isoformat() in met or rest(cursor)):
        if cursor.isoformat() in met:
            streak, start = streak + 1, cursor
        cursor -= dt.timedelta(days=1)
    best = run_ = 0
    prev = None
    for d in sorted(met):
        cur = dt.date.fromisoformat(d)
        joined = prev and all(rest(prev + dt.timedelta(days=i)) for i in range(1, (cur - prev).days))
        run_ = run_ + 1 if joined else 1
        best, prev = max(best, run_), cur
    last14 = [totals.get((day - dt.timedelta(days=i)).isoformat(), 0) for i in range(1, 15)]
    first = min(totals, default=None)
    window = min(14, max(0, (day - dt.date.fromisoformat(first)).days)) if first else 0
    on = sum(not rest(day - dt.timedelta(days=i)) for i in range(1, window + 1))
    pace = sum(last14[:window]) / on / 3600 if window >= 5 and on else None
    t = day.isoformat()
    monday = day - dt.timedelta(days=day.weekday())
    this_week = [monday + dt.timedelta(days=i) for i in range(7)]
    return {"rest_today": rest(day), "week_days": [{"day": d.isoformat(), "seconds": round(totals.get(d.isoformat(), 0)), "met": d.isoformat() in met,
                                                    "rest": rest(d), "today": d == day} for d in this_week],
            "streak": streak, "start": start.isoformat() if start else None, "best": best,
            "today": round(totals.get(t, 0)), "target": round(targets.get(t, hours * 3600)), "met_today": t in met,
            "week": round(sum(s for d, s in totals.items() if d >= monday.isoformat())), "total": round(sum(totals.values())),
            "days": len(met), "pace": round(pace, 2) if pace is not None else None,
            "next": next((m for m in MILESTONES if m > streak), None), "totals": totals, "met": sorted(met)}


def celebrate(uid):
    p = profile(uid)
    s = study_stats(uid, today(), p["hours"])
    if s["met_today"] and s["streak"] in MILESTONES and once(uid, "streak", f"{s['streak']}:{s['start']}"):
        name = first_name(db.one("SELECT name FROM users WHERE id=?", uid)["name"])
        notify(uid, "streak", f"{s['streak']}-day streak complete. Keep going!", "study")
        tell_classmates(uid, "streak", f"{name} from your college completed a {s['streak']}-day study streak.")


def finish_unit(uid, tid):
    """Called when a unit check is passed. Shares units, whole subjects and whole skills once each."""
    name = first_name(db.one("SELECT name FROM users WHERE id=?", uid)["name"])
    t = TOPICS[tid]
    subj = SUBJECTS[t["subject"]]
    if once(uid, "unit", tid):
        what = t["title"] if t["subject"] in ("SK", "GX") else f"Unit {t['unit']} of {subj['name']}"
        notify(uid, "unit", f"You completed {what}.", f"topic/{tid}")
        tell_classmates(uid, "unit", f"{name} from your college completed {what}.")
    done = {r["topic"] for r in db.all("SELECT topic FROM done WHERE user_id=?", uid)}
    if t["subject"] not in ("SK", "GX") and set(subj["topics"]) <= done and once(uid, "subject", t["subject"]):
        notify(uid, "subject", f"All five units of {subj['name']} are complete.", "roadmap")
        tell_classmates(uid, "subject", f"{name} from your college completed the whole subject {subj['name']}.")
    p = profile(uid)
    if p["goal"] == "skill":
        track = GOALS["skills"][p["track"]]
        state = mastery(uid)
        if all(x in done or state[x] >= knowledge.MASTERED for x in track["topics"]) and once(uid, "skill", p["track"]):
            notify(uid, "skill", f"You completed the {track['name']} skill path.", "roadmap")
            tell_classmates(uid, "skill", f"{name} from your college completed the {track['name']} skill path.")


# ---------- pages ----------
@app.get("/")
def index():
    return render_template("index.html")


# ---------- accounts ----------
def admin_details(d, uid=0):
    """Name and login of the admin. The login can be an email or a plain ID."""
    name, login = text(d, "name", 80, True, "your name"), text(d, "email", 120, True, "your ID or email").lower()
    if not (EMAIL.match(login) or ADMIN_ID.fullmatch(login)):
        raise Fail("The ID needs 4 to 40 letters or digits with no space, or use an email")
    if db.one("SELECT 1 FROM users WHERE email=? AND id<>?", login, uid):
        raise Fail("A student account already uses this email. Choose another email, or a plain ID like myname-admin.", 409)
    return name, login


def set_admin(name, login, password):
    """Used by make_admin.py only. There is no page for this, so nobody can make an admin from the website."""
    old = db.one("SELECT id FROM users WHERE role='admin' ORDER BY must_change, id")
    name, login = admin_details({"name": name, "email": login}, old["id"] if old else 0)
    pw = generate_password_hash(check_password_rule(password))
    if old:
        db.run("UPDATE users SET name=?,email=?,pw=?,must_change=0,active=1,ver=ver+1 WHERE id=?", name, login, pw, old["id"])
        db.run("DELETE FROM codes WHERE user_id=?", old["id"])
        db.run("DELETE FROM attempts WHERE key=?", "login:" + login)
    else:
        db.run("INSERT INTO users(name,email,pw,role,created,ver) VALUES(?,?,?,'admin',?,?)", name, login, pw, now(), first_ver())
    if not db.URL:
        (db.INSTANCE / "ADMIN_LOGIN.txt").unlink(missing_ok=True)      # the password an older version made no longer works
    return login


def me_json():
    u = user_row()
    if not u:
        waiting = db.one("SELECT email FROM signups WHERE id=?", session["signup"]) if session.get("signup") else None
        return {"user": None, "verify": waiting["email"] if waiting else None, "email_ready": mailer.ready(), "demo": bool(os.environ.get("APP_DEMO"))}
    p = profile() if u["role"] == "student" else None
    if p:
        for k in ("weights", "basis", "college_key"):
            p.pop(k, None)
        p["year"] = (p["semester"] + 1) // 2 if p["semester"] else None
        p["track_name"] = GOALS["skills"][p["track"]]["name"] if p["track"] else None
    return {"user": {"id": u["id"], "key": f"{u['id']}-{u['created']}", "name": u["name"], "email": u["email"], "role": u["role"], "must_change": bool(u["must_change"])},
            "profile": p, "email_ready": mailer.ready()}


@app.get("/api/me")
def api_me():
    return jsonify(me_json())


TAKEN = "This email is already registered. Log in, or wait if the admin has not approved you yet."


@app.post("/api/signup")
def api_signup():
    d = body()
    limit("signup:" + visitor(), 200, 3600, "Too many sign-ups from here. Try again in an hour.")
    name = text(d, "name", 80, True, "your name")
    email = text(d, "email", 120, True, "email").lower()
    if not EMAIL.match(email):
        raise Fail("That email address does not look right")
    pw = check_password_rule(d.get("password"))
    if db.one("SELECT 1 FROM users WHERE email=?", email):
        raise Fail(TAKEN, 409)
    if mailer.ready():           # the account is made only after the code from the email comes back
        send_signup_code(secrets.token_hex(16), name, email, generate_password_hash(pw))
        return jsonify(verify=email)
    hit("signup:" + visitor())
    return new_student(name, email, generate_password_hash(pw))


def new_student(name, email, pw):
    """The account is kept, but nobody can log in to it before the admin approves it."""
    cur = db.new_id("INSERT INTO users(name,email,pw,created,ver,active,approved) VALUES(?,?,?,?,?,0,0)", name, email, pw, now(), first_ver())
    db.run("INSERT INTO profiles(user_id) VALUES(?)", cur)
    session.pop("signup", None)
    clear_join_notes()           # one notification for all who wait, not one for each
    n = waiting_count()
    tell_admins(f"{first_name(name)} wants to join." + (f" {n} students are waiting for you." if n > 1 else " Approve or refuse the account."), "join", "admin/students")
    return jsonify(waiting=email)


def waiting_count():
    return db.one("SELECT COUNT(*) n FROM users WHERE role='student' AND approved=0")["n"]


def clear_join_notes():
    db.run("DELETE FROM notifications WHERE kind='join' AND seen=0 AND user_id IN (SELECT id FROM users WHERE role='admin')")


def remove_student(u):
    db.run("UPDATE tickets SET about=NULL WHERE about=?", u["id"])       # the number can be used again by a new account
    db.run("DELETE FROM tickets WHERE email=?", u["email"])
    db.run("DELETE FROM signups WHERE email=?", u["email"])
    db.run("DELETE FROM users WHERE id=?", u["id"])


def send_signup_code(sid, name, email, pw):
    """Email a code and keep the new student's details aside. Only the browser that filled the form holds `sid`, so nobody else can finish it."""
    limit("codes:" + visitor(), 60, 3600, "Too many codes requested from here. Try again in an hour.")
    limit("otp:" + email, 5, 3600, "Too many codes requested for this email. Try again in an hour.")
    hit("codes:" + visitor())
    hit("otp:" + email)
    code = f"{secrets.randbelow(10**6):06d}"
    if not mailer.send(email, "Your code to create your account", f"Hi,\n\nYour code is {code}. It works for 10 minutes.\n"       # no name: anyone can type anything there
                       "If you did not try to create an account, ignore this email.", wait=True):
        raise Fail("The email could not be sent. Check the address and try again.", 502)
    t = time.time()
    db.run("DELETE FROM signups WHERE created<?", t - 86400)
    db.put("signups", id=sid, name=name, email=email, pw=pw, hash=code_hash(sid, code), expires=t + 600, tries=0, created=t)
    session["signup"] = sid


def waiting_signup():
    row = db.one("SELECT * FROM signups WHERE id=?", session.get("signup") or "")
    if not row:
        raise Fail("Please fill in the sign-up form again.", 404)
    return row


@app.post("/api/signup/verify")
def api_signup_verify():
    row = waiting_signup()
    code = text(body(), "code", 20, True, "the code").replace(" ", "")
    if row["tries"] >= 5 or row["expires"] < time.time():
        raise Fail("This code does not work any more. Send a new one.")
    # counted before the check, so many guesses at the same moment cannot slip through
    if not db.run("UPDATE signups SET tries=tries+1 WHERE id=? AND tries<5", row["id"]).rowcount:
        raise Fail("This code does not work any more. Send a new one.")
    db.get().commit()
    if not secrets.compare_digest(row["hash"], code_hash(row["id"], code)):
        raise Fail("That code is wrong. Check the newest email.")
    db.run("DELETE FROM signups WHERE email=?", row["email"])
    if db.one("SELECT 1 FROM users WHERE email=?", row["email"]):
        raise Fail(TAKEN, 409)
    return new_student(row["name"], row["email"], row["pw"])


@app.post("/api/signup/again")
def api_signup_again():
    row = waiting_signup()
    if time.time() - row["created"] < 45:
        raise Fail("A code was just sent. Wait a minute before you ask again.", 429)
    send_signup_code(row["id"], row["name"], row["email"], row["pw"])
    return jsonify(verify=row["email"])


@app.post("/api/login")
def api_login():
    d = body()
    email = text(d, "email", 120).lower()
    limit("login:" + email, 8, 600, "Too many wrong tries. Wait 10 minutes or reset your password.")
    limit("from:" + visitor(), 100, 600, "Too many wrong tries from here. Wait 10 minutes.")      # one person guessing many accounts
    u = db.one("SELECT * FROM users WHERE email=?", email)
    ok = check_password_hash(u["pw"] if u else DUMMY, str(d.get("password") or ""))
    if not (u and ok):
        hit("login:" + email)
        hit("from:" + visitor())
        raise Fail("Wrong email or password", 401)
    if not u["approved"]:
        raise Fail("The admin has not approved your account yet. Try again later with this same email and password.", 403)
    if not u["active"]:
        raise Fail("The admin has blocked this account from logging in. Ask the admin for help.", 403)
    db.run("DELETE FROM attempts WHERE key=?", "login:" + email)
    sign_in(u)
    g.pop("user", None)
    return jsonify(me_json())


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify(ok=True)


def code_hash(uid, code):
    return hashlib.sha256(f"{app.config['SECRET_KEY']}:{uid}:{code}".encode()).hexdigest()


def new_code(uid, kind, minutes):
    code = f"{secrets.randbelow(10**6):06d}" if kind == "otp" else secrets.token_hex(4).upper()
    db.put("codes", user_id=uid, kind=kind, hash=code_hash(uid, code), expires=time.time() + minutes * 60, tries=0, created=time.time())
    return code


def email_code(u, wait=False):
    return mailer.send(u["email"], "Your password reset code",
                       f"Hi {first_name(u['name'])},\n\nYour code is {new_code(u['id'], 'otp', 10)}. It works for 10 minutes.\n"
                       "If you did not ask for this, ignore this email.", wait)


@app.post("/api/password/code")
@student
def api_password_code():
    """A logged-in student who does not remember the old password gets a code on their own email."""
    email = g.user["email"]
    limit("otp:" + email, 5, 3600, "Too many codes requested. Try again in an hour or ask the admin.")
    hit("otp:" + email)
    sent = email_code(g.user, wait=True)
    if mailer.ready() and not sent:
        raise Fail("The email could not be sent. Try again, or ask the admin for a code.", 502)
    return jsonify(email=email, sent=sent)


@app.post("/api/forgot")
def api_forgot():
    email = text(body(), "email", 120, True, "email").lower()
    limit("otp:" + email, 5, 3600, "Too many codes requested. Try again in an hour or ask the admin.")
    hit("otp:" + email)
    u = db.one("SELECT * FROM users WHERE email=? AND active=1", email)
    if u:
        last = db.one("SELECT created FROM codes WHERE user_id=? AND kind='otp'", u["id"])
        if not last or time.time() - last["created"] > 45:
            email_code(u)
    return jsonify(ok=True, email_ready=mailer.ready())   # same answer whether or not the account exists


@app.post("/api/reset")
def api_reset():
    d = body()
    email = text(d, "email", 120, True, "email").lower()
    code = text(d, "code", 20, True, "the code").upper().replace(" ", "")
    pw = check_password_rule(d.get("password"))
    limit("reset:" + email, 10, 3600, "Too many wrong codes. Ask the admin for help.")
    u = db.one("SELECT * FROM users WHERE email=? AND active=1", email)
    for row in db.all("SELECT * FROM codes WHERE user_id=?", u["id"]) if u else []:
        if row["expires"] > time.time() and row["tries"] < 5 and secrets.compare_digest(row["hash"], code_hash(u["id"], code)):
            db.run("UPDATE users SET pw=?, must_change=0, ver=ver+1 WHERE id=?", generate_password_hash(pw), u["id"])
            db.run("DELETE FROM codes WHERE user_id=?", u["id"])
            db.run("DELETE FROM attempts WHERE key IN (?,?)", "login:" + email, "reset:" + email)
            sign_in(db.one("SELECT * FROM users WHERE id=?", u["id"]))
            g.pop("user", None)
            return jsonify(me_json())
    if u:
        db.run("UPDATE codes SET tries=tries+1 WHERE user_id=?", u["id"])
    hit("reset:" + email)
    raise Fail("That code is wrong or has expired", 400)


@app.post("/api/password")
@login_required
def api_password():
    d = body()
    limit(f"pw:{g.user['id']}", 8, 600, "Too many wrong tries. Wait 10 minutes.")
    if not check_password_hash(g.user["pw"], str(d.get("old") or "")):
        hit(f"pw:{g.user['id']}")
        raise Fail("Your current password is wrong")
    db.run("UPDATE users SET pw=?, must_change=0, ver=ver+1 WHERE id=?", generate_password_hash(check_password_rule(d.get("new"))), g.user["id"])
    sign_in(db.one("SELECT * FROM users WHERE id=?", g.user["id"]))
    return jsonify(ok=True)


@app.post("/api/admin/account")
@admin
def api_admin_account():
    """The admin makes this account their own: name, login email and, if they want, a new password."""
    d, u = body(), g.user
    limit(f"pw:{u['id']}", 8, 600, "Too many wrong tries. Wait 10 minutes.")
    if not check_password_hash(u["pw"], str(d.get("old") or "")):
        hit(f"pw:{u['id']}")
        raise Fail("Your current password is wrong")
    name, email = admin_details(d, u["id"])
    if u["must_change"] and not d.get("new"):
        raise Fail("Choose your own password too")
    pw = generate_password_hash(check_password_rule(d["new"])) if d.get("new") else u["pw"]
    db.run("UPDATE users SET name=?, email=?, pw=?, must_change=0, ver=ver+1 WHERE id=?", name, email, pw, u["id"])
    db.run("DELETE FROM codes WHERE user_id=?", u["id"])
    sign_in(db.one("SELECT * FROM users WHERE id=?", u["id"]))
    g.pop("user", None)
    return jsonify(me_json())


@app.delete("/api/account")
@student
def api_delete_account():
    limit(f"pw:{g.user['id']}", 8, 600, "Too many wrong tries. Wait 10 minutes.")
    if not check_password_hash(g.user["pw"], str(body().get("password") or "")):
        hit(f"pw:{g.user['id']}")
        raise Fail("Password is wrong")
    remove_student(g.user)
    session.clear()
    return jsonify(ok=True)


# ---------- profile and goal ----------
def one_of(d, key, allowed):
    return d.get(key) if isinstance(d.get(key), (str, int)) and d.get(key) in allowed else None


def listed(d, key, allowed):
    """Several choices. A single word, as older versions sent, counts as one choice."""
    v = d.get(key)
    v = [v] if isinstance(v, str) and v else v
    return list(dict.fromkeys(x for x in v if isinstance(x, (str, int)) and x in allowed)) if isinstance(v, list) else []


@app.get("/api/options")
def api_options():
    return jsonify(
        colleges=COLLEGES, branches=BRANCHES,
        subjects=[{k: s[k] for k in ("key", "code", "name", "sems", "also", "scheme")} for s in SUBJECTS.values() if s["sems"]],
        plan={k: PLAN[k] for k in ("branches", "first", "second", "later")}, show_to=SHOW_TO,
        extra={k: {"choices": v[0], "several": v[1]} for k, v in personal.EXTRA.items()},
        skills=[{"id": k, "name": v[0]} for k, v in personal.SKILLS.items()], careers=personal.CAREERS, problems=personal.PROBLEMS,
        living=personal.LIVING, sessions=personal.SESSIONS,
        tracks=[{"id": k, "name": v["name"], "blurb": v["blurb"]} for k, v in GOALS["skills"].items()],
        topics=[{"id": t["id"], "title": t["title"], "subject": SUBJECTS[t["subject"]]["name"]} for t in TOPICS.values()])


@app.post("/api/student")
@student
def api_student():
    """Who the student is: college, year, contact details, interests, privacy choices."""
    d = body()
    old = profile()
    name = text(d, "name", 80, True, "your name")
    college = match_college(text(d, "college", 160, True, "your college"))
    if not college_key(college):
        raise Fail("Please write your college name in English letters")
    sem = number(d, "semester", 1, 8, kind=int, label="Semester")
    if not sem:
        raise Fail("Choose your semester")
    branch = d.get("branch") if d.get("branch") in BRANCHES else BRANCHES[0]
    roll = re.sub(r"[\s-]", "", text(d, "roll", 30, True, "your roll number")).upper()
    if not re.fullmatch(r"[A-Z0-9/]{5,20}", roll) or not re.search(r"\d{3}", roll):
        raise Fail("Check your roll number. It is the 13-digit number on your AKTU result or admit card.")
    phone = re.sub(r"[\s-]", "", text(d, "phone", 20))
    if phone and not re.fullmatch(r"(\+91|0)?[6-9]\d{9}", phone):
        raise Fail("Enter a 10-digit mobile number, or leave it empty")
    keep = {**old, **d}           # a field that was not sent stays as it was
    interests = listed(keep, "interests", GOALS["skills"])
    backlogs = [s for s in listed(keep, "backlogs", SUBJECTS) if SUBJECTS[s]["sems"] and min(SUBJECTS[s]["sems"]) <= sem]
    papers = [s for s in listed(keep, "papers", SUBJECTS) if SUBJECTS[s]["sems"]][:14]
    skills = {k: v for k, v in (keep.get("skills") or {}).items() if k in personal.SKILLS and v in (1, 2, 3)} if isinstance(keep.get("skills"), dict) else {}
    given = keep.get("extra") if isinstance(keep.get("extra"), dict) else {}
    extra = {}
    for q, (allowed, several) in personal.EXTRA.items():
        picked = listed(given, q, allowed)
        if picked:
            extra[q] = picked if several else picked[0]
    show_to = one_of(d, "show_to", SHOW_TO) or (("college" if d["share"] else "none") if "share" in d and "show_to" not in d else old["show_to"])
    db.run("UPDATE users SET name=? WHERE id=?", name, g.user["id"])
    db.run("""UPDATE profiles SET college=?,college_key=?,branch=?,semester=?,roll=?,phone=?,grad_year=?,cgpa=?,interests=?,
              share=?,notify_class=?,notify_videos=?,gender=?,city=?,section=?,living=?,backlogs=?,skills=?,career=?,
              papers=?,extra=?,show_to=?,chat=?,notify_aktu=? WHERE user_id=?""",
           college, college_key(college), branch, sem, roll, phone,
           number(d, "grad_year", 2024, 2040, kind=int, label="Passing year"), number(d, "cgpa", 0, 10, label="CGPA"),
           json.dumps(interests), int(bool(d.get("share"))), int(bool(d.get("notify_class", True))),
           int(bool(d.get("notify_videos", True))), text(keep, "gender", 30), text(keep, "city", 60), text(keep, "section", 20),
           one_of(keep, "living", personal.LIVING), json.dumps(backlogs), json.dumps(skills), json.dumps(listed(keep, "career", personal.CAREERS)),
           json.dumps(papers), json.dumps(extra), show_to, int(bool(keep.get("chat"))), int(bool(keep.get("notify_aktu"))), g.user["id"])
    if old["college_key"] != college_key(college) and once(g.user["id"], "join", college_key(college)):
        tell_classmates(g.user["id"], "join", f"{first_name(name)} from your college ({branch}, semester {sem}) just joined.", close_only=False)
        n = db.one("SELECT COUNT(*) n FROM profiles WHERE college_key=? AND user_id<>?", college_key(college), g.user["id"])["n"]
        notify(g.user["id"], "welcome", f"Welcome! {n} student{'s' if n != 1 else ''} from your college {'are' if n != 1 else 'is'} already here."
               if n else "Welcome! You are the first student from your college here.", "friends")
    g.pop("user", None)
    return jsonify(me_json())


def read_goal(d, p):
    goal = d.get("goal")
    if goal not in ("semester", "gate", "skill"):
        raise Fail("Choose a goal")
    subjects = [s for s in d.get("subjects") or [] if s in SUBJECTS and SUBJECTS[s]["sems"]] if goal == "semester" else []
    track = d.get("track") if goal == "skill" else None
    if goal == "semester" and not subjects:
        raise Fail("Choose at least one subject")
    if goal == "skill" and track not in GOALS["skills"]:
        raise Fail("Choose a skill path")
    return goal, subjects, track


@app.post("/api/groups")
@student
def api_groups():
    d = body()
    goal, subjects, track = read_goal(d, None)
    groups = goal_groups(goal, None, subjects, track)
    skills = d.get("skills") if isinstance(d.get("skills"), dict) else {}
    hints = personal.level_hints(groups, {k: v for k, v in skills.items() if k in personal.SKILLS and v in (1, 2, 3)})
    for item in language.read_profile(text(d, "about", 1000)):
        for grp in groups:
            overlap = set(item["topics"]) & set(grp["topics"])
            if overlap and (len(overlap) >= len(grp["topics"]) / 2 or goal == "skill"):
                hints[grp["id"]] = {"level": item["level"], "phrase": item["phrase"]}
    return jsonify(groups=[{**{k: x[k] for k in ("id", "name", "code")}, "units": [TOPICS[t]["title"] for t in x["topics"]]} for x in groups], hints=hints)


@app.post("/api/goal")
@student
def api_goal():
    d = body()
    p = profile()
    if not p["college_key"]:
        raise Fail("Fill in your student details first", 409)
    goal, subjects, track = read_goal(d, p)
    exam = d.get("exam_date") or None
    if exam and exam != p["exam_date"]:
        try:
            if dt.date.fromisoformat(exam) <= today():
                raise Fail("The exam date must be in the future")
        except (ValueError, TypeError):
            raise Fail("The exam date is not valid")
    hours = number(d, "hours", 0.5, 14, 2, label="Daily hours")
    lang = d.get("language") if d.get("language") in ("hi", "en", "any") else "hi"
    fmt = json.dumps(listed(d, "format", recommender.TYPES))
    groups = goal_groups(goal, p["semester"], subjects, track)
    ratings = {x["id"]: int(d["ratings"][x["id"]]) for x in groups
               if isinstance(d.get("ratings"), dict) and d["ratings"].get(x["id"]) in (0, 1, 2, 3)}
    about = text(d, "about", 1000)
    # Start the AI's beliefs again only when an answer about knowledge changed, and keep what quizzes already told us.
    basis = json.loads(json.dumps([goal, subjects, track, ratings, about, p["skills"], p["backlogs"], p["cgpa"], p["semester"]]))
    if basis != p["basis"]:
        tested = {r["topic"] for r in db.all("SELECT DISTINCT topic FROM answers WHERE user_id=?", g.user["id"])}
        known = mastery(g.user["id"])
        state = knowledge.initial_mastery(ratings, groups, p["semester"], p["cgpa"])
        personal.apply_answers(state, p["skills"], p["backlogs"])
        for item in language.read_profile(about):
            for t in item["topics"]:
                state[t] = knowledge.SELF_RATING[item["level"]]
        state.update({t: known[t] for t in tested})
        save_mastery(g.user["id"], state)
    keep = {**p, **d}
    changed = (p["goal"], p["subjects"], p["track"]) != (goal, subjects, track)
    dates = read_exam_dates(d.get("exam_dates"), p, set(subjects_of({**p, "subjects": subjects})))
    db.run("""UPDATE profiles SET goal=?,subjects=?,track=?,exam_date=?,exam_dates=?,hours=?,language=?,format=?,ratings=?,about=?,quiz_done=?,
              basis=?,hard=?,study_days=?,best_time=?,session=?,target=?,difficulty=?,onboarded=2 WHERE user_id=?""",
           goal, json.dumps(subjects), track, exam, json.dumps(dates), hours, lang, fmt, json.dumps(ratings), about, 0 if changed else p["quiz_done"],
           json.dumps(basis), json.dumps(listed(keep, "hard", {x["id"] for x in groups})), json.dumps(sorted(listed(keep, "study_days", range(7)))),
           json.dumps(listed(keep, "best_time", personal.TIMES)), one_of(keep, "session", personal.SESSIONS) or 45, one_of(keep, "target", personal.TARGETS) or "good",
           json.dumps(listed(keep, "difficulty", personal.PROBLEMS)), g.user["id"])
    db.run("UPDATE day_target SET seconds=? WHERE user_id=? AND day=?", hours * 3600, g.user["id"], today().isoformat())
    return jsonify(me_json())


# ---------- quiz ----------
def public_question(qid, quiz_id):
    q = QUESTIONS[qid]
    opts = list(q["options"])
    random.Random(f"{quiz_id}:{qid}").shuffle(opts)
    t = TOPICS[q["topic"]]
    return {"id": qid, "text": q["text"], "options": opts, "difficulty": q["difficulty"], "topic": t["title"], "subject": SUBJECTS[t["subject"]]["name"]}


def asked_in(quiz_id):
    return [r["qid"] for r in db.all("SELECT qid FROM answers WHERE quiz_id=? ORDER BY id", quiz_id)]


@app.post("/api/quiz/start")
@student
def api_quiz_start():
    d = body()
    p = need_goal()
    tid = d.get("topic")
    if tid is not None and tid not in TOPICS:
        raise Fail("Unknown topic")
    kind = "check" if tid else "level"
    if kind == "check":
        queue = sorted(Q_BY_TOPIC[tid], key=lambda q: QUESTIONS[q]["difficulty"])
        total = len(queue)
    else:
        queue = [quiz.next_question(mastery(g.user["id"]), goal_weights(groups_of(p)), [], 99)[0]]
        total = quiz.LENGTH[p["goal"]]
        total = min(total, sum(len(Q_BY_TOPIC[t]) for t in goal_weights(groups_of(p))))
    cur = db.new_id("INSERT INTO quizzes(user_id,kind,topic,queue,current,created) VALUES(?,?,?,?,?,?)",
                 g.user["id"], kind, tid, json.dumps(queue), queue[0], now())
    return jsonify(quiz=cur, kind=kind, number=1, total=total, question=public_question(queue[0], cur))


@app.post("/api/quiz/answer")
@student
def api_quiz_answer():
    d = body()
    z = db.one("SELECT * FROM quizzes WHERE id=? AND user_id=?", d.get("quiz"), g.user["id"])
    if not z or z["finished"]:
        raise Fail("This quiz has ended. Start a new one.", 409)
    if d.get("question") != z["current"]:
        raise Fail("That question was already answered", 409)
    uid, qid = g.user["id"], z["current"]
    q = QUESTIONS[qid]
    correct = d.get("choice") == q["correct"]
    state = mastery(uid)
    if z["kind"] == "check" and not asked_in(z["id"]):    # the student just studied this unit
        state[z["topic"]] = knowledge.studied(state[z["topic"]])
    before = state[q["topic"]]
    changes = knowledge.update(state, qid, correct)
    save_mastery(uid, changes)
    gain = quiz.information_gain(before, q["difficulty"])
    db.run("INSERT INTO answers(quiz_id,user_id,qid,topic,correct,p_before,p_after,gain,ts) VALUES(?,?,?,?,?,?,?,?,?)",
           z["id"], uid, qid, q["topic"], int(correct), before, changes[q["topic"]], gain, now())
    state.update(changes)
    out = {"correct": correct, "answer": q["correct"], "before": round(before, 3), "after": round(changes[q["topic"]], 3)}
    asked = asked_in(z["id"])
    if z["kind"] == "check":
        rest = [x for x in json.loads(z["queue"]) if x not in asked]
        nxt = rest[0] if rest else None
        total = len(json.loads(z["queue"]))
    else:
        p = profile()
        weights = goal_weights(groups_of(p))
        total = min(quiz.LENGTH[p["goal"]], sum(len(Q_BY_TOPIC[t]) for t in weights))
        nxt, _ = quiz.next_question(state, weights, asked, total)
    if nxt:
        db.run("UPDATE quizzes SET current=? WHERE id=?", nxt, z["id"])
        return jsonify(**out, number=len(asked) + 1, total=total, question=public_question(nxt, z["id"]))
    db.run("UPDATE quizzes SET finished=?, current=NULL WHERE id=?", now(), z["id"])
    result = finish_quiz(z, state, asked)
    return jsonify(**out, finished=True, result=result)


def finish_quiz(z, state, asked):
    uid = g.user["id"]
    rows = db.all("SELECT * FROM answers WHERE quiz_id=? ORDER BY id", z["id"])
    score = sum(r["correct"] for r in rows)
    if z["kind"] == "level":
        db.run("UPDATE profiles SET quiz_done=1 WHERE user_id=?", uid)
        return {"kind": "level", "score": score, "total": len(rows)}
    tid = z["topic"]
    passed = score / len(rows) >= 0.66
    d = today()
    if passed:
        old = db.one("SELECT stage FROM done WHERE user_id=? AND topic=?", uid, tid)
        stage = old["stage"] + 1 if old else 0
        gaps_ = personal.REVIEW_DAYS["forget" if "forget" in profile()["difficulty"] else "normal"]
        review = d + dt.timedelta(days=gaps_[min(stage, len(gaps_) - 1)])
        db.put("done", user_id=uid, topic=tid, done_on=d.isoformat(), stage=stage, review_on=review.isoformat())
        finish_unit(uid, tid)
        return {"kind": "check", "passed": True, "topic": tid, "score": score, "total": len(rows), "review_on": review.isoformat(),
                "mastery": round(state[tid], 3)}
    db.run("DELETE FROM done WHERE user_id=? AND topic=?", uid, tid)
    return {"kind": "check", "passed": False, "topic": tid, "score": score, "total": len(rows), "mastery": round(state[tid], 3)}


# ---------- roadmap, topics, resources ----------
def make_plan(p, uid, day):
    stats = study_stats(uid, day, p["hours"])
    pace = p["hours"]
    if stats["pace"] is not None and stats["pace"] < p["hours"] * 0.8:
        pace = max(0.5, round((stats["pace"] + p["hours"]) / 2, 2))   # meet halfway between plan and reality
    done = [r["topic"] for r in db.all("SELECT topic FROM done WHERE user_id=?", uid)]
    exam = dt.date.fromisoformat(p["exam_date"]) if p["exam_date"] else None
    groups, exams = coming_groups(p, day), exams_of(p) if p["goal"] == "semester" else {}
    plan = planner.build(mastery(uid), personal.weights(goal_weights(groups), groups, p), done, pace, day, exam, p["study_days"], personal.bar(p), exams)
    said = personal.said(groups, p)
    for i in plan["items"]:
        if i["topic"] in said:
            i["why"], i["said"] = f"{said[i['topic']]} {i['why']}", True
    plan.update(hours_per_day=p["hours"], pace=pace, adjusted=pace != p["hours"], exam_date=p["exam_date"],
                exams=[{"key": k, "name": SUBJECTS[k]["name"], "date": d.isoformat(), "days": (d - day).days} for k, d in sorted(exams.items(), key=lambda x: x[1])
                       if d >= day and k in p["subjects"]],
                over=p["goal"] == "semester" and not groups)
    return plan, stats


def due_reviews(uid, day):
    return [{"topic": r["topic"], "title": TOPICS[r["topic"]]["title"], "review_on": r["review_on"]}
            for r in db.all("SELECT * FROM done WHERE user_id=? AND review_on<=? ORDER BY review_on", uid, day.isoformat()) if r["topic"] in TOPICS]


def gaps(p, state):
    out = []
    for grp in groups_of(p):
        m = sum(state[t] for t in grp["topics"]) / len(grp["topics"])
        out.append({"id": grp["id"], "name": grp["name"], "code": grp["code"], "mastery": round(m, 3),
                    "topics": [{"id": t, "title": TOPICS[t]["title"], "mastery": round(state[t], 3)} for t in grp["topics"]]})
    return out


@app.get("/api/dashboard")
@student
def api_dashboard():
    p, uid, day = need_goal(), g.user["id"], today()
    plan, stats = make_plan(p, uid, day)
    state = mastery(uid)
    weights = goal_weights(coming_groups(p, day) or groups_of(p))
    ready = sum(w * state[t] for t, w in weights.items())
    reviews = due_reviews(uid, day)
    if reviews and once(uid, "revise", day.isoformat()):
        notify(uid, "revision", f"Revision due today: {reviews[0]['title']}" + (f" and {len(reviews) - 1} more" if len(reviews) > 1 else ""), f"topic/{reviews[0]['topic']}")
    stats.pop("totals"), stats.pop("met")
    nxt = plan["items"][0] if plan["items"] else None
    res = resources_for(nxt["topic"], p, state)[:3] if nxt else []
    return jsonify(plan={k: v for k, v in plan.items() if k not in ("items", "known")}, next=nxt, upcoming=plan["items"][1:4],
                   resources=res, readiness=round(ready, 3), gaps=gaps(p, state), stats=stats, reviews=reviews, subjects=subject_rows(p, state, day),
                   watching=continue_list(uid)[:3], new_videos=new_videos(p)[:4], quiz_done=bool(p["quiz_done"]),
                   sessions={"minutes": p["session"], "count": max(1, round(p["hours"] * 60 / p["session"]))}, career=personal.career_step(p, state),
                   onboarded=(p["onboarded"] or 0) >= 2, papers_chosen=bool(p["papers"]), tip=personal.tip_of_the_day(p, day),
                   timer=timer_json(), classmates=classmates(p)["count"])


@app.get("/api/roadmap")
@student
def api_roadmap():
    p, uid = need_goal(), g.user["id"]
    plan, _ = make_plan(p, uid, today())
    done = [{"topic": r["topic"], "title": TOPICS[r["topic"]]["title"], "done_on": r["done_on"], "review_on": r["review_on"]}
            for r in db.all("SELECT * FROM done WHERE user_id=? ORDER BY done_on", uid) if r["topic"] in TOPICS]
    skip = {d["topic"] for d in done}
    plan["known"] = [{"topic": t, "title": TOPICS[t]["title"]} for t in plan["known"] if t not in skip]
    return jsonify(plan=plan, done=done)


def extra_resources(tid=None):
    sql = "SELECT * FROM videos" + (" WHERE topic=?" if tid else "") + " ORDER BY published DESC LIMIT 60"
    return [{"id": "v-" + v["id"], "title": v["title"], "provider": v["channel"], "url": "https://www.youtube.com/watch?v=" + v["id"],
             "type": "video", "lang": v["lang"], "level": 1, "tags": "", "new": True, "topic": v["topic"], "published": v["published"]}
            for v in db.all(sql, *([tid] if tid else []))]


def votes():
    out = {}
    for r in db.all("SELECT resource, SUM(CASE WHEN value>0 THEN 1 ELSE 0 END) a, SUM(CASE WHEN value<0 THEN 1 ELSE 0 END) b FROM feedback GROUP BY resource"):
        out[r["resource"]] = (r["a"], r["b"])
    return out


def resources_for(tid, p, state):
    mine = {r["resource"]: r["value"] for r in db.all("SELECT resource,value FROM feedback WHERE user_id=?", p["user_id"])}
    items = recommender.recommend(tid, p, state[tid], p["weights"], votes(), mine, extra_resources(tid)[:3])
    seen = {r["resource"]: r for r in db.all("SELECT * FROM watch WHERE user_id=?", p["user_id"])}
    for r in items:
        w = seen.get(r["id"])
        r["resume"] = {"position": w["position"], "duration": w["duration"], "index": w["idx"], "title": w["title"]} if w else None
    return items


@app.get("/api/topic/<tid>")
@student
def api_topic(tid):
    p = need_goal()
    if tid not in TOPICS:
        raise Fail("Unknown topic", 404)
    t, state = TOPICS[tid], mastery(g.user["id"])
    done = db.one("SELECT * FROM done WHERE user_id=? AND topic=?", g.user["id"], tid)
    subj = SUBJECTS[t["subject"]]
    return jsonify(topic={"id": tid, "title": t["title"], "unit": t["unit"], "subject": subj["name"], "code": subj["code"],
                          "keywords": t["keywords"], "hours": t["hours"], "mastery": round(state[tid], 3),
                          "prereqs": [{"id": x, "title": TOPICS[x]["title"], "mastery": round(state[x], 3)} for x in t["prereqs"]],
                          "done": dict(done) if done else None},
                   resources=resources_for(tid, p, state), library_count=library.count(tid), asked=pyq.of_unit(t["subject"], t["unit"]))


def subject_rows(p, state, day):
    """The student's subjects for the lists: nearest exam first, then those without a date, then the ones that are over."""
    done = {r["topic"] for r in db.all("SELECT topic FROM done WHERE user_id=?", p["user_id"])}
    dates, rows = exams_of(p), []
    for k in subjects_of(p):
        units = SUBJECTS[k]["topics"]
        rows.append({"key": k, "name": SUBJECTS[k]["name"], "code": paper_code(k, p["branch"], p["semester"], p["grad_year"]), "back": k in (p["backlogs"] or []),
                     "date": dates[k].isoformat() if k in dates else "", "days": (dates[k] - day).days if k in dates else None, "asked": k in p["exam_dates"],
                     "in_plan": p["goal"] == "semester" and k in p["subjects"], "units": len(units), "done": sum(t in done for t in units),
                     "mastery": round(sum(state[t] for t in units) / len(units), 3)})
    return sorted(rows, key=lambda r: (1, 0) if r["days"] is None else (2, -r["days"]) if r["days"] < 0 else (0, r["days"]))


@app.get("/api/subjects")
@student
def api_subjects():
    p = need_goal()
    return jsonify(subjects=subject_rows(p, mastery(g.user["id"]), today()), goal=p["goal"])


@app.post("/api/subjects")
@student
def api_subject_dates():
    """Save the exam dates. The roadmap is made from them each time it is opened, so it follows at once."""
    p = need_goal()
    dates = read_exam_dates(body().get("dates"), p, set(subjects_of(p)))
    db.run("UPDATE profiles SET exam_dates=? WHERE user_id=?", json.dumps(dates), g.user["id"])
    return api_subjects()


@app.get("/api/subject/<key>")
@student
def api_subject(key):
    """One subject to study on its own: units, videos and what old papers ask."""
    p = need_goal()
    if key not in SUBJECTS or not SUBJECTS[key]["sems"]:
        raise Fail("Unknown subject", 404)
    s, state, day = SUBJECTS[key], mastery(g.user["id"]), today()
    done = {r["topic"] for r in db.all("SELECT topic FROM done WHERE user_id=?", g.user["id"])}
    units = [{"id": t, "n": TOPICS[t]["unit"], "title": TOPICS[t]["title"], "keywords": TOPICS[t]["keywords"], "hours": TOPICS[t]["hours"],
              "mastery": round(state[t], 3), "done": t in done, "videos": library.count(t)} for t in s["topics"]]
    nxt = next((u["id"] for u in units if not u["done"] and u["mastery"] < personal.bar(p)), None)
    old = pyq.subject(key)
    top = [{"title": r["title"], "unit": r["unit"], "papers": r["papers"], "ask": [q["text"] for q in r["ask"][:2]]} for r in old["ranking"][:5]] if old else []
    row = next((r for r in subject_rows(p, state, day) if r["key"] == key), None)
    return jsonify(key=key, name=s["name"], code=paper_code(key, p["branch"], p["semester"], p["grad_year"]), pdf=syllabus_link(key, p["branch"], p["semester"], p["grad_year"]),
                   mine=row, units=units, next=nxt, resources=resources_for(nxt or units[0]["id"], p, state)[:3],
                   papers=len(old["papers"]) if old else 0, old=SUBJECTS[old["of"]]["name"] if old and old["borrowed"] else None, top=top)


def unit_id(key, unit):
    tid = f"{key}.{unit}"
    return tid if tid in TOPICS else None


@app.get("/api/papers")
@student
def api_papers():
    """Every subject with the number of real old papers behind it. The student's own subjects are named first."""
    p = profile()
    out = {}
    for k, s in SUBJECTS.items():
        if not s["sems"]:
            continue
        d = pyq.subject(k)
        out[k] = {"name": s["name"], "code": s["code"], "sems": s["sems"], "also": s["also"], "papers": len(d["papers"]) if d else 0,
                  "borrowed": d["borrowed"] if d else False, "from": pyq.session(d["years"][-1]) if d else None, "to": pyq.session(d["years"][0]) if d else None,
                  "top": [r["title"] for r in d["ranking"][:2]] if d else []}
    return jsonify(subjects=out, now=p["papers"] or [], backs=p["backlogs"] or [], total=pyq.RAW["papers"], questions=pyq.RAW["questions"], test=pyq.backtest())


@app.get("/api/papers/<key>")
@student
def api_paper(key):
    if key not in SUBJECTS or not SUBJECTS[key]["sems"]:
        raise Fail("Unknown subject", 404)
    d, state, s = pyq.subject(key), mastery(g.user["id"]), SUBJECTS[key]
    if not d:
        return jsonify(key=key, name=s["name"], code=s["code"], papers=[], ranking=[], site=pyq.SITE)
    ranking = [{**r, "chance": round(r["chance"], 3), "marks": round(r["marks"], 1), "sessions": [pyq.session(x) for x in r["sessions"]],
                "ask": [{"text": q["text"], "papers": q["papers"], "marks": q["marks"], "sessions": [pyq.session(x) for x in q["sessions"]]} for q in r["ask"]],
                "study": unit_id(d["of"], r["unit"]), "mastery": round(state[unit_id(d["of"], r["unit"])], 3) if unit_id(d["of"], r["unit"]) else None} for r in d["ranking"]]
    return jsonify(key=key, name=s["name"], code=s["code"], old=SUBJECTS[d["of"]]["name"] if d["borrowed"] else None, ranking=ranking, papers=d["papers"],
                   questions=d["questions"], sessions=[pyq.session(y) for y in range(max(pyq.LAST, d["years"][0]), pyq.FIRST - 1, -1)], site=pyq.SITE, test=pyq.backtest())


@app.get("/api/library")
@student
def api_library():
    a = request.args
    page = int(a["page"]) if a.get("page", "").isdigit() and len(a["page"]) < 5 else 0
    total, hits = library.search(a.get("q", "")[:80], a.get("channel", ""), a.get("subject", ""), a.get("topic", ""), page)
    tid = a.get("topic", "")
    return jsonify(total=total, page=page, more=total > (page + 1) * 30, channels=library.CHANNELS, subjects=library.subjects(),
                   topic={"id": tid, "title": TOPICS[tid]["title"]} if tid in TOPICS else None,
                   videos=[{k: v[k] for k in ("id", "title", "provider", "playlist", "minutes", "topic")} for v in hits])


@app.post("/api/feedback")
@student
def api_feedback():
    d, p = body(), need_goal()
    tid, rid, value = d.get("topic"), d.get("resource"), d.get("value")
    if tid not in TOPICS or value not in (1, -1, 0):
        raise Fail("Bad feedback")
    r, match = recommender.find(rid, tid, extra_resources())
    if not r:
        raise Fail("Unknown resource", 404)
    uid = g.user["id"]
    old = db.one("SELECT value FROM feedback WHERE user_id=? AND resource=?", uid, rid)
    if value == 0:
        db.run("DELETE FROM feedback WHERE user_id=? AND resource=?", uid, rid)
    else:
        db.put("feedback", user_id=uid, resource=rid, topic=tid, value=value, ts=now())
        if not old or old["value"] != value:
            state = mastery(uid)
            w = recommender.learn(p["weights"], r, match, p, state[tid], value, votes().get(rid, (0, 0)))
            db.run("UPDATE profiles SET weights=? WHERE user_id=?", json.dumps(w), uid)
            p["weights"] = w
    return jsonify(resources=resources_for(tid, p, mastery(uid)))


# ---------- video player ----------
def continue_list(uid):
    out = []
    for w in db.all("SELECT * FROM watch WHERE user_id=? ORDER BY updated DESC LIMIT 12", uid):
        r, _ = recommender.find(w["resource"], None, extra_resources())
        if not r or (w["duration"] and w["position"] > w["duration"] - 20 and not recommender.embed_of(r["url"]).get("list")):
            continue
        out.append({"id": r["id"], "title": r["title"], "provider": r["provider"], "topic": w["topic"], "video_title": w["title"],
                    "embed": recommender.embed_of(r["url"]), "url": r["url"], "video": w["video"], "thumb": w["video"] or recommender.thumb(r),
                    "resume": {"position": w["position"], "duration": w["duration"], "index": w["idx"], "title": w["title"]}})
    return out


@app.get("/api/watch/<rid>")
@student
def api_watch_get(rid):
    r, _ = recommender.find(rid, None, extra_resources())
    embed = recommender.embed_of(r["url"]) if r else None
    if not embed:
        raise Fail("This video cannot play here", 404)
    w = db.one("SELECT * FROM watch WHERE user_id=? AND resource=?", g.user["id"], rid)
    return jsonify(resource={k: r[k] for k in ("id", "title", "provider", "url", "lang")}, embed=embed,
                   resume={"position": w["position"], "index": w["idx"], "video": w["video"], "rate": w["rate"]} if w else None)


@app.post("/api/watch")
@student
def api_watch():
    d, p = body(), need_goal()
    rid, tid = d.get("resource"), d.get("topic")
    r, _ = recommender.find(rid, None, extra_resources())
    if not r or not recommender.embed_of(r["url"]):
        raise Fail("Unknown video", 404)
    tid = tid if tid in TOPICS else None
    pos, dur = number(d, "position", 0, 1e6, 0), number(d, "duration", 0, 1e6, 0)
    played, rate = number(d, "played", 0, 3600, 0), number(d, "rate", 0.25, 2, 1)
    if not all(math.isfinite(x) for x in (pos, dur, played, rate)):
        raise Fail("Bad number")
    uid, t = g.user["id"], time.time()
    old = db.one("SELECT MAX(updated) u FROM watch WHERE user_id=?", uid)["u"]
    # time counts only if that much real time has passed since the last save
    played = min(played, 60, (t - old + 3) if old else 30)
    db.put("watch", user_id=uid, resource=rid, topic=tid, video=text(d, "video", 20), idx=number(d, "index", 0, 5000, 0, int),
           position=pos, duration=dur, title=text(d, "title", 300), rate=rate, updated=t)
    if played >= 1 and not g.user["timer_start"]:     # a running timer already counts this time
        add_study(uid, today(), played, tid, "video", p["hours"])
    s = study_stats(uid, today(), p["hours"])
    return jsonify(today=s["today"], target=s["target"], streak=s["streak"], met=s["met_today"])


def new_videos(p):
    wanted = interest_topics(p)
    return [{**{k: v[k] for k in ("id", "title", "provider", "topic", "published")}, "topic_title": TOPICS[v["topic"]]["title"]}
            for v in extra_resources() if v["topic"] in wanted and p["language"] in (v["lang"], "any")]


# ---------- study log ----------
def timer_json():
    u = db.one("SELECT timer_start,timer_topic FROM users WHERE id=?", g.user["id"])
    return {"elapsed": round(time.time() - u["timer_start"]), "topic": u["timer_topic"]} if u["timer_start"] else None


@app.get("/api/study")
@student
def api_study():
    p, uid, day = need_goal(), g.user["id"], today()
    s = study_stats(uid, day, p["hours"])
    totals, met = s.pop("totals"), set(s.pop("met"))
    start = day - dt.timedelta(days=day.weekday() + 7 * 15)
    days = [(start + dt.timedelta(days=i)).isoformat() for i in range((day - start).days + 1)]
    entries = [{**dict(r), "title": TOPICS[r["topic"]]["title"] if r["topic"] in TOPICS else None}
               for r in db.all("SELECT id,day,seconds,topic,source FROM study WHERE user_id=? ORDER BY day DESC,id DESC LIMIT 15", uid)]
    return jsonify(stats=s, days=[{"day": d, "seconds": round(totals.get(d, 0)), "met": d in met} for d in days],
                   entries=entries, timer=timer_json(), hours=p["hours"], milestones=MILESTONES)


@app.post("/api/study")
@student
def api_study_add():
    d, p = body(), need_goal()
    minutes = number(d, "minutes", 1, 960, label="Minutes")
    if not minutes:
        raise Fail("Write how many minutes you studied")
    day = today()
    if d.get("yesterday"):
        day -= dt.timedelta(days=1)
    used = db.one("SELECT COALESCE(SUM(seconds),0) s FROM study WHERE user_id=? AND day=?", g.user["id"], day.isoformat())["s"]
    if used + minutes * 60 > 18 * 3600:
        raise Fail("That is more than 18 hours in one day. Please check the minutes.")
    add_study(g.user["id"], day, minutes * 60, d.get("topic") if d.get("topic") in TOPICS else None, "manual", p["hours"])
    return api_study()


@app.delete("/api/study/<int:sid>")
@student
def api_study_delete(sid):
    db.run("DELETE FROM study WHERE id=? AND user_id=?", sid, g.user["id"])
    return api_study()


@app.post("/api/timer")
@student
def api_timer():
    d, p, uid = body(), need_goal(), g.user["id"]
    if d.get("action") == "start":
        if not g.user["timer_start"]:
            db.run("UPDATE users SET timer_start=?,timer_topic=? WHERE id=?", time.time(), d.get("topic") if d.get("topic") in TOPICS else None, uid)
        return jsonify(timer=timer_json())
    if not g.user["timer_start"]:
        raise Fail("The timer is not running", 409)
    raw = time.time() - g.user["timer_start"]
    seconds = min(raw, 4 * 3600)
    db.run("UPDATE users SET timer_start=NULL,timer_topic=NULL WHERE id=?", uid)
    if d.get("action") == "stop" and seconds >= 30:
        add_study(uid, today(), seconds, g.user["timer_topic"], "timer", p["hours"])
    return jsonify(timer=None, saved=round(seconds) if seconds >= 30 and d.get("action") == "stop" else 0, capped=raw > seconds)


# ---------- classmates and notifications ----------
def classmates(p):
    rows = db.all("""SELECT u.id,u.name,p.semester,p.branch,p.section,p.goal,p.track,p.hours,p.share,p.show_to,p.college_key,p.chat FROM profiles p
                     JOIN users u ON u.id=p.user_id WHERE p.college_key=? AND p.user_id<>? AND u.active=1 AND u.role='student' ORDER BY u.id DESC""", p["college_key"], p["user_id"])
    blocked = blocked_with(p["user_id"])
    return {"count": len(rows), "rows": [r for r in rows if r["id"] not in blocked and shows_to(r, p)]}


def goal_name(r):
    return {"semester": "Semester exam", "gate": "GATE", None: "Setting up"}.get(r["goal"]) or GOALS["skills"][r["track"]]["name"]


@app.get("/api/friends")
@student
def api_friends():
    p, day = need_goal(), today()
    c = classmates(p)
    people = []
    for r in c["rows"][:50]:
        s = study_stats(r["id"], day, r["hours"] or 2)
        units = db.one("SELECT COUNT(*) n FROM done WHERE user_id=?", r["id"])["n"]
        people.append({"id": r["id"], "name": first_name(r["name"]), "semester": r["semester"], "branch": r["branch"], "section": r["section"],
                       "goal": goal_name(r), "streak": s["streak"], "units": units, "chat": bool(r["chat"] and p["chat"]) and shows_to(p, r)})
    people.sort(key=lambda x: (-x["streak"], -x["units"], x["name"]))
    me = study_stats(g.user["id"], day, p["hours"])
    return jsonify(college=p["college"], count=c["count"], people=people, me={"streak": me["streak"], "share": p["show_to"] != "none", "show_to": SHOW_TO[p["show_to"]]})


@app.get("/api/person/<int:uid>")
@student
def api_person(uid):
    """What a classmate sees. Phone, email, roll number, marks and back papers are never part of this."""
    p, day = need_goal(), today()
    r = next((x for x in classmates(p)["rows"] if x["id"] == uid), None)
    if not r:
        raise Fail("This profile is private", 404)
    o, s = profile(uid), study_stats(uid, day, r["hours"] or 2)
    done = [x["topic"] for x in db.all("SELECT topic FROM done WHERE user_id=? ORDER BY done_on DESC LIMIT 12", uid) if x["topic"] in TOPICS]
    return jsonify(id=uid, name=first_name(r["name"]), branch=r["branch"], semester=r["semester"], section=r["section"], goal=goal_name(r), streak=s["streak"], best=s["best"],
                   skills=[personal.SKILLS[k][0] for k in o["skills"] or {} if k in personal.SKILLS],
                   interests=[GOALS["skills"][k]["name"] for k in o["interests"] or [] if k in GOALS["skills"]],
                   done=[f"{SUBJECTS[TOPICS[t]['subject']]['name'].split(' (')[0]}: {TOPICS[t]['title']}" for t in done], chat=chat_problem(p, uid) is None)


# ---------- chat between students ----------
def chat_problem(p, uid):
    """Why these two cannot write to each other, or None. Both must show their profile to each other."""
    o = db.one("SELECT p.*,u.active FROM profiles p JOIN users u ON u.id=p.user_id WHERE p.user_id=? AND u.role='student'", uid)
    if not o or uid == p["user_id"]:
        return "This student is not here any more."
    if db.one("SELECT 1 FROM blocks WHERE user_id=? AND other=?", p["user_id"], uid):
        return "You blocked this student. Unblock them to write."
    if not p["chat"]:
        return "Your chat is off. Turn it on under Privacy."
    if not shows_to(p, o):
        return "Show your profile to this student first. You can change it under Privacy."
    if not o["active"] or not o["chat"] or not shows_to(o, p) or db.one("SELECT 1 FROM blocks WHERE user_id=? AND other=?", uid, p["user_id"]):
        return "This student is not taking messages now."
    return None


@app.get("/api/chat")
@student
def api_chats():
    me = g.user["id"]
    rows = db.all("""SELECT CASE WHEN sender=? THEN receiver ELSE sender END other, MAX(id) last, SUM(CASE WHEN receiver=? AND seen=0 THEN 1 ELSE 0 END) unread
                     FROM dm WHERE sender=? OR receiver=? GROUP BY other ORDER BY last DESC LIMIT 60""", me, me, me, me)
    mine = {r["other"] for r in db.all("SELECT other FROM blocks WHERE user_id=?", me)}
    out = []
    for r in rows:
        m, u = db.one("SELECT * FROM dm WHERE id=?", r["last"]), db.one("SELECT u.name,p.branch,p.semester FROM users u JOIN profiles p ON p.user_id=u.id WHERE u.id=?", r["other"])
        out.append({"id": r["other"], "name": first_name(u["name"]), "branch": u["branch"], "semester": u["semester"], "last": m["body"][:80],
                    "mine": m["sender"] == me, "ts": m["ts"], "unread": 0 if r["other"] in mine else r["unread"], "blocked": r["other"] in mine})
    return jsonify(chats=out)


@app.get("/api/chat/<int:uid>")
@student
def api_chat(uid):
    p, me, after = need_goal(), g.user["id"], request.args.get("after", 0, int)
    u = db.one("SELECT u.name,p.branch,p.semester FROM users u JOIN profiles p ON p.user_id=u.id WHERE u.id=?", uid)
    problem = chat_problem(p, uid)
    known = db.one("SELECT 1 FROM dm WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?)", me, uid, uid, me)
    if not u or (problem and not known):
        raise Fail(problem or "This student is not here any more.", 404)
    rows = db.all("""SELECT * FROM (SELECT id,sender,body,ts FROM dm WHERE ((sender=? AND receiver=?) OR (sender=? AND receiver=?)) AND id>?
                     ORDER BY id DESC LIMIT 100) x ORDER BY id""", me, uid, uid, me, after)
    if db.run("UPDATE dm SET seen=1 WHERE receiver=? AND sender=? AND seen=0", me, uid).rowcount:
        db.run("UPDATE notifications SET seen=1 WHERE user_id=? AND kind='chat' AND link=?", me, f"chat/{uid}")
    return jsonify(person={"id": uid, "name": first_name(u["name"]), "branch": u["branch"], "semester": u["semester"]}, problem=problem,
                   blocked=bool(db.one("SELECT 1 FROM blocks WHERE user_id=? AND other=?", me, uid)),
                   messages=[{"id": r["id"], "mine": r["sender"] == me, "body": r["body"], "ts": r["ts"]} for r in rows])


@app.post("/api/chat/<int:uid>")
@student
def api_chat_send(uid):
    p, me = need_goal(), g.user["id"]
    said = text(body(), "text", 1000, True, "a message")
    problem = chat_problem(p, uid)
    if problem:
        raise Fail(problem, 403)
    limit(f"dm:{me}", 20, 60, "Slow down a little. Try again in a minute.")
    if not db.one("SELECT 1 FROM dm WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?)", me, uid, uid, me):
        limit(f"dmnew:{me}", 15, 86400, "You wrote to many new people today. Try again tomorrow.")
        hit(f"dmnew:{me}")
    hit(f"dm:{me}")
    mid = db.new_id("INSERT INTO dm(sender,receiver,body,ts) VALUES(?,?,?,?)", me, uid, said, now())
    if not db.one("SELECT 1 FROM notifications WHERE user_id=? AND kind='chat' AND link=? AND seen=0", uid, f"chat/{me}"):
        notify(uid, "chat", f"{first_name(g.user['name'])} sent you a message.", f"chat/{me}")      # one popup until it is read
    return jsonify(message={"id": mid, "mine": True, "body": said, "ts": now()})


@app.post("/api/chat/<int:uid>/block")
@student
def api_chat_block(uid):
    if uid == g.user["id"] or not db.one("SELECT 1 FROM users WHERE id=? AND role='student'", uid):
        raise Fail("Student not found", 404)
    if body().get("on"):
        db.run("INSERT INTO blocks VALUES(?,?) ON CONFLICT DO NOTHING", g.user["id"], uid)
        db.run("UPDATE dm SET seen=1 WHERE receiver=? AND sender=?", g.user["id"], uid)
    else:
        db.run("DELETE FROM blocks WHERE user_id=? AND other=?", g.user["id"], uid)
    return jsonify(ok=True)


@app.post("/api/chat/<int:uid>/report")
@student
def api_chat_report(uid):
    """Send the last messages of this chat to the admin and block the student."""
    me, why = g.user["id"], text(body(), "reason", 500, True, "what happened")
    limit(f"ticket:{me}", 10, 3600, "Too many messages. Try again in an hour.")
    hit(f"ticket:{me}")
    u = db.one("SELECT name FROM users WHERE id=? AND role='student'", uid)
    rows = db.all("SELECT sender,body FROM dm WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?) ORDER BY id DESC LIMIT 10", me, uid, uid, me)
    if not u or not rows:
        raise Fail("There is no chat to report", 404)
    talk = "\n".join(f"{'Me' if r['sender'] == me else first_name(u['name'])}: {r['body'][:140]}" for r in reversed(rows))
    tid = db.new_id("INSERT INTO tickets(user_id,email,kind,subject,created,about) VALUES(?,?,?,?,?,?)", me, g.user["email"], "report",
                 f"Report about {first_name(u['name'])}", now(), uid)
    db.run("INSERT INTO messages(ticket_id,sender,body,ts) VALUES(?,?,?,?)", tid, "student", f"{why}\n\nLast messages:\n{talk}", now())
    db.run("INSERT INTO blocks VALUES(?,?) ON CONFLICT DO NOTHING", me, uid)
    tell_admins(f"{first_name(g.user['name'])} reported a chat.")
    return jsonify(ok=True)


# ---------- syllabus and circulars ----------
@app.get("/api/syllabus")
@student
def api_syllabus():
    p, state = need_goal(), mastery(g.user["id"])
    who = (p["branch"], p["semester"], p["grad_year"])
    done = {r["topic"] for r in db.all("SELECT topic FROM done WHERE user_id=?", g.user["id"])}
    sems = [{"n": n, "groups": [{"name": x["name"], "papers": [k for _, k in x["papers"]]} for x in papers_for(p["branch"], n, p["grad_year"])]} for n in range(1, 9)]
    core = [k for x in sems[p["semester"] - 1]["groups"] if x["name"] == "Core papers" for k in x["papers"]]
    out = {}
    for s in SUBJECTS.values():
        if s["sems"]:
            out[s["key"]] = {"name": s["name"], "code": paper_code(s["key"], *who), "codes": s["code"], "also": s["also"], "sems": s["sems"], "pdf": syllabus_link(s["key"], *who),
                             "units": [{"id": t, "n": TOPICS[t]["unit"], "title": TOPICS[t]["title"], "keywords": TOPICS[t]["keywords"], "hours": TOPICS[t]["hours"],
                                        "mastery": round(state[t], 3), "done": t in done} for t in s["topics"]]}
    unsure = next((b["unsure"] for b in PLAN["branches"] if b["name"] == p["branch"]), [])
    return jsonify(branch=p["branch"], semester=p["semester"], now=p["papers"] or core, chosen=bool(p["papers"]), backs=p["backlogs"] or [], sems=sems, subjects=out,
                   unsure=unsure, index=PLAN["pdf"]["index"])


def save_circulars(rows):
    """Keep the newest list and tell students about new exam, result and form circulars. Nothing is sent on the first check."""
    if not rows:
        return 0
    with app.test_request_context():
        first = not db.one("SELECT 1 FROM facts WHERE key='circulars'")
        old = {r["url"] for r in db.all("SELECT url FROM circulars")}
        db.run("DELETE FROM circulars")
        for i, r in enumerate(rows):
            db.run("INSERT INTO circulars VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING", r["url"], r["title"], r["office"], r["day"], i)
        db.put("facts", key="circulars", value=now())
        recent = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=4)).isoformat()
        fresh = [] if first else [r for r in rows if r["url"] not in old and r["day"] >= recent and circulars.URGENT.search(r["title"])][:2]
        if fresh:
            for u in db.all("SELECT p.user_id FROM profiles p JOIN users u ON u.id=p.user_id WHERE p.notify_aktu=1 AND u.active=1 AND u.role='student' AND p.goal IS NOT NULL"):
                for r in fresh:
                    notify(u["user_id"], "aktu", f"AKTU: {r['title'][:160]}", "circulars")
        return len(fresh)


@app.get("/api/circulars")
@student
def api_circulars():
    checked = db.one("SELECT value FROM facts WHERE key='circulars'")
    if checked:
        rows, when, live = [dict(r) for r in db.all("SELECT title,office,day,url FROM circulars ORDER BY place")], checked["value"], True
    else:
        rows, when, live = circulars.bundled()["rows"], circulars.bundled()["checked"], False
    for r in rows:
        r["important"] = bool(circulars.URGENT.search(r["title"]))
    return jsonify(rows=rows, checked=when, live=live, links=circulars.LINKS, page=circulars.PAGE)


@app.post("/api/circulars")
@student
def api_circulars_refresh():
    """Check AKTU now. One check a minute is enough for everyone together."""
    t = time.time()
    if not db.one("SELECT 1 FROM attempts WHERE key='circulars' AND ts>?", t - 60):
        hit("circulars")
        rows = circulars.fetch()
        if not rows:
            raise Fail("AKTU's website did not answer. The last saved list is shown.", 502)
        save_circulars(rows)
    return api_circulars()


@app.get("/api/notifications")
@login_required
def api_notifications():
    after = request.args.get("after", 0, int)
    p, day = profile() if g.user["role"] == "student" else None, today()
    hour = request.headers.get("X-Hour", "")
    slot = personal.reminder_due(p, day, int(hour)) if p and p["goal"] and hour.isdigit() and len(hour) < 3 else None
    if slot and not study_stats(g.user["id"], day, p["hours"])["met_today"] \
            and once(g.user["id"], "remind", day.isoformat()):
        notify(g.user["id"], "revision", f"It is your {slot} study time. Start with one {p['session']}-minute session.", "")
    rows = db.all("SELECT * FROM notifications WHERE user_id=? AND id>? ORDER BY id DESC LIMIT 40", g.user["id"], after)
    unread = db.one("SELECT COUNT(*) n FROM notifications WHERE user_id=? AND seen=0", g.user["id"])["n"]
    chat = db.one("SELECT COUNT(DISTINCT sender) n FROM dm WHERE receiver=? AND seen=0 AND sender NOT IN (SELECT other FROM blocks WHERE user_id=?)", g.user["id"], g.user["id"])["n"]
    return jsonify(items=[dict(r) for r in rows], unread=unread, chat=chat)


@app.post("/api/notifications/read")
@login_required
def api_notifications_read():
    db.run("UPDATE notifications SET seen=1 WHERE user_id=?", g.user["id"])
    return jsonify(ok=True)


# ---------- mentor and insights ----------
@app.get("/api/mentor")
@student
def api_mentor_get():
    rows = db.all("SELECT role,body FROM (SELECT * FROM chats WHERE user_id=? ORDER BY id DESC LIMIT 30) x ORDER BY id", g.user["id"])
    return jsonify(messages=[{"role": r["role"], **json.loads(r["body"])} for r in rows])


@app.post("/api/mentor")
@student
def api_mentor():
    p, uid, day = need_goal(), g.user["id"], today()
    said = text(body(), "text", 500, True, "a message")
    limit(f"mentor:{uid}", 30, 60, "Slow down a little. Try again in a minute.")
    hit(f"mentor:{uid}")
    plan, stats = make_plan(p, uid, day)
    state = mastery(uid)
    ctx = {"plan": plan, "stats": stats, "state": state, "profile": p, "name": first_name(g.user["name"]),
           "gaps": gaps(p, state), "reviews": due_reviews(uid, day),
           "resources": lambda tid, st=None: resources_for(tid, p, st or state)}
    reply, changes = mentor.answer(said, ctx, goal_weights(groups_of(p)))
    if changes:
        save_mastery(uid, changes)
    for role, b in (("user", {"text": said}), ("ai", reply)):
        db.run("INSERT INTO chats(user_id,role,body,ts) VALUES(?,?,?,?)", uid, role, json.dumps(b, ensure_ascii=False), now())
    return jsonify(reply)


@app.get("/api/insights")
@student
def api_insights():
    p, uid = need_goal(), g.user["id"]
    state = mastery(uid)
    trail = [{"q": QUESTIONS[r["qid"]]["text"], "topic": TOPICS[r["topic"]]["title"], "correct": bool(r["correct"]),
              "before": round(r["p_before"], 3), "after": round(r["p_after"], 3), "gain": round(r["gain"], 3)}
             for r in db.all("SELECT * FROM answers WHERE user_id=? ORDER BY id DESC LIMIT 12", uid) if r["qid"] in QUESTIONS]
    w = p["weights"] or list(map(float, recommender.PRIOR))
    f = DATA / "evaluation.json"
    return jsonify(trail=trail, weights=[{"name": n, "start": float(a), "now": b} for n, a, b in zip(recommender.FEATURES, recommender.PRIOR, w)][1:],
                   feedback=db.one("SELECT COUNT(*) n FROM feedback WHERE user_id=?", uid)["n"], gaps=gaps(p, state),
                   evaluation=json.loads(f.read_text(encoding="utf-8")) if f.exists() else None,
                   counts={"topics": len(TOPICS), "questions": len(QUESTIONS), "resources": len(RESOURCES),
                           "links": sum(len(t["prereqs"]) for t in TOPICS.values())})


# ---------- help tickets ----------
def ticket_json(t):
    return {**dict(t), "messages": [dict(m) for m in db.all("SELECT sender,body,ts FROM messages WHERE ticket_id=? ORDER BY id", t["id"])]}


def tell_admins(message, kind="help", link="admin/help"):
    for a in db.all("SELECT id FROM users WHERE role='admin'"):
        notify(a["id"], kind, message, link)


@app.post("/api/help/public")
def api_help_public():
    """A student who cannot log in asks the admin for a reset code."""
    d = body()
    email = text(d, "email", 120, True, "email").lower()
    limit("help:" + visitor(), 5, 3600, "Too many requests from here. Try again in an hour.")
    hit("help:" + visitor())
    name, college, note = text(d, "name", 80, True, "your name"), text(d, "college", 160, True, "your college"), text(d, "message", 600)
    cur = db.new_id("INSERT INTO tickets(email,kind,subject,created) VALUES(?,?,?,?)", email, "password", "Forgot password", now())
    db.run("INSERT INTO messages(ticket_id,sender,body,ts) VALUES(?,?,?,?)", cur, "student",
           f"Name: {name}\nCollege: {college}" + (f"\n{note}" if note else ""), now())
    tell_admins(f"{first_name(name)} forgot their password and needs a reset code.")
    return jsonify(ok=True)


@app.get("/api/tickets")
@student
def api_tickets():
    return jsonify(tickets=[ticket_json(t) for t in db.all("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC", g.user["id"])])


@app.post("/api/tickets")
@student
def api_ticket_new():
    d = body()
    limit(f"ticket:{g.user['id']}", 10, 3600, "Too many messages. Try again in an hour.")
    hit(f"ticket:{g.user['id']}")
    tid = d.get("ticket")
    msg = text(d, "message", 2000, True, "your message")
    if tid:
        t = db.one("SELECT * FROM tickets WHERE id=? AND user_id=?", tid, g.user["id"])
        if not t:
            raise Fail("Not found", 404)
        db.run("UPDATE tickets SET status='open' WHERE id=?", tid)
    else:
        tid = db.new_id("INSERT INTO tickets(user_id,email,kind,subject,created) VALUES(?,?,?,?,?)", g.user["id"], g.user["email"], "question",
                     text(d, "subject", 120, True, "a subject"), now())
    db.run("INSERT INTO messages(ticket_id,sender,body,ts) VALUES(?,?,?,?)", tid, "student", msg, now())
    tell_admins(f"{first_name(g.user['name'])} asked for help.")
    return api_tickets()


# ---------- admin ----------
@app.get("/api/admin/overview")
@admin
def api_admin_overview():
    day = today()
    week = (day - dt.timedelta(days=6)).isoformat()
    q = lambda sql, *a: db.one(sql, *a)["n"]
    per_day = {r["day"]: r["s"] for r in db.all("SELECT day,SUM(seconds) s FROM study WHERE day>=? GROUP BY day", (day - dt.timedelta(days=13)).isoformat())}
    weak = db.all("""SELECT topic, AVG(correct) a, COUNT(*) n FROM answers GROUP BY topic HAVING COUNT(*)>=3 AND AVG(correct)<0.8 ORDER BY a LIMIT 6""")
    return jsonify(
        students=q("SELECT COUNT(*) n FROM users WHERE role='student' AND approved=1"), waiting=waiting_count(),
        active=q("SELECT COUNT(DISTINCT user_id) n FROM study WHERE day>=?", week),
        open=q("SELECT COUNT(*) n FROM tickets WHERE status='open'"),
        hours=round((db.one("SELECT COALESCE(SUM(seconds),0) s FROM study WHERE day>=?", week)["s"]) / 3600, 1),
        days=[{"day": (day - dt.timedelta(days=i)).isoformat(), "seconds": round(per_day.get((day - dt.timedelta(days=i)).isoformat(), 0))} for i in range(13, -1, -1)],
        colleges=[dict(r) for r in db.all("SELECT MAX(college) AS name, COUNT(*) n FROM profiles WHERE college IS NOT NULL GROUP BY college_key ORDER BY n DESC LIMIT 8")],
        weak=[{"title": TOPICS[r["topic"]]["title"], "accuracy": round(r["a"], 2), "answers": r["n"]} for r in weak if r["topic"] in TOPICS],
        videos=[dict(r) for r in db.all("SELECT * FROM videos ORDER BY added DESC LIMIT 20")])


def names(value, labels):
    """'exam' or '["exam","time"]' -> the words the admin can read."""
    picked = json.loads(value) if (value or "").startswith("[") else personal.picks(value)
    return ", ".join(labels[x] for x in picked if x in labels)


@app.get("/api/admin/students")
@admin
def api_admin_students():
    like = "%" + re.sub(r"[%_]", "", request.args.get("q", ""))[:80].lower() + "%"
    rows = db.all("""SELECT u.id,u.name,u.email,u.active,u.created,u.last_seen,p.college,p.branch,p.semester,p.roll,p.phone,p.grad_year,p.cgpa,p.goal,p.track,p.hours,
                     p.gender,p.city,p.section,p.living,p.backlogs,p.career,p.difficulty,p.papers,p.extra
                     FROM users u JOIN profiles p ON p.user_id=u.id WHERE u.role='student' AND u.approved=1 AND (LOWER(u.name) LIKE ? OR u.email LIKE ? OR LOWER(p.college) LIKE ? OR LOWER(p.roll) LIKE ?)
                     ORDER BY u.id DESC LIMIT 200""", like, like, like, like)
    out, day = [], today()
    for r in rows:
        s = study_stats(r["id"], day, r["hours"] or 2)
        units = db.one("SELECT COUNT(*) n FROM done WHERE user_id=?", r["id"])["n"]
        out.append({**dict(r), "streak": s["streak"], "week": s["week"], "units": units, "track": GOALS["skills"][r["track"]]["name"] if r["track"] else None,
                    "living": personal.LIVING.get(r["living"]), "career": names(r["career"], personal.CAREERS), "difficulty": names(r["difficulty"], personal.PROBLEMS),
                    "extra": None, "papers": ", ".join(SUBJECTS[s]["name"] for s in json.loads(r["papers"] or "[]") if s in SUBJECTS),
                    "backlogs": ", ".join(SUBJECTS[s]["name"] for s in json.loads(r["backlogs"] or "[]") if s in SUBJECTS)})
    return jsonify(students=out)


@app.get("/api/admin/waiting")
@admin
def api_admin_waiting():
    rows = db.all("SELECT id,name,email,created FROM users WHERE role='student' AND approved=0 ORDER BY id LIMIT 200")
    return jsonify(students=[dict(r) for r in rows], count=waiting_count())


@app.post("/api/admin/students/<int:uid>/<action>")
@admin
def api_admin_student(uid, action):
    u = db.one("SELECT * FROM users WHERE id=? AND role='student'", uid)
    if not u:
        raise Fail("Student not found", 404)
    if action == "delete":           # also refuses a new account
        remove_student(u)
    elif action == "approve":
        db.run("UPDATE users SET approved=1, active=1 WHERE id=? AND approved=0", uid)
    elif not u["approved"]:
        raise Fail("Approve this account first", 409)
    if action in ("delete", "approve"):
        if not waiting_count():
            clear_join_notes()
        return jsonify(ok=True)
    if action == "code":
        code = new_code(uid, "admin", 60)
        return jsonify(code=code, minutes=60)
    if action in ("block", "allow"):          # the new `ver` ends every open login at once
        db.run("UPDATE users SET active=?, ver=ver+1 WHERE id=?", int(action == "allow"), uid)
        return jsonify(ok=True)
    raise Fail("Unknown action", 404)


@app.get("/api/admin/tickets")
@admin
def api_admin_tickets():
    out = []
    for t in db.all("SELECT * FROM tickets ORDER BY status='open' DESC, id DESC LIMIT 100"):
        j = ticket_json(t)
        u = db.one("SELECT u.id,u.name,p.college,p.phone,p.roll FROM users u JOIN profiles p ON p.user_id=u.id WHERE u.email=? AND u.role='student'", t["email"])
        j["account"] = dict(u) if u else None
        about = db.one("SELECT id,name,email,active FROM users WHERE id=?", t["about"]) if t["about"] else None
        j["about"] = dict(about) if about else None
        out.append(j)
    return jsonify(tickets=out)


@app.post("/api/admin/tickets/<int:tid>")
@admin
def api_admin_ticket(tid):
    d = body()
    t = db.one("SELECT * FROM tickets WHERE id=?", tid)
    if not t:
        raise Fail("Not found", 404)
    msg = text(d, "message", 2000)
    if msg:
        db.run("INSERT INTO messages(ticket_id,sender,body,ts) VALUES(?,?,?,?)", tid, "admin", msg, now())
        if t["user_id"]:
            notify(t["user_id"], "help", "The admin replied to your question.", "help")
    if d.get("status") in ("open", "closed"):
        db.run("UPDATE tickets SET status=? WHERE id=?", d["status"], tid)
    return api_admin_tickets()


@app.post("/api/admin/videos")
@admin
def api_admin_video():
    d = body()
    embed = recommender.embed_of(text(d, "url", 300, True, "the YouTube link")) or {}
    m = embed.get("video")
    if not m:
        raise Fail("Paste a normal YouTube video link, like https://www.youtube.com/watch?v=...")
    if d.get("topic") not in TOPICS:
        raise Fail("Choose a topic")
    if db.one("SELECT 1 FROM videos WHERE id=?", m):
        raise Fail("This video is already added", 409)
    sent = add_videos([{"id": m, "title": text(d, "title", 200, True, "a title"), "channel": text(d, "channel", 80) or "YouTube",
                        "topic": d["topic"], "lang": d.get("lang") if d.get("lang") in ("hi", "en") else "hi", "published": today().isoformat()}], "admin")
    return jsonify(sent=sent)


@app.delete("/api/admin/videos/<vid>")
@admin
def api_admin_video_delete(vid):
    db.run("DELETE FROM videos WHERE id=?", vid)
    return jsonify(ok=True)


@app.post("/api/admin/announce")
@admin
def api_admin_announce():
    msg = text(body(), "message", 300, True, "a message")
    rows = db.all("SELECT id FROM users WHERE role='student' AND active=1")
    for r in rows:
        notify(r["id"], "admin", msg, "")
    return jsonify(sent=len(rows))


# ---------- start ----------
def ensure_admin():
    """Only for a login given in the settings (Vercel or .env). Otherwise the owner runs make_admin.py."""
    with app.app_context():      # the login an older version made is not needed once the owner has their own admin account
        if db.one("SELECT 1 FROM users WHERE role='admin' AND must_change=0"):
            if db.run("DELETE FROM users WHERE role='admin' AND must_change=1 AND email='admin@local.app'").rowcount:
                None if db.URL else (db.INSTANCE / "ADMIN_LOGIN.txt").unlink(missing_ok=True)
    login, pw = os.environ.get("ADMIN_EMAIL", "").strip().lower(), os.environ.get("ADMIN_PASSWORD") or ""
    if not (login and pw):
        return
    with app.app_context():
        # used once. A new value in the settings is used once more, so a forgotten password can be changed there.
        mark = hashlib.sha256(f"{secret_key()}:{login}:{pw}".encode()).hexdigest()
        seen = db.one("SELECT value FROM facts WHERE key='admin'")
        if (seen and seen["value"] == mark) or (not seen and db.one("SELECT 1 FROM users WHERE role='admin' AND must_change=0")):
            return
        try:
            set_admin(os.environ.get("ADMIN_NAME") or "Admin", login, pw)
            db.put("facts", key="admin", value=mark)
        except Fail as e:
            print(f"The admin login from the settings was not used: {e.message}", flush=True)
        except db.Error:
            db.get().rollback()       # another copy of the app that started at the same moment has just done it


# ---------- new videos and circulars online ----------
CHECKS = {"feeds": 6 * 3600, "aktu": 3 * 3600}


def my_turn(name, every):
    """True for one caller in each period, however many ask at the same time."""
    t = time.time()
    db.run("INSERT INTO facts VALUES(?,'0') ON CONFLICT DO NOTHING", "turn:" + name)
    old = db.one("SELECT value FROM facts WHERE key=?", "turn:" + name)["value"]
    won = t - float(old) > every and db.run("UPDATE facts SET value=? WHERE key=? AND value=?", str(t), "turn:" + name, old).rowcount == 1
    db.get().commit()
    return won


@app.get("/api/refresh")
def api_refresh():
    """Nothing runs in the background on Vercel, so its daily timer and the students' browsers knock here. It does real work only when it is time, so
    knocking more often changes nothing."""
    if ONLINE and my_turn("feeds", CHECKS["feeds"]):
        save_feed(feeds.fetch_all())
    if ONLINE and my_turn("aktu", CHECKS["aktu"]):
        save_circulars(circulars.fetch())
    return jsonify(ok=True)


def save_feed(videos):
    with app.test_request_context():
        n = add_videos(videos, "feed")
        print(f"New videos checked. {n} notifications sent.", flush=True)


def free_port(port):
    """The first port nothing answers on. Asking is safer than binding: Windows can let two programs share one port."""
    for p in range(port, port + 20):
        with socket.socket() as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    return port


def serve(port, message="", host="127.0.0.1"):
    """Waitress is a real web server (Flask's own is only for development). It is plain Python, so it runs on Windows too."""
    use = free_port(port)
    server = waitress.create_server(app, host=host, port=use, threads=16)
    if use != port:
        print(f"Port {port} is busy with another program, so this one uses {use}.", flush=True)
    print(f"\nThe app is running. Open this link in your browser:\n\n    http://localhost:{use}\n\n{message}Keep this terminal open. Press Ctrl+C to stop.\n", flush=True)
    server.run()


if not NO_DATABASE:
    ensure_admin()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    if os.environ.get("NO_FEEDS") != "1":
        feeds.start(save_feed)
        circulars.start(save_circulars)
    serve(port, "", os.environ.get("HOST", "127.0.0.1"))
