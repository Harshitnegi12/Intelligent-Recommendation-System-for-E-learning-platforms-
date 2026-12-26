"""Fills an EMPTY database with sample students, so the app can be shown in a presentation.
Used by run-demo; it never touches your real database (instance/app.db)."""
import datetime as dt
import os
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("APP_DB", str(ROOT / "instance" / "demo.db"))
os.environ.update(APP_DEMO="1", ADMIN_EMAIL="admin@demo.app", ADMIN_PASSWORD="admin12345", NO_FEEDS=os.environ.get("NO_FEEDS", "0"))
import app as A     # noqa: E402
import db           # noqa: E402

IET = "Institute of Engineering and Technology (IET), Lucknow"
PEOPLE = [("Demo Student", "demo@student.app", IET, 5, "semester", 49, True), ("Riya (sample)", "riya@student.app", IET, 5, "semester", 99, True),
          ("Aman (sample)", "aman@student.app", IET, 5, "skill", 12, False), ("Neha (sample)", "neha@student.app", IET, 7, "gate", 29, True),
          ("Kabir (sample)", "kabir@student.app", IET, 3, "skill", 4, False)]

PAPERS = {5: ["DBMS", "WT", "DAA", "OOSD", "ML", "COI"], 3: ["DS", "COA", "DM", "M4", "TC", "PY"], 7: ["AI", "CC", "RER"]}


def call(c, path, data, day=None):
    r = c.post("/api/" + path, json=data, headers={"X-App": "1", "X-Date": (day or dt.date.today()).isoformat()})
    if r.status_code != 200:
        raise SystemExit(f"{path}: {r.status_code} {r.get_json()}")
    return r.get_json()


def main():
    rng = random.Random(3)
    with A.app.app_context():
        if db.one("SELECT 1 FROM users WHERE role='student'"):
            print("Demo data is already there.")
            return
    for name, email, college, sem, goal, streak, today_done in PEOPLE:
        c = A.app.test_client()
        call(c, "signup", {"name": name, "email": email, "password": "demo12345"})
        with A.app.app_context():       # approved, as the admin would do
            db.run("UPDATE users SET approved=1, active=1 WHERE email=?", email)
            db.get().commit()
        uid = call(c, "login", {"email": email, "password": "demo12345"})["user"]["id"]
        call(c, "student", {"name": name, "college": college, "semester": sem, "branch": "CSE", "share": True, "show_to": "college", "roll": f"22002901000{len(name):02d}", "papers": PAPERS.get(sem, []), "interests": ["aiml", "web"],
                            "city": "Lucknow", "living": "hostel", "section": "B", "career": "job", "cgpa": 7.4, "grad_year": dt.date.today().year + 4 - (sem + 1) // 2,
                            "skills": {"c": 2, "html": 2, "git": 1}, "backlogs": ["COA", "M1"] if sem == 5 else [],
                            "extra": {"start": "week", "trouble": ["time", "important"], "distract": ["phone"], "device": ["phone", "laptop"], "net": "good", "companies": ["service", "product"]}})
        subs = {5: ["DBMS", "WT", "DAA"], 3: ["DS", "COA", "DM"]}.get(sem, [])
        groups = A.goal_groups(goal, sem, subs, "dsa" if sem == 3 else "aiml")
        call(c, "goal", {"goal": goal, "subjects": subs, "track": "dsa" if sem == 3 else "aiml", "hours": 2, "language": "hi", "best_time": ["evening", "night"], "session": 45, "target": "good",
                         "study_days": list(range(7)), "difficulty": ["time", "exam"], "hard": ["DBMS"],
                         "exam_date": (dt.date.today() + dt.timedelta(days=40)).isoformat(),
                         "exam_dates": {k: (dt.date.today() + dt.timedelta(days=30 + 4 * i)).isoformat() for i, k in enumerate(subs)}, "ratings": {g["id"]: rng.choice([0, 1, 1, 2]) for g in groups}})
        with A.app.app_context():      # past study days; today is left for the live demo
            for back in range(streak, 0, -1):
                d = (dt.date.today() - dt.timedelta(days=back)).isoformat()
                db.run("INSERT INTO day_target VALUES(?,?,?)", uid, d, 7200)
                db.run("INSERT INTO study(user_id,day,seconds,topic,source) VALUES(?,?,?,?,?)", uid, d, rng.randint(120, 215) * 60, None, "manual")
        q = call(c, "quiz/start", {})
        while True:
            qid = q["question"]["id"]
            right = rng.random() < 0.6
            r = call(c, "quiz/answer", {"quiz": q["quiz"], "question": qid, "choice": A.QUESTIONS[qid]["correct"] if right else None})
            if r.get("finished"):
                break
            q = {**r, "quiz": q["quiz"]}
        if email != "demo@student.app" and today_done:
            call(c, "study", {"minutes": 125})         # completes a 100 or 30 day streak and tells classmates
        first = A.SUBJECTS[{5: "WT", 3: "PL", 7: "DM"}[sem]]["topics"][0]
        z = call(c, "quiz/start", {"topic": first})
        while True:
            qid = z["question"]["id"]
            r = call(c, "quiz/answer", {"quiz": z["quiz"], "question": qid, "choice": A.QUESTIONS[qid]["correct"]})
            if r.get("finished"):
                break
            z = {**r, "quiz": z["quiz"]}
    with A.app.app_context():      # a short sample chat
        ids = {r["email"]: r["id"] for r in db.all("SELECT id,email FROM users")}
        for who, to, said in [("riya", "demo", "Hi! Did you finish DBMS unit 3?"), ("demo", "riya", "Almost. BCNF is left."), ("riya", "demo", "The GateWay one shot is good for it. Want my notes?")]:
            db.run("INSERT INTO dm(sender,receiver,body,ts) VALUES(?,?,?,?)", ids[who + "@student.app"], ids[to + "@student.app"], said, A.now())
        db.run("DELETE FROM notifications WHERE kind='join' AND user_id IN (SELECT id FROM users WHERE role='admin')")
    call(A.app.test_client(), "signup", {"name": "Ishaan (sample)", "email": "ishaan@student.app", "password": "demo12345"})      # waits for the admin
    print("Demo students added.")


if __name__ == "__main__":
    main()
    if "--serve" in sys.argv:
        if os.environ.get("NO_FEEDS") != "1":
            A.feeds.start(A.save_feed)
            A.circulars.start(A.save_circulars)
        port = int(os.environ.get("PORT", "5000"))
        A.serve(port, "Sample student: demo@student.app / demo12345\nSample admin: admin@demo.app / admin12345\n\n")
