# Intelligent Recommendation System for E-Learning Platforms

A full-stack AI web app for AKTU CSE students. A new student answers 18 short screens of questions about college, studies, skills, routine and goal. The AI finds the gaps with a short quiz, builds a dated roadmap for a **semester exam**, a **skill** or **GATE**, and recommends free videos, notes and practice sites for each unit.

![Home page with the next stop on the roadmap](docs/home.jpg)

| Choose your subjects | Syllabus | Chat |
|---|---|---|
| ![AKTU papers for one branch and semester](docs/subjects.jpg) | ![Units of one paper](docs/syllabus.jpg) | ![Two students talking](docs/chat.jpg) |

Names in the pictures are sample students.

## Run it

Needs Python 3.11 or newer. In VS Code: File > Open Folder > this folder, then Terminal > New Terminal. Any terminal works.

    py app.py       the real app, starts empty
    py demo.py      the same app with sample students, for a presentation

The first run installs the two packages by itself and needs internet. To install them yourself: `py -m pip install -r requirements.txt`.

Open the link it prints (http://localhost:5000, or the next free number if 5000 is busy) and keep the terminal open while you use the app. Press Ctrl+C to stop. On Mac or Linux write `python3` instead of `py`.

Nothing here needs admin rights or changes a Windows setting. The app listens only on your own computer (127.0.0.1).

| | Login |
|---|---|
| Demo student | demo@student.app / demo12345 |
| Demo admin | admin@demo.app / admin12345 |
| Real admin | run `py make_admin.py` in the terminal and choose your own ID and password. The website has no page for this. |

## New accounts

A student signs up with an email address (Gmail) and a password of their own. The admin gets a notification and approves or refuses the account on the Students page. Only after that can the student log in. On the same page the admin can block a student from logging in, allow it again, or delete the account.

A student who forgets the password asks the admin, who gives a reset code from the Students page.

### Email OTP (optional, switched off)

The code for email OTP is ready: a 6-digit code at sign-up and for a forgotten or changed password. To switch it on, run `py setup_email.py`. It asks for a Gmail address and its App password, sends a test email and saves both in `.env`, which never goes to GitHub. Then start the app again. The admin still approves new accounts. `py demo.py` never sends an email.

## Features

- Sign up with admin approval, log in, reset code from the admin, optional email OTP, change password, delete account
- Starting questions, one small screen at a time: name and contact, college, year and branch, CGPA and backlogs, skills, career aim, study days and hours, learning style, goal, papers, levels, exam date, privacy. Saved while typing, and each part can be edited later from Profile
- A metro-map interface: every subject has a line colour, every unit is a stop. Works on phone and laptop. A button on every page switches between day and night mode, and the browser remembers it
- Adaptive AI quiz, skill gaps, dated roadmap, revision reminders
- Lecture library: about 3,100 videos from GateWay Classes, Multi Atoms and Multi Atoms Plus (list taken from YouTube on 26 December 2026), searchable by subject and unit. New uploads are added automatically while the app is running
- Choose your subjects: AKTU's paper list for each branch and semester with electives, and back papers from any semester, found by old names too (Maths 1, M2, M4, Physics)
- Exam date for each subject and back paper: the nearest exam comes first in the roadmap and the daily plan, and both follow every changed date
- My subjects: open any subject and study it on its own, with its units, videos, quiz and most important questions
- Syllabus page: every paper unit by unit, with a link to AKTU's own PDF
- Old papers: 595 real AKTU papers of the last ten sessions (2016-17 to 2025-26). For each subject the AI shows the most important questions topic by topic, with the years and marks, puts your weak topics first if you want, and links every paper
- AKTU circulars: the newest list from the university's website, checked every 3 hours while the app runs, with a notification for exam, result and form notices
- Classmates and chat: students of one college can message each other. Each student decides who sees their profile (college, own class, nobody) and can block or report. Phone, email, roll number, marks and back papers are never shown to other students
- YouTube player inside the app: full screen, speed, next video, resume from where you stopped
- Study timer, manual entry and video time count towards the daily target and streak
- Popups and a notification centre: new videos, classmates joining, 7/30/50/100-day streaks, completed units, subjects and skills
- AI mentor chat in Hinglish or English
- AI insights page that shows why the system decided something
- Admin: own ID and password (`make_admin.py`), approve, block or delete students, reset codes, help requests, videos, announcements

## What the answers change

| Answer | Effect |
|---|---|
| CGPA, skills, backlogs, own rating, free text | Starting level of every unit, before the quiz |
| "Hard for me", backlog papers | More weight in the roadmap, with the reason shown |
| Study days and hours | Dates in the roadmap; rest days never break the streak |
| Exam date and aim (clear, score well, topper) | What fits, and when a unit counts as known |
| Language, format, biggest problem | Order of videos and notes, one-shots first, easier start, sooner revision |
| Best time and sitting length | Reminder inside the app, timer break, mentor's advice |
| Career aim and interests | One small side step on Home, new-video notifications |

City, section, roll number, gender and where the student stays are only stored on the profile.

## Put it online (Vercel)

The code is ready for Vercel. Your own data on the laptop is never uploaded; the online app starts with an empty database.

1. In Vercel: Add New > Project, import this GitHub repository.
2. Before Deploy, open Environment Variables and add `ADMIN_EMAIL` and `ADMIN_PASSWORD`: the ID and password you want for the admin. The website has no page for this.
3. Deploy. The page says that the database is not connected yet. That is right.
4. In the project open Storage, create a **Neon** Postgres database in Singapore and connect it to the project. Then Deployments > Redeploy.

To change the admin login later, change the two variables and redeploy. For email OTP (optional) add `SMTP_USER` (the Gmail address), `SMTP_PASS` (its App password) and `EMAIL_OTP` with the value `1` the same way. Every push to GitHub updates the website.

## Where the AI is

| Part | Method | File |
|---|---|---|
| What the student knows | Bayesian Knowledge Tracing over a prerequisite graph | `engine/knowledge.py` |
| Which question to ask next | Expected information gain (entropy) | `engine/quiz.py` |
| Roadmap | Gap and time scoring with prerequisite (topological) order | `engine/planner.py` |
| Which resource to show | TF-IDF similarity plus online logistic regression trained by likes and dislikes | `engine/recommender.py` |
| Subject and unit of a lecture | Rules that read the lecture title, plus topic matching | `engine/library.py` |
| Most important topics from old papers | Topic matching by rules and TF-IDF closeness, then expected marks with newer papers counting more | `engine/pyq.py`, `tools/read_papers.py` |
| Understanding chat | TF-IDF character n-grams plus softmax (logistic) regression; topic matching | `engine/ml.py`, `engine/language.py`, `engine/mentor.py` |

`python tools/evaluate.py` compares it with simple alternatives on 400 **simulated** students. Say "simulated" when you present these numbers.

## Tech

Flask REST API, SQLite on a laptop or Postgres online, and plain HTML, CSS and JavaScript. The machine learning (TF-IDF, softmax regression, online logistic regression, Bayesian Knowledge Tracing) is written from scratch in plain Python in `engine/`, so Flask and the Waitress web server are the only packages to install on a laptop and nothing depends on compiled files that Windows may block. Tests: `python -m unittest discover tests`

    app.py        API, accounts, streak, notifications, admin
    demo.py       the app with sample students
    make_admin.py  makes the admin account, or sets a new ID and password for it
    setup_email.py  optional: connects the Gmail account that sends the OTP
    clear_students.py  deletes every student account, after asking
    packages.py   installs Flask and Waitress on the first run
    db.py         database tables (SQLite, or Postgres when DATABASE_URL is set)
    pg.py         connection to Postgres, only used online
    circulars.py  reads the newest circulars from AKTU's public list
    feeds.py      finds new uploads from the YouTube channels in data/channels.json
    engine/       the AI
    data/         syllabus, questions, resources, goals (plain files, easy to edit)
    static/       frontend
    tools/        demo data and evaluation

## Data sources and limits

- 1st year: the AKTU 2026-27 scheme as listed by inspirenignite.com. 2nd to 4th year: AKTU BCS-series syllabus PDFs (2023-24 to 2025-26). Check against your own college's copy, because electives and autonomous colleges differ.
- Not included: labs, projects and some open electives.
- Paper lists for semesters 5 to 8 of Data Science, Cyber Security, AI, IoT and Other are partly the closest official list. The app says so on those screens.
- Colleges: AKTU's own "Know Your College" list for 2026-27, read on 26 December 2026, plus a few older engineering colleges. A college that is missing can be typed.
- Old papers: read on 26 December 2026 from aktuquestionpaper.com, which is not AKTU's website. This project does not copy papers. It keeps the topic and marks of each question, about 1,950 important questions reworded in short words, and a link to the page of each paper. Similar questions were grouped by the program, so a group can hold questions that differ a little. 120 papers are scans, so their reading has more mistakes. About one question in six had no clear topic and is not counted. Few papers exist for new subjects, and the app says so. New subjects without papers use the old subject they replaced, and four subjects have no paper at all.
- Check of the ranking: with the newest session hidden, 71% of its top 6 topics came in those papers, against 62% for topics picked without ranking. It helps to decide the order. It does not tell what can be skipped.
- GATE weights are planning estimates, except General Aptitude (15 marks). Quiz questions and study hours per unit were written for this project and are not official.
- The lecture library is matched to units from video titles, so a few videos can land in the wrong unit. About 1,450 are matched to an exact unit; other branches and exam updates are under "Other branches and updates". Videos belong to their channels and play from YouTube.
- Playlists cover whole subjects. For one exact unit there is also a YouTube search link, which opens YouTube.
- For public use, get students' consent for the details you collect. While email OTP is off, nothing checks that an email address really belongs to the student, so approve only people you know. A student types their own college, so classmates see only a first name, class and progress, and each student can hide even that.
