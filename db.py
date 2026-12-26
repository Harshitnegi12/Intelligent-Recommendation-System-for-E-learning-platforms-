"""Storage. On your laptop: SQLite, one file in instance/. Online: Postgres, when DATABASE_URL is set (see pg.py)."""
import hashlib
import os
import pathlib
import sqlite3

from flask import g

BASE = pathlib.Path(__file__).resolve().parent
INSTANCE = BASE / "instance"
URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""
if not (URL or os.environ.get("VERCEL")):       # an online server cannot keep files
    INSTANCE.mkdir(exist_ok=True)
PATH = pathlib.Path(os.environ.get("APP_DB") or INSTANCE / "app.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, pw TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'student', active INTEGER NOT NULL DEFAULT 1, must_change INTEGER NOT NULL DEFAULT 0,
  ver INTEGER NOT NULL DEFAULT 1, created TEXT NOT NULL, last_seen TEXT,
  timer_start REAL, timer_topic TEXT);
CREATE TABLE IF NOT EXISTS profiles(
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  college TEXT, college_key TEXT, branch TEXT, semester INTEGER, roll TEXT, phone TEXT, grad_year INTEGER, cgpa REAL,
  interests TEXT DEFAULT '[]', about TEXT DEFAULT '',
  goal TEXT, subjects TEXT DEFAULT '[]', track TEXT, exam_date TEXT, hours REAL DEFAULT 2,
  language TEXT DEFAULT 'hi', format TEXT DEFAULT '', ratings TEXT DEFAULT '{}', weights TEXT,
  share INTEGER DEFAULT 1, notify_class INTEGER DEFAULT 1, notify_videos INTEGER DEFAULT 1, quiz_done INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_college ON profiles(college_key);
CREATE TABLE IF NOT EXISTS mastery(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, topic TEXT, p REAL NOT NULL, PRIMARY KEY(user_id, topic));
CREATE TABLE IF NOT EXISTS quizzes(
  id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, kind TEXT, topic TEXT,
  queue TEXT, current TEXT, created TEXT, finished TEXT);
CREATE TABLE IF NOT EXISTS answers(
  id INTEGER PRIMARY KEY, quiz_id INTEGER REFERENCES quizzes(id) ON DELETE CASCADE,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, qid TEXT, topic TEXT, correct INTEGER,
  p_before REAL, p_after REAL, gain REAL, ts TEXT);
CREATE TABLE IF NOT EXISTS done(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, topic TEXT, done_on TEXT, stage INTEGER DEFAULT 0,
  review_on TEXT, PRIMARY KEY(user_id, topic));
CREATE TABLE IF NOT EXISTS feedback(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, resource TEXT, topic TEXT, value INTEGER, ts TEXT,
  PRIMARY KEY(user_id, resource));
CREATE TABLE IF NOT EXISTS study(
  id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, day TEXT, seconds REAL,
  topic TEXT, source TEXT);
CREATE INDEX IF NOT EXISTS idx_study ON study(user_id, day);
CREATE TABLE IF NOT EXISTS day_target(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, day TEXT, seconds REAL, PRIMARY KEY(user_id, day));
CREATE TABLE IF NOT EXISTS watch(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, resource TEXT, topic TEXT, video TEXT, idx INTEGER,
  position REAL, duration REAL, title TEXT, rate REAL DEFAULT 1, updated REAL, PRIMARY KEY(user_id, resource));
CREATE TABLE IF NOT EXISTS videos(
  id TEXT PRIMARY KEY, title TEXT, channel TEXT, topic TEXT, lang TEXT, published TEXT, source TEXT, added TEXT);
CREATE TABLE IF NOT EXISTS events(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, kind TEXT, key TEXT, ts TEXT, PRIMARY KEY(user_id, kind, key));
CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, kind TEXT, text TEXT, link TEXT,
  created TEXT, seen INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_notif ON notifications(user_id, id);
CREATE TABLE IF NOT EXISTS chats(
  id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, role TEXT, body TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS codes(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, kind TEXT, hash TEXT, expires REAL, tries INTEGER DEFAULT 0,
  created REAL, PRIMARY KEY(user_id, kind));
CREATE TABLE IF NOT EXISTS signups(
  id TEXT PRIMARY KEY, name TEXT, email TEXT, pw TEXT, hash TEXT, expires REAL, tries INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS attempts(key TEXT, ts REAL);
CREATE INDEX IF NOT EXISTS idx_attempts ON attempts(key, ts);
CREATE TABLE IF NOT EXISTS tickets(
  id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, email TEXT, kind TEXT, subject TEXT,
  status TEXT DEFAULT 'open', created TEXT);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, ticket_id INTEGER REFERENCES tickets(id) ON DELETE CASCADE, sender TEXT, body TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS dm(
  id INTEGER PRIMARY KEY, sender INTEGER REFERENCES users(id) ON DELETE CASCADE, receiver INTEGER REFERENCES users(id) ON DELETE CASCADE,
  body TEXT, ts TEXT, seen INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_dm ON dm(sender, receiver, id);
CREATE INDEX IF NOT EXISTS idx_dm_to ON dm(receiver, seen);
CREATE TABLE IF NOT EXISTS blocks(
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, other INTEGER REFERENCES users(id) ON DELETE CASCADE, PRIMARY KEY(user_id, other));
CREATE TABLE IF NOT EXISTS circulars(
  url TEXT PRIMARY KEY, title TEXT, office TEXT, day TEXT, place INTEGER);
CREATE TABLE IF NOT EXISTS facts(key TEXT PRIMARY KEY, value TEXT);
"""


if URL:
    import pg       # only the online version needs the Postgres driver
Error = pg.Error if URL else sqlite3.Error


def bad_value(e):
    """True for a value the column cannot hold (Postgres class 22), like text where a number belongs."""
    return bool(URL) and str((e.args[0] if e.args and isinstance(e.args[0], dict) else {}).get("C", "")).startswith("22")


def connect():
    if URL:
        return pg.connect(URL)
    con = sqlite3.connect(PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


# Added after the first version. A database made earlier gets the missing ones on the next start.
NEW_COLUMNS = {"gender": "TEXT", "city": "TEXT", "section": "TEXT", "living": "TEXT", "backlogs": "TEXT DEFAULT '[]'",
               "skills": "TEXT DEFAULT '{}'", "career": "TEXT", "study_days": "TEXT DEFAULT '[]'", "best_time": "TEXT",
               "session": "INTEGER DEFAULT 45", "target": "TEXT DEFAULT 'good'", "difficulty": "TEXT", "hard": "TEXT DEFAULT '[]'",
               "basis": "TEXT", "onboarded": "INTEGER DEFAULT 0", "papers": "TEXT DEFAULT '[]'", "extra": "TEXT DEFAULT '{}'",
               "show_to": "TEXT", "chat": "INTEGER DEFAULT 1", "notify_aktu": "INTEGER DEFAULT 1", "exam_dates": "TEXT DEFAULT '{}'"}


TICKET_ABOUT = "ALTER TABLE tickets ADD COLUMN about INTEGER"      # the student a report is about
USER_APPROVED = "ALTER TABLE users ADD COLUMN approved INTEGER NOT NULL DEFAULT 1"      # 0 while a new account waits for the admin; older accounts stay approved


def init():
    if URL:
        return init_online()
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(SCHEMA)
        have = {r["name"] for r in con.execute("PRAGMA table_info(profiles)")}
        for name, kind in NEW_COLUMNS.items():
            if name not in have:
                con.execute(f"ALTER TABLE profiles ADD COLUMN {name} {kind}")
        if "about" not in {r["name"] for r in con.execute("PRAGMA table_info(tickets)")}:
            con.execute(TICKET_ABOUT)
        if "approved" not in {r["name"] for r in con.execute("PRAGMA table_info(users)")}:
            con.execute(USER_APPROVED)
    con.close()


def init_online():
    """Many copies of the app can start at the same time online, so only one of them builds the tables, and only when they changed."""
    steps = [x.strip() for x in SCHEMA.split(";") if x.strip()]
    steps += [f"ALTER TABLE profiles ADD COLUMN IF NOT EXISTS {n} {k}" for n, k in NEW_COLUMNS.items()] + [x.replace("COLUMN", "COLUMN IF NOT EXISTS") for x in (TICKET_ABOUT, USER_APPROVED)]
    version = hashlib.sha256("".join(steps).encode()).hexdigest()
    con = connect()
    try:
        if con.execute("SELECT to_regclass('facts') t").fetchone()["t"] \
                and con.execute("SELECT 1 FROM facts WHERE key='schema' AND value=?", (version,)).fetchone():
            return
        con.execute("SELECT pg_advisory_xact_lock(15)")
        for step in steps:
            con.execute(pg.types(step))
        con.execute("INSERT INTO facts VALUES('schema',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (version,))
        con.commit()
    finally:
        con.close()


def get():
    if "db" not in g:
        g.db = connect()
    return g.db


def one(sql, *args):
    return get().execute(sql, args).fetchone()


def all(sql, *args):
    return get().execute(sql, args).fetchall()


def run(sql, *args):
    return get().execute(sql, args)


def many(sql, rows):
    return get().executemany(sql, rows)


def new_id(sql, *args):
    """Runs an INSERT and returns the number the new row got."""
    return get().execute(sql + " RETURNING id", args).fetchone()[0 if not URL else "id"]


KEYS = {"signups": ("id",), "mastery": ("user_id", "topic"), "codes": ("user_id", "kind"), "done": ("user_id", "topic"), "feedback": ("user_id", "resource"),
        "watch": ("user_id", "resource"), "facts": ("key",)}


def put(table, **row):
    """Insert the row, or replace the one that has the same key."""
    key = KEYS[table]
    change = ",".join(f"{c}=excluded.{c}" for c in row if c not in key)
    return get().execute(f"INSERT INTO {table}({','.join(row)}) VALUES({','.join('?' * len(row))}) ON CONFLICT({','.join(key)}) DO UPDATE SET {change}",
                         tuple(row.values()))
