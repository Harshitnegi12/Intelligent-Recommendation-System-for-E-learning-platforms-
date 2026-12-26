"""Run with:  python -m unittest discover tests"""
import datetime as dt
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

os.environ["APP_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.update(ADMIN_EMAIL="admin@test.app", ADMIN_PASSWORD="adminpass1", NO_FEEDS="1")
for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "EMAIL_OTP"):
    os.environ[k] = ""
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import app as A      # noqa: E402
import circulars     # noqa: E402
import clear_students  # noqa: E402
import db            # noqa: E402
import feeds         # noqa: E402
import mailer        # noqa: E402
import setup_email   # noqa: E402
from engine import library, pyq
from engine import knowledge, language, planner, quiz, recommender   # noqa: E402
from engine.content import QUESTIONS, SUBJECTS, TOPICS, goal_groups, goal_weights   # noqa: E402

TODAY = dt.datetime.now(dt.timezone.utc).date()
n = 0


class Web(unittest.TestCase):
    def call(self, c, path, data=None, method=None, day=None, ok=200):
        r = c.open("/api/" + path, method=method or ("POST" if data is not None else "GET"), json=data,
                   headers={"X-App": "1", "X-Date": (day or TODAY).isoformat()})
        self.assertEqual(r.status_code, ok, r.get_data(as_text=True))
        return r.get_json()

    def join(self, c, name, email):
        """Sign up, get approved, log in."""
        form = {"name": name, "email": email, "password": "password1"}
        self.assertEqual(self.call(c, "signup", form), {"waiting": email})
        with A.app.app_context():
            db.run("UPDATE users SET approved=1, active=1 WHERE email=?", email)
            db.get().commit()
        return self.call(c, "login", form)["user"]["id"]

    def make(self, college="IET Lucknow", sem=5, goal="semester", **kw):
        global n
        n += 1
        c = A.app.test_client()
        c.email = f"s{n}@test.app"
        c.uid = self.join(c, f"Student{n} X", c.email)
        self.call(c, "student", {"name": f"Student{n} X", "college": college, "semester": sem, "branch": "CSE", "share": kw.pop("share", True), "phone": "9876543210", "roll": f"22002901{n:05d}", **kw.pop("who", {})})
        self.call(c, "goal", {"goal": goal, "subjects": ["DBMS", "WT", "DAA"], "track": "web", "hours": 2, "language": "hi", "ratings": {"DBMS": 1}, **kw})
        return c

    def admin(self):
        c = A.app.test_client()
        self.call(c, "login", {"email": "admin@test.app", "password": "adminpass1"})
        return c

    def notes(self, c):
        return [x["text"] for x in self.call(c, "notifications")["items"]]

    def pass_unit(self, c, tid, right=True):
        z = self.call(c, "quiz/start", {"topic": tid})
        while True:
            q = QUESTIONS[z["question"]["id"]]
            r = self.call(c, "quiz/answer", {"quiz": z["quiz"], "question": q["id"], "choice": q["correct"] if right else None})
            if r.get("finished"):
                return r["result"]
            z = {**r, "quiz": z["quiz"]}

    def test_auth_rules(self):
        c = self.make()
        x = A.app.test_client()
        self.call(x, "dashboard", ok=401)
        self.call(x, "signup", {"name": "A", "email": c.email, "password": "password1"}, ok=409)
        self.call(x, "signup", {"name": "A", "email": "new@test.app", "password": "short"}, ok=400)
        self.call(x, "login", {"email": c.email, "password": "wrong"}, ok=401)
        self.call(c, "admin/students", ok=403)
        self.assertEqual(x.post("/api/login", json={}).status_code, 403)      # no X-App header
        for _ in range(8):
            x.post("/api/login", json={"email": c.email, "password": "no"}, headers={"X-App": "1"})
        self.call(x, "login", {"email": c.email, "password": "password1"}, ok=429)

    def test_otp_reset(self):
        c = self.make()
        x = A.app.test_client()
        sent = []
        with mock.patch.object(A.mailer, "send", lambda to, s, b, wait=False: sent.append((to, b))):
            self.call(x, "forgot", {"email": c.email})
            self.call(x, "forgot", {"email": "nobody@test.app"})
        self.assertEqual(len(sent), 1)
        code = sent[0][1].split("code is ")[1][:6]
        self.call(x, "reset", {"email": c.email, "code": "000000" if code != "000000" else "111111", "password": "password2"}, ok=400)
        self.call(x, "reset", {"email": c.email, "code": code, "password": "password2"})
        self.call(c, "dashboard", ok=401)                                       # old sessions end
        self.call(A.app.test_client(), "reset", {"email": c.email, "code": code, "password": "password3"}, ok=400)   # single use
        self.call(A.app.test_client(), "login", {"email": c.email, "password": "password2"})

    def test_signup_with_email_code(self):
        sent, form = [], {"name": "Nia X", "email": "nia@test.app", "password": "password1"}
        send = lambda to, s, b, wait=False: sent.append((to, b.split("code is ")[1][:6])) or True
        with mock.patch.object(mailer, "ready", lambda: True), mock.patch.object(mailer, "send", send):
            x, thief = A.app.test_client(), A.app.test_client()
            self.assertEqual(self.call(x, "signup", form), {"verify": "nia@test.app"})
            self.call(thief, "signup", {**form, "password": "stolen-pass"})
            self.call(x, "dashboard", ok=401)
            self.call(x, "login", form, ok=401)                                        # no account yet
            self.assertEqual(self.call(x, "me")["verify"], "nia@test.app")               # still waiting after a page reload
            self.call(x, "signup/verify", {"code": sent[1][1] if sent[1][1] != sent[0][1] else "x"}, ok=400)      # another browser's code
            self.call(x, "signup/again", {}, ok=429)
            self.call(A.app.test_client(), "signup/verify", {"code": sent[0][1]}, ok=404)
            self.assertEqual(self.call(x, "signup/verify", {"code": sent[0][1]}), {"waiting": "nia@test.app"})
            self.assertIsNone(self.call(x, "me")["verify"])
            self.call(thief, "signup/verify", {"code": sent[1][1]}, ok=404)
            self.call(A.app.test_client(), "login", form, ok=403)                        # the admin still has to approve
            self.call(A.app.test_client(), "signup", form, ok=409)
            self.call(A.app.test_client(), "signup", {**form, "email": "a@x.app,b@x.app"}, ok=400)

            y = A.app.test_client()
            self.call(y, "signup", {**form, "email": "tries@test.app"})
            for _ in range(5):
                self.call(y, "signup/verify", {"code": "nope"}, ok=400)
            self.call(y, "signup/verify", {"code": sent[-1][1]}, ok=400)                  # five wrong tries end the code
            with A.app.app_context():
                A.db.run("UPDATE signups SET created=created-60 WHERE email='tries@test.app'")
                A.db.get().commit()
            self.call(y, "signup/again", {})
            with A.app.app_context():
                A.db.run("UPDATE signups SET expires=1 WHERE email='tries@test.app'")
                A.db.get().commit()
            self.call(y, "signup/verify", {"code": sent[-1][1]}, ok=400)                  # too late
        with mock.patch.object(mailer, "ready", lambda: True), mock.patch.object(mailer, "send", lambda *a, **k: False):
            z = A.app.test_client()
            self.call(z, "signup", {**form, "email": "down@test.app"}, ok=502)
            self.assertIsNone(self.call(z, "me")["verify"])

    def test_logged_in_student_changes_password_by_code(self):
        c, sent = self.make(), []
        with mock.patch.object(mailer, "ready", lambda: True), mock.patch.object(mailer, "send", lambda to, s, b, wait=False: sent.append((to, b)) or True):
            self.assertEqual(self.call(c, "password/code", {}), {"email": c.email, "sent": True})
            self.assertEqual(sent[0][0], c.email)
            self.call(c, "reset", {"email": c.email, "code": sent[0][1].split("code is ")[1][:6], "password": "password2"})
        self.call(c, "dashboard")
        self.call(A.app.test_client(), "login", {"email": c.email, "password": "password2"})
        self.call(A.app.test_client(), "password/code", {}, ok=401)
        with mock.patch.object(mailer, "ready", lambda: True), mock.patch.object(mailer, "send", lambda *a, **k: False):
            self.call(c, "password/code", {}, ok=502)

    def test_mail_settings(self):
        class Server:
            log = []
            def __init__(self, host, port, timeout): self.log.append((host, port))
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def starttls(self, context): self.log.append(context.check_hostname)
            def login(self, u, p): self.log.append((u, p))
            def send_message(self, m): self.log.append(m["To"])
        with mock.patch.dict(os.environ, {"SMTP_USER": "me@gmail.com", "SMTP_PASS": "abcd efgh ijkl mnop", "EMAIL_OTP": "1"}), mock.patch.object(mailer.smtplib, "SMTP", Server):
            self.assertTrue(mailer.send("s@test.app", "Hi", "Text", wait=True))
            self.assertEqual(Server.log, [("smtp.gmail.com", 587), True, ("me@gmail.com", "abcdefghijklmnop"), "s@test.app"])
            for off in ({"APP_DEMO": "1"}, {"EMAIL_OTP": ""}):
                with mock.patch.dict(os.environ, off):
                    self.assertFalse(mailer.ready())
            env, answers = pathlib.Path(tempfile.mkdtemp()) / ".env", iter(["wrong", "New@Gmail.com"])
            env.write_text("ADMIN_NAME=Keep\nSMTP_USER=old@gmail.com\n")
            with mock.patch("builtins.input", lambda *a: next(answers)), mock.patch.object(setup_email.getpass, "getpass", lambda *a: "abcd efgh ijkl mnop"), \
                    mock.patch.object(setup_email, "save", lambda v, f=setup_email.save: f(v, env)), mock.patch("builtins.print"):
                setup_email.main()
            self.assertEqual(env.read_text().splitlines()[0], "ADMIN_NAME=Keep")
            self.assertIn("SMTP_USER=new@gmail.com\nSMTP_PASS=abcdefghijklmnop", env.read_text())
            self.assertNotIn("old@", env.read_text())

    def test_otp_tries_and_expiry(self):
        c = self.make()
        with A.app.app_context():
            code = A.new_code(c.uid, "otp", 10)
        x = A.app.test_client()
        for _ in range(5):
            self.call(x, "reset", {"email": c.email, "code": "zzz", "password": "password2"}, ok=400)
        self.call(x, "reset", {"email": c.email, "code": code, "password": "password2"}, ok=400)
        with A.app.app_context():
            code = A.new_code(c.uid, "otp", -1)
        self.call(x, "reset", {"email": c.email, "code": code, "password": "password2"}, ok=400)

    def test_admin_approves_blocks_and_deletes(self):
        a, x, form = self.admin(), A.app.test_client(), {"name": "Omi X", "email": "omi@test.app", "password": "password1"}
        find = lambda: next((s for s in self.call(a, "admin/waiting")["students"] if s["email"] == form["email"]), None)
        listed = lambda: [s["active"] for s in self.call(a, "admin/students?q=omi@test")["students"]]
        for s in self.call(a, "admin/waiting")["students"]:                               # left by other tests
            self.call(a, f"admin/students/{s['id']}/delete", {})
        self.call(x, "signup", form)
        self.assertIsNone(self.call(x, "me")["user"])
        self.call(x, "login", {**form, "password": "wrong-one"}, ok=401)
        self.assertIn("not approved", self.call(x, "login", form, ok=403)["error"])
        self.call(x, "signup", form, ok=409)
        self.call(A.app.test_client(), "signup", {**form, "email": "second@test.app"})
        items = [i for i in self.call(a, "notifications")["items"] if i["kind"] == "join"]
        self.assertEqual([(i["text"], i["link"]) for i in items if not i["seen"]], [("Omi wants to join. 2 students are waiting for you.", "admin/students")])
        self.assertEqual(listed(), [])
        self.assertEqual(self.call(a, "admin/overview")["waiting"], 2)
        for path in ("code", "allow", "block"):                                           # nothing goes around the approval
            self.call(a, f"admin/students/{find()['id']}/{path}", {}, ok=409)
        self.call(self.make(), f"admin/students/{find()['id']}/approve", {}, ok=403)
        self.call(a, f"admin/students/{find()['id']}/delete", {})                         # refused: may ask again
        self.call(x, "login", form, ok=401)
        self.call(x, "signup", form)
        uid = find()["id"]
        self.call(a, f"admin/students/{uid}/approve", {})
        self.assertIsNone(find())
        self.call(x, "login", form)
        self.assertEqual(listed(), [1])
        self.call(a, f"admin/students/{uid}/block", {})
        self.call(x, "tickets", ok=401)                                                   # the open login ends at once
        self.assertIn("blocked", self.call(x, "login", form, ok=403)["error"])
        self.call(a, f"admin/students/{uid}/approve", {})                                 # approving again does not unblock
        self.call(x, "login", form, ok=403)
        self.call(a, f"admin/students/{uid}/allow", {})
        self.call(x, "login", form)
        self.call(x, "tickets", {"subject": "Doubt", "message": "Hello"})
        self.call(a, f"admin/students/{uid}/delete", {})
        self.call(x, "tickets", ok=401)
        self.call(x, "login", form, ok=401)
        self.assertEqual(listed(), [])
        self.assertNotIn(form["email"], [t["email"] for t in self.call(a, "admin/tickets")["tickets"]])
        self.call(a, f"admin/students/{uid}/delete", {}, ok=404)

    def test_admin_help(self):
        c, a = self.make(), self.admin()
        self.call(A.app.test_client(), "help/public", {"name": "S", "email": c.email, "college": "IET"})
        t = self.call(a, "admin/tickets")["tickets"][0]
        self.assertEqual(t["account"]["id"], c.uid)
        code = self.call(a, f"admin/students/{c.uid}/code", {})["code"]
        x = A.app.test_client()
        self.call(x, "reset", {"email": c.email, "code": code, "password": "password9"})
        self.call(x, "tickets", {"subject": "Doubt", "message": "Hello"})
        t = self.call(a, "admin/tickets")["tickets"][0]
        self.call(a, f"admin/tickets/{t['id']}", {"message": "Hi", "status": "closed"})
        self.assertEqual(self.call(x, "tickets")["tickets"][0]["messages"][-1]["body"], "Hi")
        self.call(a, f"admin/students/{c.uid}/block", {})
        self.call(x, "dashboard", ok=401)

    def test_level_quiz_and_plan(self):
        c = self.make(exam_date=(TODAY + dt.timedelta(days=20)).isoformat())
        z = self.call(c, "quiz/start", {})
        seen = set()
        while True:
            qid = z["question"]["id"]
            self.assertNotIn(qid, seen)
            seen.add(qid)
            self.assertNotIn("correct", z["question"])
            r = self.call(c, "quiz/answer", {"quiz": z["quiz"], "question": qid, "choice": QUESTIONS[qid]["correct"]})
            if r.get("finished"):
                break
            z = {**r, "quiz": z["quiz"]}
        self.assertTrue(6 <= len(seen) <= 12)
        plan = self.call(c, "roadmap")["plan"]
        self.assertLessEqual(plan["hours"], plan["capacity"])
        self.call(c, "quiz/answer", {"quiz": z["quiz"], "question": qid, "choice": None}, ok=409)

    def test_streak_and_classmates(self):
        a, b, far, hidden = self.make("AKGEC"), self.make("akgec ghaziabad"), self.make("KNIT Sultanpur"), self.make("AKGEC", share=False)
        self.assertTrue(any("just joined" in t for t in self.notes(a)))
        self.assertFalse(any("just joined" in t for t in self.notes(far)))
        with A.app.app_context():
            for back in range(49, 0, -1):
                d = (TODAY - dt.timedelta(days=back)).isoformat()
                for u in (a.uid, hidden.uid):
                    db.run("INSERT INTO day_target VALUES(?,?,?)", u, d, 7200)
                    db.run("INSERT INTO study(user_id,day,seconds,source) VALUES(?,?,7200,'manual')", u, d)
        self.assertEqual(self.call(a, "study", {"minutes": 60})["stats"]["streak"], 49)
        s = self.call(a, "study", {"minutes": 60})["stats"]
        self.assertEqual((s["streak"], s["met_today"], s["next"]), (50, True, 100))
        self.call(a, "study", {"minutes": 10})
        self.call(hidden, "study", {"minutes": 120})
        self.assertEqual(sum("50-day" in t for t in self.notes(b)), 1)            # once, and the private student is not shared
        self.assertFalse(any("50-day" in t for t in self.notes(far)))
        names = [p["name"] for p in self.call(b, "friends")["people"]]
        self.assertEqual(len(names), 1)
        self.call(a, "study", {"minutes": 960}, ok=400)

    def test_missed_day_breaks_streak(self):
        c = self.make("Some College")
        with A.app.app_context():
            for back in (5, 4, 3):
                db.run("INSERT INTO study(user_id,day,seconds,source) VALUES(?,?,7200,'manual')", c.uid, (TODAY - dt.timedelta(days=back)).isoformat())
        s = self.call(c, "study")["stats"]
        self.assertEqual((s["streak"], s["best"]), (0, 3))

    def test_unit_complete(self):
        a, b = self.make("KIET"), self.make("KIET")
        self.assertFalse(self.pass_unit(a, "DBMS.1", right=False)["passed"])
        self.assertTrue(self.pass_unit(a, "DBMS.1")["passed"])
        self.assertTrue(any("Unit 1 of Database" in t for t in self.notes(b)))
        self.assertNotIn("DBMS.1", [i["topic"] for i in self.call(a, "roadmap")["plan"]["items"]])
        for u in range(2, 6):
            self.pass_unit(a, f"DBMS.{u}")
        self.assertTrue(any("whole subject" in t for t in self.notes(b)))

    def test_watch_resume_and_time(self):
        c = self.make()
        r = next(x for x in self.call(c, "topic/DBMS.3")["resources"] if x["embed"])
        body = {"resource": r["id"], "topic": "DBMS.3", "video": "abc", "title": "Lec 5", "index": 4, "position": 321, "duration": 900, "played": 20, "rate": 1.5}
        self.assertEqual(self.call(c, "watch", body)["today"], 20)
        self.assertLess(self.call(c, "watch", {**body, "played": 3000})["today"], 26)      # cannot claim more than real time
        w = self.call(c, "watch/" + r["id"])["resume"]
        self.assertEqual((w["position"], w["index"], w["rate"]), (321, 4, 1.5))
        self.assertEqual(self.call(c, "dashboard")["watching"][0]["video_title"], "Lec 5")
        other = self.make()
        self.assertIsNone(self.call(other, "watch/" + r["id"])["resume"])

    def test_timer(self):
        c = self.make()
        self.call(c, "timer", {"action": "start", "topic": "DBMS.1"})
        with A.app.app_context():
            db.run("UPDATE users SET timer_start=? WHERE id=?", time.time() - 6 * 3600, c.uid)
        r = self.call(c, "timer", {"action": "stop"})
        self.assertTrue(r["capped"])
        self.assertEqual(r["saved"], 4 * 3600)

    def test_new_video_popups(self):
        c, other = self.make(), self.make(goal="skill", track="cyber")
        xml = f"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">
          <entry><yt:videoId>AAAAAAAAAAA</yt:videoId><title>BCNF normalization in DBMS</title><published>{TODAY}T01:00:00+00:00</published></entry>
          <entry><yt:videoId>BBBBBBBBBBB</yt:videoId><title>My travel vlog</title><published>{TODAY}T01:00:00+00:00</published></entry></feed>"""
        found = feeds.parse(xml, {"name": "Gate Smashers", "lang": "hi"})
        self.assertEqual([(v["id"], v["topic"]) for v in found], [("AAAAAAAAAAA", "DBMS.3")])
        A.save_feed(found)
        A.save_feed(found)
        self.assertEqual(sum("New video" in t for t in self.notes(c)), 1)
        self.assertEqual(sum("New video" in t for t in self.notes(other)), 0)
        self.assertTrue(any(r["id"] == "v-AAAAAAAAAAA" for r in self.call(c, "topic/DBMS.3")["resources"]))
        a = self.admin()
        self.call(a, "admin/videos", {"url": "https://youtu.be/CCCCCCCCCCC", "title": "ER model", "topic": "DBMS.1"})
        self.call(a, "admin/videos", {"url": "https://evil.example/x", "title": "x", "topic": "DBMS.1"}, ok=400)

    def test_lecture_library(self):
        for title, playlist, want in [("DBMS UNIT-3 ONE SHOT By Shubhangi Ma'am", "", "DBMS.3"), ("Cloud Computing U-5 ONE SHOT", "", "CC.5"),
                                      ("UNIT-II I Matrices I Engg. Maths-1 I 2024", "", "M1.1"), ("Maths-1 UNIT-4 ONE SHOT 2026-27 | AAS103D", "", "CAL.4"), ("DS Data Structure | Unit-1 | BCS302", "", "DS.1"),
                                      ("Lec-1.3 | OOSD with C++ | Unit-1 | BCS-054", "", "OOSD.1"), ("AKTU result out", "DBMS one shot", None)]:
            self.assertEqual(library.classify(title, playlist)[1], want, title)
        c = self.make()
        rows = self.call(c, "topic/DBMS.3")
        self.assertGreater(rows["library_count"], 2)
        first = rows["resources"][0]
        self.assertTrue(first["id"].startswith("l-"))
        self.assertEqual(self.call(c, "watch/" + first["id"])["embed"]["video"], first["id"][2:])
        lib = self.call(c, "library?q=normal+forms&subject=DBMS")
        self.assertTrue(lib["videos"] and all(v["topic"].startswith("DBMS") for v in lib["videos"] if v["topic"]))
        self.assertGreater(self.call(c, "library")["total"], 3000)

    def test_feedback_changes_ranking(self):
        c = self.make()
        rows = self.call(c, "topic/OS.3")["resources"]
        video = next(r for r in rows if r["type"] == "video")
        after = self.call(c, "feedback", {"topic": "OS.3", "resource": video["id"], "value": -1})["resources"]
        self.assertNotIn(video["id"], [r["id"] for r in after])
        w = {x["name"]: x for x in self.call(c, "insights")["weights"]}
        self.assertLess(w["video"]["now"], w["video"]["start"])

    def test_mentor(self):
        c = self.make()
        r = self.call(c, "mentor", {"text": "mujhe normalization nahi aata"})
        self.assertEqual((r["intent"], r["topic"]), ("struggle", "DBMS.3"))
        for q in ("aaj kya padhu", "meri streak kitni hai", "exam tak ho jayega kya", "xyzzy plugh", "yeh kyun recommend kiya", "mera weak topic"):
            self.assertTrue(self.call(c, "mentor", {"text": q})["text"])

    def test_old_papers(self):
        c = self.make()
        d = self.call(c, "papers")
        self.assertEqual(d["now"], [])
        self.assertGreater(d["subjects"]["DBMS"]["papers"], 5)
        for key in d["subjects"]:
            r = self.call(c, "papers/" + key)
            self.assertEqual(len(r["papers"]), d["subjects"][key]["papers"], key)
            self.assertEqual(bool(r["ranking"]), bool(r["papers"]), key)
            for x in r["ranking"]:
                self.assertIn(x["study"], TOPICS)
                self.assertLessEqual(x["papers"], len(r["papers"]))
                self.assertTrue(all(1 <= q["papers"] <= x["papers"] and set(q["sessions"]) <= set(x["sessions"]) for q in x["ask"]), key)
        self.assertEqual(self.call(c, "papers/CAL")["old"], A.SUBJECTS["M1"]["name"])
        self.call(c, "papers/NOPE", ok=404)
        self.assertTrue(self.call(c, "topic/DBMS.3")["asked"]["rows"])
        r = self.call(c, "mentor", {"text": "dbms ke important questions batao"})
        self.assertEqual((r["intent"], r["papers"]), ("papers", "DBMS"))
        self.assertIn("andaza nahi", self.call(c, "mentor", {"text": "important questions of social media analytics ka"})["text"])
        self.assertTrue(self.call(c, "mentor", {"text": "important questions"})["papers"])

    def test_all_goals_load(self):
        for goal, kw in (("gate", {}), *(("skill", {"track": t}) for t in A.GOALS["skills"])):
            c = self.make(goal=goal, **kw)
            self.assertTrue(self.call(c, "dashboard")["next"])
            self.call(c, "insights")

    def test_answers_change_the_plan(self):
        days = [0, 2, 4]
        plain = self.make(ratings={}, exam_date=(TODAY + dt.timedelta(days=60)).isoformat(), hours=4)
        c = self.make(ratings={}, exam_date=(TODAY + dt.timedelta(days=60)).isoformat(), hours=4, hard=["DAA"], study_days=days, target="pass", difficulty="time",
                      session=25, best_time="night")
        items = self.call(c, "roadmap")["plan"]["items"]
        for i in items:
            if i.get("start"):
                self.assertIn(dt.date.fromisoformat(i["start"]).weekday(), days)
                self.assertIn(dt.date.fromisoformat(i["end"]).weekday(), days)
        self.assertTrue(any("You told us" in i["why"] for i in items if i["topic"].startswith("DAA")))
        share = lambda x: sum(not i["optional"] for i in self.call(x, "roadmap")["plan"]["items"] if i["topic"].startswith("DAA"))
        self.assertGreaterEqual(share(c), 1)
        kept = {i["topic"].split(".")[0] for i in items if not i["optional"]}
        self.assertTrue({"DBMS", "WT", "DAA"} <= kept)            # no paper is dropped whole
        d = self.call(c, "dashboard")
        self.assertEqual(d["sessions"], {"minutes": 25, "count": 10})
        self.assertGreater(len(self.call(plain, "roadmap")["plan"]["items"]), 0)

    def test_skills_backlogs_and_partial_save(self):
        c = self.make(ratings={})
        who = {"name": "Asha K", "college": "IET Lucknow", "semester": 5, "branch": "CSE", "share": True, "roll": "2200290100001"}
        self.call(c, "student", {**who, "skills": {"sql": 3, "bad": 2}, "backlogs": ["OS", "DBMS", "CNS", "zz"], "career": "job", "interests": ["web"], "living": "hostel"})
        self.call(c, "goal", {"goal": "semester", "subjects": ["DBMS", "OS"], "hours": 2, "language": "hi", "ratings": {}})
        lv = {t["id"]: t["mastery"] for g in self.call(c, "dashboard")["gaps"] for t in g["topics"]}
        self.assertGreater(lv["DBMS.2"], 0.8)
        self.assertLess(lv["OS.1"], 0.12)
        p = self.call(c, "me")["profile"]
        self.assertEqual((p["skills"], p["backlogs"], p["career"], p["onboarded"]), ({"sql": 3}, ["OS", "DBMS"], ["job"], 2))
        self.assertTrue(any("backlog" in i["why"] for i in self.call(c, "roadmap")["plan"]["items"]))
        self.call(c, "mentor", {"text": "mujhe sql nahi aati"})
        self.call(c, "student", who)                                  # fields that are not sent stay
        self.call(c, "goal", {"goal": "semester", "subjects": ["DBMS", "OS"], "hours": 3, "language": "hi", "ratings": {}})
        self.assertEqual(self.call(c, "me")["profile"]["skills"], {"sql": 3})
        lv = {t["id"]: t["mastery"] for g in self.call(c, "dashboard")["gaps"] for t in g["topics"]}
        self.assertLess(lv["DBMS.2"], 0.3)                            # a routine change does not reset what the AI learned

    def test_exam_date_of_each_subject(self):
        on = lambda n: (TODAY + dt.timedelta(days=n)).isoformat()
        c = self.make(who={"papers": ["DBMS", "WT", "DAA"], "backlogs": ["M1"]}, exam_date=on(90))
        d = self.call(c, "dashboard")
        self.assertEqual([(s["key"], s["asked"], s["date"]) for s in d["subjects"]], [("DBMS", False, ""), ("WT", False, ""), ("DAA", False, ""), ("M1", False, "")])
        self.assertEqual((d["plan"]["exams"], d["plan"]["days_left"]), ([], 90))                  # the older single date still works
        r = self.call(c, "subjects", {"dates": {"DAA": on(10), "WT": on(20), "DBMS": "", "M1": on(5), "OS": on(4), "x": 1}})
        self.assertEqual([(s["key"], s["days"], s["asked"], s["back"]) for s in r["subjects"]], [("M1", 5, True, True), ("DAA", 10, True, False), ("WT", 20, True, False), ("DBMS", None, True, False)])
        d = self.call(c, "dashboard")
        self.assertEqual([x["key"] for x in d["plan"]["exams"]], ["DAA", "WT"])                      # M1 is not in this goal
        self.assertTrue(d["next"]["topic"].startswith("DAA.") or d["next"]["kind"] == "foundation")
        self.call(c, "subjects", {"dates": {"WT": on(3)}})                                         # a changed date changes the plan
        goal = [i for i in self.call(c, "roadmap")["plan"]["items"] if i["kind"] == "goal"]
        self.assertEqual((goal[0]["topic"][:3], goal[0]["exam"]), ("WT.", on(3)))
        for bad in (on(-1), "soon", 5, on(4000)):
            self.call(c, "subjects", {"dates": {"WT": bad}}, ok=400)
        me = self.call(c, "me")["profile"]
        self.assertEqual(me["exam_dates"]["WT"], on(3))
        self.call(c, "goal", {**me, "hours": 3})                                                  # other settings keep the dates
        self.assertEqual(self.call(c, "me")["profile"]["exam_dates"], me["exam_dates"])
        self.call(c, "subjects", day=TODAY + dt.timedelta(days=1))
        with A.app.app_context():
            db.run("UPDATE profiles SET exam_dates=? WHERE user_id=?", A.json.dumps({"WT": on(-2), "DAA": on(9)}), c.uid)
            db.get().commit()
        d = self.call(c, "dashboard")
        self.assertEqual((d["subjects"][-1]["key"], d["plan"]["over"]), ("WT", False))
        self.assertNotIn("WT.", [i["topic"][:3] for i in self.call(c, "roadmap")["plan"]["items"] if i["kind"] == "goal"])
        self.call(c, "subjects", {"dates": {"WT": on(-2), "DAA": on(8)}})                          # a passed date may stay
        with A.app.app_context():
            db.run("UPDATE profiles SET exam_dates=? WHERE user_id=?", A.json.dumps({k: on(-1) for k in ("WT", "DAA", "DBMS")}), c.uid)
            db.get().commit()
        d = self.call(c, "dashboard")
        self.assertEqual((d["next"], d["plan"]["over"]), (None, True))
        self.call(c, "roadmap")
        self.call(c, "mentor", {"text": "Exam tak ho jayega?"})

    def test_study_one_subject(self):
        c = self.make(goal="gate", who={"papers": ["DBMS"], "backlogs": ["M1"]})
        self.assertEqual({s["key"] for s in self.call(c, "subjects")["subjects"]}, {"DBMS", "M1"})
        d = self.call(c, "subject/DBMS")
        self.assertEqual([u["n"] for u in d["units"]], list(range(1, len(d["units"]) + 1)))
        self.assertTrue(d["next"] and d["resources"] and d["top"] and d["mine"])
        self.assertIsNone(self.call(c, "subject/OS")["mine"])                                      # any subject can be opened
        self.call(c, "subject/NOPE", ok=404)
        for k, s in SUBJECTS.items():
            if s["sems"]:
                self.call(c, "subject/" + k)

    def test_rest_days_keep_the_streak(self):
        off = (TODAY - dt.timedelta(days=2)).weekday()
        c = self.make(study_days=[d for d in range(7) if d != off])
        with A.app.app_context():
            for back in (1, 3, 4):
                d = (TODAY - dt.timedelta(days=back)).isoformat()
                db.run("INSERT INTO study(user_id,day,seconds,source) VALUES(?,?,7200,'manual')", c.uid, d)
        s = self.call(c, "study")["stats"]
        self.assertEqual((s["streak"], s["best"]), (3, 3))

    def test_reminder_once(self):
        c = self.make(best_time="night")
        ask = lambda hour: [n for n in c.get("/api/notifications", headers={"X-App": "1", "X-Hour": hour}).get_json()["items"] if "study time" in n["text"]]
        self.assertEqual([len(ask(h)) for h in ("10", "21", "22")], [0, 1, 1])

    @unittest.skipIf(db.URL, "uses its own SQLite file")
    def test_old_database_is_upgraded(self):
        import sqlite3
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        with sqlite3.connect(path) as con:
            con.executescript(db.SCHEMA)
            con.execute("INSERT INTO users(name,email,pw,created) VALUES('Old','old@test.app','x','2026')")
        with mock.patch.object(db, "PATH", path):
            db.init()
            db.init()
        self.assertEqual(sqlite3.connect(path).execute("SELECT approved,active FROM users").fetchone(), (1, 1))      # older accounts keep working
        cols = {r[1] for r in sqlite3.connect(path).execute("PRAGMA table_info(profiles)")}
        self.assertTrue(set(db.NEW_COLUMNS) <= cols)

    def test_roll_is_required(self):
        c = self.make()
        d = {"name": "A B", "college": "IET Lucknow", "semester": 5, "branch": "CSE"}
        for roll in ("", "12", "abcdefgh"):
            self.call(c, "student", {**d, "roll": roll}, ok=400)

    def test_csit_papers_and_maths_backs(self):
        backs = ["M1", "M2", "M4"]
        c = self.make(sem=5, who={"branch": "CS and IT", "papers": ["DBMS", "WT", "DAA", "CD"], "backlogs": backs}, subjects=["DBMS", *backs])
        s = self.call(c, "syllabus")
        self.assertEqual((s["now"], s["backs"]), (["DBMS", "WT", "DAA", "CD"], backs))
        fifth = {k for x in s["sems"][4]["groups"] for k in x["papers"]}
        self.assertTrue({"DBMS", "WT", "DAA"} <= fifth)
        self.assertEqual(s["subjects"]["CD"]["code"], "BIT052")
        self.assertTrue(all(len(x["units"]) == 5 for x in s["subjects"].values()))
        self.assertTrue(set(backs) <= {x["id"] for x in self.call(c, "groups", {"goal": "semester", "subjects": backs})["groups"]})
        for said, key in (("maths 1", "M1"), ("m2", "M2"), ("m4", "M4")):
            self.assertIn(key, {t.split(".")[0] for x in language.read_profile(f"{said} weak") for t in x["topics"]}, said)

    def test_single_answers_from_older_versions(self):
        c = self.make()
        with A.app.app_context():
            db.run("UPDATE profiles SET career='placement',difficulty='time',best_time='night',format='video',papers=NULL,extra=NULL,onboarded=1 WHERE user_id=?", c.uid)
        for path in ("dashboard", "roadmap", "syllabus", "options"):
            self.call(c, path)
        p = self.call(c, "me")["profile"]
        self.assertEqual([p[k] for k in ("career", "difficulty", "best_time", "papers", "extra")], [["placement"], ["time"], ["night"], [], {}])
        d = self.call(c, "dashboard")
        self.assertEqual((d["onboarded"], d["papers_chosen"]), (False, False))

    def test_who_sees_a_profile(self):
        a, b, other = self.make("Buddha Institute of Technology"), self.make("Buddha Institute of Technology", sem=3), self.make("Kanpur Institute of Technology")
        seen = self.call(b, f"person/{a.uid}")
        self.assertFalse({"phone", "email", "roll", "cgpa", "backlogs"} & set(seen))
        self.call(other, f"person/{a.uid}", ok=404)
        me = {"name": "A X", "college": "Buddha Institute of Technology", "semester": 5, "branch": "CSE", "roll": "2200290199999", "share": True}
        for show in ("class", "none"):
            self.call(a, "student", {**me, "show_to": show})
            self.call(b, f"person/{a.uid}", ok=404)
            self.assertNotIn(a.uid, [p["id"] for p in self.call(b, "friends")["people"]])
        self.assertNotIn("9876543210", str(self.call(b, "friends")))

    def test_chat(self):
        a, b, other = self.make("KIET"), self.make("KIET"), self.make("Kashi Institute of Technology")
        self.call(a, f"chat/{b.uid}", {"text": "<b>hi</b>"})
        self.call(a, f"chat/{b.uid}", {"text": "notes?"})
        self.assertEqual(self.call(b, "notifications")["chat"], 1)
        self.assertEqual(sum("sent you a message" in t for t in self.notes(b)), 1)
        self.assertEqual([m["body"] for m in self.call(b, f"chat/{a.uid}")["messages"]], ["<b>hi</b>", "notes?"])
        self.assertEqual(self.call(b, "notifications")["chat"], 0)
        self.call(a, f"chat/{other.uid}", {"text": "hi"}, ok=403)
        self.call(other, f"chat/{a.uid}", ok=404)
        self.call(a, f"chat/{a.uid}", {"text": "me"}, ok=403)
        self.call(b, f"chat/{a.uid}/report", {"reason": "rude"})
        self.call(a, f"chat/{b.uid}", {"text": "again"}, ok=403)
        ticket = next(t for t in self.call(self.admin(), "admin/tickets")["tickets"] if t.get("about"))
        self.assertEqual(ticket["about"]["id"], a.uid)
        self.call(b, f"chat/{a.uid}/block", {"on": False})
        for _ in range(18):
            self.call(a, f"chat/{b.uid}", {"text": "x"})
        self.call(a, f"chat/{b.uid}", {"text": "too many"}, ok=429)

    def test_circulars(self):
        row = lambda i, title, url, day: (f'<span id="rpAttachments_lblDepartment_{i}">Examination</span><span id="rpAttachments_lblTitle_{i}">{title}</span>'
                                          f'<span id="rpAttachments_lblCreateTs_{i}">{day}</span><a class="x" id="rpAttachments_hlpkAttachment_{i}" href="{url}">x</a>')
        day = TODAY.strftime("%d-%b-%Y")
        rows = circulars.parse(row(0, "Exam &amp; form date", "http://fms.aktu.ac.in/Resources/a b.pdf", day) + row(1, "Bad", "https://evil.example/x.pdf", day) + row(2, "Bad", "javascript:alert(1)", day))
        self.assertEqual([(r["title"], r["url"]) for r in rows], [("Exam & form date", "https://fms.aktu.ac.in/Resources/a%20b.pdf")])
        c = self.make()
        self.assertFalse(self.call(c, "circulars")["live"])
        self.assertEqual(A.save_circulars(rows), 0)               # nothing is sent on the first check
        self.assertEqual(A.save_circulars([{**rows[0], "url": rows[0]["url"] + "2", "title": "Result out"}] + rows), 1)
        self.assertIn("AKTU: Result out", self.notes(c))
        d = self.call(c, "circulars")
        self.assertTrue(d["live"] and d["rows"][0]["important"])

    @unittest.skipIf(db.URL, "uses its own SQLite file")
    def test_owner_makes_the_admin_account(self):
        path = os.path.join(tempfile.mkdtemp(), "own.db")
        mine = {"name": "Owner", "email": "Owner-Admin", "password": "mypassword1"}
        with mock.patch.object(db, "PATH", path), mock.patch.object(db, "INSTANCE", pathlib.Path(path).parent):
            db.init()
            with A.app.app_context():                             # the unused login that an older version made
                db.run("INSERT INTO users(name,email,pw,role,must_change,created) VALUES('Admin','admin@local.app','x','admin',1,'2026')")
            (pathlib.Path(path).parent / "ADMIN_LOGIN.txt").write_text("old")
            s = self.make()
            self.assertEqual(A.app.test_client().post("/api/admin/setup", json=mine, headers={"X-App": "1"}).status_code, 404)
            with A.app.app_context():
                for bad in ((s.email, "mypassword1"), ("ab", "mypassword1"), ("owner-admin", "short")):
                    with self.assertRaises(A.Fail):
                        A.set_admin("Owner", *bad)
                A.set_admin(mine["name"], mine["email"], mine["password"])
                self.assertEqual(db.one("SELECT COUNT(*) n FROM users WHERE role='admin'")["n"], 1)
            self.assertFalse((pathlib.Path(path).parent / "ADMIN_LOGIN.txt").exists())
            again = A.app.test_client()
            self.call(again, "login", {"email": "owner-admin", "password": "mypassword1"})
            self.assertEqual(len(self.call(again, "admin/students")["students"]), 1)
            self.call(again, "admin/account", {"name": "Owner", "email": "new-id", "old": "wrong"}, ok=400)
            self.call(again, "admin/account", {"name": "Owner", "email": "new-id", "old": "mypassword1", "new": "another-pass1"})
            self.call(A.app.test_client(), "login", {"email": "new-id", "password": "another-pass1"})
            self.call(s, "admin/account", {"name": "x", "email": "x-admin", "old": "password1"}, ok=403)

    @unittest.skipIf(db.URL, "uses its own SQLite file")
    def test_a_student_turned_admin_stays_admin(self):
        path = os.path.join(tempfile.mkdtemp(), "turned.db")
        with mock.patch.object(db, "PATH", path), mock.patch.object(db, "INSTANCE", pathlib.Path(path).parent):
            db.init()
            c, friend = self.make(), self.make()
            with A.app.app_context():
                db.run("INSERT INTO users(name,email,pw,role,must_change,created) VALUES('Admin','admin@local.app','x','admin',1,'2026')")
                db.run("UPDATE users SET role='admin' WHERE id=?", c.uid)
            A.ensure_admin()
            again = A.app.test_client()
            me = self.call(again, "login", {"email": c.email, "password": "password1"})
            self.assertEqual(me["user"]["role"], "admin")
            self.assertEqual([x["email"] for x in self.call(again, "admin/students")["students"]], [friend.email])
            self.assertEqual(self.call(friend, "friends")["people"], [])
            with A.app.app_context():
                self.assertIsNone(db.one("SELECT 1 FROM users WHERE email='admin@local.app'"))

    @unittest.skipIf(db.URL, "uses its own SQLite file")
    def test_clear_students(self):
        path = os.path.join(tempfile.mkdtemp(), "clear.db")
        with mock.patch.object(db, "PATH", path), mock.patch.object(db, "INSTANCE", pathlib.Path(path).parent):
            db.init()
            a, b = self.make("KIET"), self.make("KIET")
            self.call(a, f"chat/{b.uid}", {"text": "hello there"})
            self.call(b, f"chat/{a.uid}/report", {"reason": "rude"})
            with A.app.app_context():
                A.set_admin("Owner", "owner-admin", "mypassword1")
                db.run("INSERT INTO videos(id,title) VALUES('v','keep')")
            con = db.connect()
            clear_students.clear(con)
            left = {r[0]: con.execute(f"SELECT COUNT(*) FROM {r[0]}").fetchone()[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            con.close()
            self.assertEqual({k: n for k, n in left.items() if n}, {"users": 1, "videos": 1})
            self.assertNotIn(a.email.encode(), pathlib.Path(path).read_bytes())
            new = self.make("KIET")                       # gets a number that was used before
            self.assertIn(new.uid, (a.uid, b.uid, b.uid + 2))
            self.assertIsNone(self.call(a, "me")["user"])
            self.assertIsNone(self.call(b, "me")["user"])
            self.call(A.app.test_client(), "login", {"email": "owner-admin", "password": "mypassword1"})

    @unittest.skipIf(db.URL, "uses its own SQLite file")
    def test_admin_login_from_the_settings(self):
        path = os.path.join(tempfile.mkdtemp(), "settings.db")
        login = lambda pw, ok: self.call(A.app.test_client(), "login", {"email": "boss-1", "password": pw}, ok=ok)
        with mock.patch.object(db, "PATH", path), mock.patch.dict(os.environ, {"ADMIN_EMAIL": "Boss-1", "ADMIN_PASSWORD": "first-pass1"}):
            db.init()
            A.ensure_admin()
            boss = A.app.test_client()
            self.assertEqual(self.call(boss, "login", {"email": "boss-1", "password": "first-pass1"})["user"]["role"], "admin")
            self.call(boss, "password", {"old": "first-pass1", "new": "own-choice1"})
            A.ensure_admin()                       # the same settings never undo a password chosen in the app
            login("own-choice1", 200)
            os.environ["ADMIN_PASSWORD"] = "second-pass1"
            A.ensure_admin()
            login("second-pass1", 200)
            login("own-choice1", 401)
            os.environ["ADMIN_PASSWORD"] = "short"
            A.ensure_admin()
            login("second-pass1", 200)

    def test_online_refresh_runs_once_in_a_period(self):
        c = A.app.test_client()
        with mock.patch.object(feeds, "fetch_all", return_value=[]) as videos, mock.patch.object(circulars, "fetch", return_value=[]) as aktu:
            self.call(c, "refresh")
            self.assertEqual(videos.call_count, 0)     # on a laptop a background thread does this
            with mock.patch.object(A, "ONLINE", True):
                self.call(c, "refresh")
                self.call(c, "refresh")
            self.assertEqual((videos.call_count, aktu.call_count), (1, 1))

    def test_online_reads_the_real_address(self):
        with A.app.test_request_context(headers={"X-Forwarded-For": "1.2.3.4, 5.6.7.8"}, environ_base={"REMOTE_ADDR": "9.9.9.9"}):
            self.assertEqual(A.visitor(), "9.9.9.9")
            with mock.patch.object(A, "ONLINE", True):
                self.assertEqual(A.visitor(), "1.2.3.4")

    def test_online_without_a_database_says_so(self):
        code = "import app; r = app.app.test_client().get('/'); print(r.status_code, 'not connected' in r.text)"
        env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "POSTGRES_URL", "APP_DB")}
        out = subprocess.run([sys.executable, "-c", code], cwd=pathlib.Path(A.__file__).parent, env={**env, "VERCEL": "1"}, capture_output=True, text=True)
        self.assertEqual(out.stdout.split(), ["503", "True"], out.stderr)

    def test_delete_account(self):
        c = self.make()
        self.call(c, "account", {"password": "bad"}, "DELETE", ok=400)
        self.call(c, "account", {"password": "password1"}, "DELETE")
        self.call(A.app.test_client(), "login", {"email": c.email, "password": "password1"}, ok=401)


class Engine(unittest.TestCase):
    def test_paper_ranking(self):
        paper = lambda s, *q: {"code": "BCS1", "s": s, "q": list(q)}
        rows = pyq.rank([[1, "often"], [1, "once"], [2, "old"], [2, "never"]], [paper(2024, [0, 7]), paper(2023, [0, 7], [1, 7]), paper(2017, [0, 7], [2, 7])])
        self.assertEqual([r["title"] for r in rows], ["often", "once", "old"])
        self.assertEqual(rows[0]["papers"], 3)
        t = pyq.backtest()
        self.assertGreater(t["came"], t["usual"])

    def test_paper_data(self):
        for key, s in pyq.SUBJECTS.items():
            self.assertIn(key, SUBJECTS)
            for p in s["papers"]:
                self.assertRegex(p["file"], r"^[A-Za-z0-9_.()%&,+' -]+$")
                self.assertTrue(pyq.FIRST <= p["s"] <= pyq.LAST)
                self.assertTrue(all(len(q) == 2 and all(isinstance(x, int) for x in q) for q in p["q"]))
            for t, text, places in s["ask"]:
                self.assertTrue(t < len(s["topics"]) and 3 < len(text) <= 100 and places, (key, text))
                self.assertTrue(all(p < len(s["papers"]) and 1 <= m <= 15 for p, m in places), (key, text))
        self.assertTrue(all(new in SUBJECTS and old in pyq.SUBJECTS for new, old in pyq.LIKE.items()))

    def test_bkt_direction(self):
        for p in (0.1, 0.5, 0.9):
            for d in (1, 2, 3):
                self.assertGreater(knowledge.posterior(p, True, d), p)
                self.assertLess(knowledge.posterior(p, False, d), p)

    def test_nearest_exam_comes_first(self):
        w, state = goal_weights(goal_groups("semester", 5, ["DBMS", "WT", "DAA"])), {t: 0.1 for t in TOPICS}
        on = lambda n: TODAY + dt.timedelta(days=n)
        exams = {"DBMS": on(60), "WT": on(20), "DAA": on(40)}
        plan = planner.build(state, w, [], 3, TODAY, None, exams=exams)
        must = [i for i in plan["items"] if not i["optional"]]
        goal = [i for i in must if i["kind"] == "goal"]
        seen = list(dict.fromkeys(i["topic"].split(".")[0] for i in goal))
        self.assertEqual(seen, ["WT", "DAA", "DBMS"])
        for k, i in enumerate(must):
            for p in TOPICS[i["topic"]]["prereqs"]:
                self.assertIn(p, [x["topic"] for x in must[:k]])
        for i in goal:
            self.assertLess(i["end"], exams[i["topic"].split(".")[0]].isoformat())
        tight = planner.build(state, w, [], 1, TODAY, on(30), exams={"WT": on(3), "DAA": on(12)})        # DBMS uses the common date
        must = [i for i in tight["items"] if not i["optional"]]
        self.assertGreater(tight["skipped"], 0)
        self.assertEqual({i["topic"].split(".")[0] for i in must if i["kind"] == "goal"}, {"WT", "DAA", "DBMS"})
        for i in must:
            if i["exam"]:
                self.assertLess(i["end"], i["exam"])

    def test_plan_respects_prerequisites(self):
        w = goal_weights(goal_groups("gate"))
        state = {t: 0.1 for t in TOPICS}
        plan = planner.build(state, w, [], 3, TODAY, TODAY + dt.timedelta(days=60))
        order = [i["topic"] for i in plan["items"] if not i["optional"]]
        for i, t in enumerate(order):
            for p in TOPICS[t]["prereqs"]:
                self.assertIn(p, order[:i])

    def test_resources_for_every_topic(self):
        for t in TOPICS:
            for lang in ("hi", "en", "any"):
                self.assertGreaterEqual(len(recommender.recommend(t, {"language": lang, "format": ""}, 0.3)), 1, t)

    def test_colleges(self):
        same = {A.match_college(x) for x in ("IET Lucknow", "iet", "Institute of Engineering and Technology (IET), Lucknow")}
        self.assertEqual(len(same), 1)
        self.assertEqual(A.match_college("My Own College"), "My Own College")
        self.assertGreater(len(A.COLLEGES), 770)
        self.assertEqual(len({A.college_key(x) for x in A.COLLEGES}), len(A.COLLEGES))


if __name__ == "__main__":
    unittest.main()
