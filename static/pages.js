"use strict";
const P = {};
const go = (r) => { location.hash = "#/" + r; };
const head = (title, sub) => h("div", { class: "head" }, h("h1", { tabindex: -1 }, title), sub && h("p", { class: "soft" }, sub));
const opts = async () => S.options ||= await api("options");
const TYPE = { video: "Video", notes: "Notes", practice: "Practice", course: "Course" }, LANG = { hi: "Hindi", en: "English" };
const TYPE_ICON = { video: "videos", notes: "book", practice: "edit", course: "cap" };
P.details = async () => go("setup/me");
P.goal = async () => go("setup/goal");

// ---------- before login ----------
function routeMap() {     // three routes leave from "You are here"
  const way = (d, c) => svg("path", { d, fill: "none", stroke: c, "stroke-width": 17, "stroke-linejoin": "round" });
  const stop = (x, y, c) => svg("circle", { cx: x, cy: y, r: 11, fill: "#fff", stroke: c, "stroke-width": 6 });
  const say = (x, y, t, a = "start") => { const e = svg("text", { x, y, "text-anchor": a }); e.textContent = t; return e; };
  const train = buddy("happy"); for (const [k, v] of Object.entries({ x: 178, y: 62, width: 128, height: 128 })) train.setAttribute(k, v);
  return svg("svg", { viewBox: "0 0 640 400", "aria-hidden": "true", preserveAspectRatio: "xMidYMid slice" },
    way("M-20 200H242L352 90H660", "#1f4fe0"), way("M-20 218H660", "#e5392f"), way("M-20 236H242L352 346H660", "#0a7a4b"),
    stop(60, 218, "#17181c"), stop(140, 218, "#17181c"), stop(430, 90, "#1f4fe0"), stop(560, 90, "#1f4fe0"), stop(430, 218, "#e5392f"), stop(560, 218, "#e5392f"), stop(430, 346, "#0a7a4b"), stop(560, 346, "#0a7a4b"),
    svg("circle", { cx: 242, cy: 218, r: 25, fill: "#fff", stroke: "#17181c", "stroke-width": 9 }), train,
    say(242, 276, "You", "middle"), say(20, 270, "Your level"), say(400, 60, "DBMS"), say(520, 60, "Exam day"), say(400, 188, "Projects"), say(520, 188, "Placement"), say(400, 316, "Algorithms"), say(530, 316, "GATE"));
}
function gate(content) {
  document.getElementById("app").replaceChildren(h("div", { class: "gate" },
    h("section", { class: "poster" }, h("div", {}, h("h1", {}, "Know your next stop."), h("p", {}, "Tell us your college, your papers and your goal. The AI finds what you miss and draws your route, with free videos at every stop.")), routeMap(),
      h("div", {}, h("b", {}, "Intelligent Recommendation System for ", h("span", { style: "white-space:nowrap" }, "E-Learning"), " Platforms"), h("div", {}, "For AKTU CSE students"))),
    h("section", { class: "auth", id: "main" }, themeButton(), h("div", { class: "stack lg" }, content))));
}
const email = (v, label = "Email") => field(label, h("input", { name: "email", type: "email", autocomplete: "email", required: true, value: v || "" }));
const loginId = (v, label = "Email", hint = "") => field(label, h("input", { name: "email", autocomplete: "username", autocapitalize: "none", spellcheck: false, required: true, maxlength: 120, value: v || "" }), hint);
const pass = (label, name = "password", ac = "current-password", hint) => {
  const i = h("input", { name, type: "password", autocomplete: ac, required: true });
  return h("div", { class: "tight" }, field(label, i, hint), h("label", { class: "check small" }, h("input", { type: "checkbox", onchange: (e) => { i.type = e.target.checked ? "text" : "password"; } }), "Show password"));
};
const signedIn = (d) => { S.me = d; S.lastNote = 0; history.replaceState(null, "", "#/"); boot(); };

P.login = () => gate([h("h2", {}, "Welcome back"),
  form([loginId("", "Email or ID"), pass("Password")], "Log in", async (f) => signedIn(await api("login", f)), h("a", { href: "#/forgot" }, "Forgot password?")),
  h("div", { class: "card field stack" }, h("h3", {}, "First time here?"), h("p", {}, "Make an account. Metro asks a few questions and builds a plan only for you."), h("a", { class: "btn sun", href: "#/signup" }, "Create my account")),
  S.me.demo && h("details", {}, h("summary", {}, "Showing this to someone? Open a sample account"), h("div", { class: "row" },
    [["Sample student", "demo@student.app", "demo12345"], ["Sample admin", "admin@demo.app", "admin12345"]].map(([t, e, p]) => h("button", { class: "btn small", onclick: async () => { try { signedIn(await api("login", { email: e, password: p })); } catch (x) { toast(x.message); } } }, t))))]);
const signedUp = (d) => { S.me.verify = d.verify; S.me.waiting = d.waiting; go(d.verify ? "verify" : "waiting"); };
P.waiting = () => {
  if (!S.me.waiting) return go("login");
  gate([h("h2", {}, "Waiting for approval"), h("p", { class: "note good" }, "Your request has reached the admin. You can log in as soon as the admin approves it."),
    h("div", { class: "card field stack" }, h("p", {}, "Then log in with ", h("b", { style: "overflow-wrap:anywhere" }, S.me.waiting), " and the password you just chose. Please remember that password.")),
    h("a", { class: "btn main", href: "#/login" }, "Go to log in")]);
};
P.signup = () => gate([h("h2", {}, "Create your account"), h("p", { class: "soft" }, "The admin approves every new account. After that you can log in."),
  form([field("Your name", h("input", { name: "name", autocomplete: "name", required: true, maxlength: 80 })), email("", "Your Gmail"), pass("Choose a password", "password", "new-password", "At least 8 characters. Remember it, you will log in with it.")],
    "Create account", async (f) => signedUp(await api("signup", f))),
  S.me.email_ready && h("p", { class: "soft small" }, "We send a 6-digit code (OTP) to this email, to check that it is yours."),
  h("p", {}, "Already have an account? ", h("a", { href: "#/login" }, "Log in"))]);
P.verify = () => {
  if (!S.me.verify) return go("signup");
  const again = h("button", { class: "btn small", onclick: async () => { again.disabled = true; try { await api("signup/again", {}); toast("A new code is on its way. The old one no longer works."); } catch (e) { toast(e.message); } again.disabled = false; } }, "Send a new code");
  gate([h("h2", {}, "Check your email"), h("p", { class: "note good" }, `We sent a 6-digit code to ${S.me.verify}. It works for 10 minutes. Look in spam too.`),
    form([field("Code (OTP)", h("input", { name: "code", inputmode: "numeric", autocomplete: "one-time-code", maxlength: 12, required: true }))], "Create my account", async (f) => signedUp(await api("signup/verify", f))),
    h("div", { class: "row" }, again, h("a", { href: "#/signup" }, "Use another email"))]);
};
P.forgot = () => !S.me.email_ready ? gate([h("h2", {}, "Forgot your password?"), h("p", { class: "soft" }, "The admin checks who you are and gives you a reset code. With it you choose a new password."),
  h("div", { class: "row" }, h("a", { class: "btn main", href: "#/ask" }, "Ask the admin for a code"), h("a", { class: "btn", href: "#/reset" }, "I have a code")),
  h("a", { href: "#/login" }, "Back to log in")]) : gate([h("h2", {}, "Reset your password"), h("p", { class: "soft" }, "We will send a 6-digit code (OTP) to your email. It works for 10 minutes."),
  form([loginId("", "Email or ID")], "Send code", async (f) => { const d = await api("forgot", f); S.resetEmail = f.email; S.mail = d.email_ready; go("reset"); }),
  h("div", { class: "card field tight" }, h("h3", {}, "No access to your email?"), h("p", { class: "soft small" }, "The admin can check who you are and give you a reset code."), h("a", { href: "#/ask" }, "Ask the admin for help")),
  h("a", { href: "#/login" }, "Back to log in")]);
P.reset = () => gate([h("h2", {}, "Enter your code"),
  S.resetEmail && h("p", { class: S.mail ? "note good" : "note warn" }, S.mail ? `If ${S.resetEmail} has an account, a code is on its way. Check spam too.` : "The app cannot send emails yet. Ask the admin for a code."),
  form([loginId(S.resetEmail, "Email or ID"), field("Code", h("input", { name: "code", autocomplete: "one-time-code", required: true }), S.me.email_ready ? "The OTP from your email, or the code from the admin" : "The code the admin gave you"), pass("New password", "password", "new-password", "At least 8 characters")],
    "Save new password", async (f) => signedIn(await api("reset", f))),
  h("div", { class: "row" }, S.me.email_ready && h("a", { href: "#/forgot" }, "Send a new code"), h("a", { href: "#/ask" }, "Ask the admin"))]);
P.ask = () => gate([h("h2", {}, "Ask the admin"), h("p", { class: "soft" }, "Give details that match your account, so the admin can check it is you."),
  form([field("Your name", h("input", { name: "name", required: true })), email(S.resetEmail), field("College", h("input", { name: "college", required: true })),
    field("How can the admin reach you?", h("textarea", { name: "message", placeholder: "Phone number or roll number" }))], "Send request",
    async (f, el) => { await api("help/public", f); el.replaceWith(h("div", { class: "note good" }, "Sent. The admin will contact you with a reset code. ", h("a", { href: "#/reset" }, "I have a code"))); }),
  h("a", { href: "#/login" }, "Back to log in")]);

// ---------- quiz ----------
async function quizPage(main, tid) {
  const box = h("div", { class: "stack quiz", style: tid ? lineStyle(tid) : null });
  let q = await api("quiz/start", tid ? { topic: tid } : {}), mood = "happy", run = 0, shown = 0;
  const quiz = q.quiz;
  main.replaceChildren(head(tid ? "Unit check" : "Quick AI quiz", tid ? "Get most of these right and the unit is complete." : "Each answer decides the next question. Not sure? Say so, it makes your plan better."), box);
  const rail = (n, total) => { const x = Math.min(96, 4 + (n / total) * 92), b = buddy(mood); b.style.left = x + "%"; return h("div", { class: "rail", role: "img", "aria-label": `${n} of ${total} answered` }, h("i", { style: `width:${x}%` }), b); };
  const keys = (e) => { const b = box.querySelectorAll(".opt-btn")["1234".indexOf(e.key)]; if ("1234".includes(e.key) && b && !b.disabled && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) b.click(); };
  addEventListener("keydown", keys); S.stop = () => removeEventListener("keydown", keys);
  function show() {
    const cur = q.question, out = h("div", { "aria-live": "polite", class: "stack" }), line = h("div", {}, rail(q.number - 1, q.total));
    const buttons = [...cur.options.map((o, i) => h("button", { class: "opt-btn", "data-o": o, onclick: () => answer(o) }, h("b", { "aria-hidden": "true" }, "ABCD"[i]), h("span", {}, o))), h("button", { class: "opt-btn soft", onclick: () => answer(null) }, "I don't know this yet")];
    box.replaceChildren(line, h("div", { class: "row between" }, h("span", { class: "soft" }, `${cur.subject}: ${cur.topic}`), h("span", { class: "tag" }, ["", "Easy", "Medium", "Hard"][cur.difficulty])),
      h("h2", { tabindex: -1, id: "question" }, cur.text), h("div", { class: "stack", style: "gap:10px" }, buttons), out);
    if (shown++) document.getElementById("question").focus({ preventScroll: true });
    async function answer(choice) {
      buttons.forEach((b) => { b.disabled = true; });
      let r; try { r = await api("quiz/answer", { quiz, question: cur.id, choice }); } catch (e) { out.replaceChildren(h("p", { class: "note bad" }, e.message)); buttons.forEach((b) => { b.disabled = false; }); return; }
      buttons.forEach((b) => { if (b.dataset.o === r.answer) b.classList.add("right"); else if (choice !== null && b.dataset.o === choice) b.classList.add("wrong"); });
      run = r.correct ? run + 1 : 0; mood = r.correct ? "wow" : choice === null ? "think" : "sad"; line.replaceChildren(rail(q.number, q.total)); mood = "happy";
      const next = h("button", { class: "btn main", onclick: () => { if (r.finished) finish(r.result); else { q = r; show(); } } }, r.finished ? "See result" : "Next question");
      out.replaceChildren(h("div", { class: "note " + (r.correct ? "good" : choice === null ? "" : "bad") }, h("b", {}, r.correct ? (run > 2 ? `Correct, ${run} in a row!` : "Correct!") : choice === null ? `No problem. The answer is: ${r.answer}` : `Not this time. The answer is: ${r.answer}`),
        h("p", { class: "small num" }, `AI estimate for ${cur.topic}: ${pct(r.before)} to ${pct(r.after)}`)), h("div", {}, next));
      next.focus();
    }
  }
  function finish(r) {
    const level = r.kind === "level", good = level || r.passed;
    if (level) S.me.profile.quiz_done = 1;
    if (good) party();
    box.replaceChildren(h("div", { class: "row", style: "gap:26px" }, h("div", { style: "width:120px" }, buddy(good ? "wow" : "think")), ring(r.score / r.total, `${r.score}/${r.total}`, "correct")),
      h("h2", {}, level ? "Your route is ready" : r.passed ? "Unit complete!" : "Almost there"),
      h("p", {}, level ? "It puts your gaps first and skips what you already know." : r.passed ? `Estimated level ${pct(r.mastery)}. Revise it on ${day(r.review_on)}, I will remind you.` : `Estimated level ${pct(r.mastery)}. The videos for this unit are now easier. Watch one more and try again.`),
      h("div", { class: "row" }, level ? [h("a", { class: "btn main", href: "#/" }, "Start with today's stop"), h("a", { class: "btn", href: "#/roadmap" }, "See the full map")] : r.passed ? h("a", { class: "btn main", href: "#/" }, "Go to the next stop") : h("a", { class: "btn main", href: "#/topic/" + r.topic }, "See easier videos")));
    pollNotes();
  }
  show();
}
P.quiz = (main) => quizPage(main);
P.check = (main, tid) => quizPage(main, tid);

// ---------- resource cards ----------
function picture(o) {      // o: href, out, thumb, tid, label, kind, seen (0 to 1), len
  const img = o.thumb && h("img", { src: `https://i.ytimg.com/vi/${o.thumb}/mqdefault.jpg`, alt: "", loading: "lazy", onerror: (e) => e.target.remove() });
  return h("a", { class: "pic", href: o.href, target: o.out ? "_blank" : null, rel: o.out ? "noopener" : null, style: lineStyle(o.tid), tabindex: -1, "aria-hidden": "true" },
    h("span", { class: "ph" }, icon(TYPE_ICON[o.kind || "video"]), h("span", {}, o.label)), img, !o.out && h("span", { class: "play" }, icon("play")), o.len && h("span", { class: "len num" }, o.len), o.seen ? h("span", { class: "seen" }, h("i", { style: `width:${pct(Math.min(1, o.seen))}` })) : null);
}
function resourceCard(r, tid, onVotes) {
  const out = !r.embed, href = out ? r.url : `#/watch/${encodeURIComponent(r.id)}/${tid}`;
  const vote = (v, name, label) => h("button", { class: "icon-btn" + (r.vote === v ? " on" : ""), "aria-label": `${label}: ${r.title}`, "aria-pressed": r.vote === v, title: label, onclick: async () => {
    try { const d = await api("feedback", { topic: tid, resource: r.id, value: r.vote === v ? 0 : v }); if (v === -1 && r.vote !== -1) toast("Removed. The AI will show less like this."); else if (r.vote !== v) toast("Thanks. The AI will show more like this."); onVotes(d.resources); } catch (e) { toast(e.message); } } }, icon(name));
  return h("article", { class: "vid" }, picture({ href, out, thumb: r.thumb, tid, label: r.provider, kind: r.type, seen: r.resume && r.resume.duration ? r.resume.position / r.resume.duration : 0 }),
    h("a", { class: "t", href, target: out ? "_blank" : null, rel: out ? "noopener" : null }, r.title),
    h("p", { class: "soft small" }, `${r.new ? "New, " : ""}${TYPE[r.type]} in ${LANG[r.lang]}, ${r.provider}`), h("p", { class: "small" }, "Why: " + r.why),
    r.resume && h("b", { class: "small num" }, `Continue from ${clock(r.resume.position)}`),
    onVotes && h("div", { class: "row", style: "gap:2px;margin-left:-10px" }, vote(1, "up", "Helpful"), vote(-1, "down", "Not for me")));
}
function resourceList(items, tid) {
  const box = h("div", { class: "vids" }); const draw = (x) => box.replaceChildren(...x.map((r) => resourceCard(r, tid, draw))); draw(items); return box;
}
const watchCard = (w) => { const href = `#/watch/${encodeURIComponent(w.id)}/${w.topic || ""}`; return h("article", { class: "vid" }, picture({ href, thumb: w.thumb, tid: w.topic, label: w.provider, seen: w.resume.duration ? w.resume.position / w.resume.duration : 0 }), h("a", { class: "t", href }, w.video_title || w.title), h("p", { class: "soft small num" }, `Continue from ${clock(w.resume.position)}`)); };
const newCard = (v) => { const href = `#/watch/${v.id}/${v.topic}`; return h("article", { class: "vid" }, picture({ href, thumb: v.id.replace(/^v-/, ""), tid: v.topic, label: v.provider }), h("a", { class: "t", href }, v.title), h("p", { class: "soft small" }, `${v.provider}, ${day(v.published)}. For ${v.topic_title}`)); };
const libraryCard = (v) => { const href = `#/watch/${v.id}/${v.topic || ""}`; return h("article", { class: "vid" }, picture({ href, thumb: v.id.replace(/^l-/, ""), tid: v.topic, label: v.provider, len: v.minutes ? hm(v.minutes * 60) : "" }), h("a", { class: "t", href }, v.title), h("p", { class: "soft small" }, `${v.provider}${v.playlist ? ", " + v.playlist : ""}`)); };

P.topic = async (main, tid) => {
  const d = await api("topic/" + tid), t = d.topic;
  main.replaceChildren(h("div", { style: lineStyle(tid) }, h("section", { class: "now", style: "margin-bottom:24px" }, h("div", { class: "row" }, h("span", { class: "tag" }, t.code && !["SKILL", "GATE"].includes(t.code) ? `${t.subject}, unit ${t.unit}` : t.subject), t.done && h("span", { class: "tag" }, "Completed")), h("h1", { tabindex: -1 }, t.title), h("p", {}, "Covers " + t.keywords.slice(0, 8).join(", ") + "."),
      h("div", { class: "row" }, h("a", { class: "btn sun", href: "#/check/" + tid }, t.done ? "Revision check" : "I studied this, test me"), timerButton(tid, true))),
    h("div", { class: "cols" }, h("section", {}, h("div", { class: "title-row" }, h("h2", {}, "Best for you"), d.library_count ? h("a", { href: "#/library/" + tid }, `All ${plural(d.library_count, "college lecture")}`) : ""), resourceList(d.resources, tid)),
      h("div", { class: "stack" }, h("section", { class: "card field stack" }, h("div", { class: "row", style: "gap:18px;flex-wrap:nowrap" }, ring(t.mastery, pct(t.mastery), "your level"), h("p", {}, t.done ? `Completed on ${day(t.done.done_on)}. Revise on ${day(t.done.review_on)}.` : `About ${t.hours} hours for a new student. You need less if you already know parts of it.`))),
        d.asked && d.asked.rows.length ? h("section", { class: "card field stack", style: "gap:8px" }, h("h2", {}, "Asked in old papers"), h("ul", { class: "came" }, d.asked.rows.map((r) => h("li", {}, r.title, h("span", { class: "soft small num" }, `${r.papers} of ${plural(d.asked.papers, "paper")}`)))), h("a", { href: "#/papers/" + d.asked.key }, "All important topics and papers")) : "",
        t.prereqs.length ? h("section", { class: "card field" }, h("h2", {}, "Know this first"), t.prereqs.map((x) => h("div", { class: "gap" }, h("a", { href: "#/topic/" + x.id }, x.title), bar(x.mastery, x.title), h("span", { class: "num" }, pct(x.mastery))))) : ""))));
};

// ---------- home ----------
function timerButton(tid, big) {
  const b = h("button", { class: big ? "btn ghost" : "btn" }, "Start timer");
  b.onclick = async () => { try { await api("timer", { action: "start", topic: tid }); toast("Timer started. Stop it from the Study log.", "study"); go("study"); } catch (e) { toast(e.message); } }; return b;
}
const weekStrip = (days) => h("div", { class: "week7" }, days.map((d) => h("div", { class: (d.met ? "met " : "") + (d.rest ? "rest " : "") + (d.today ? "today" : ""), role: "img", "aria-label": `${day(d.day, { weekday: "long" })}: ${d.met ? "target met" : d.rest ? "rest day" : hm(d.seconds)}` }, h("i", {}, d.met ? icon("check") : ""), day(d.day, { weekday: "short" }).slice(0, 2))));
P.today = async (main) => {
  const d = await api("dashboard"), s = d.stats, n = d.next, p = S.me.profile; setStreak(s.streak, s.met_today);
  const left = Math.max(0, s.target - s.today), hr = new Date().getHours(), hi = hr < 5 ? "Up late" : hr < 12 ? "Good morning" : hr < 17 ? "Good afternoon" : "Good evening";
  const plan = p.goal === "semester" ? `Semester ${p.semester} exam` : p.goal === "gate" ? "GATE CS" : p.track_name;
  main.replaceChildren(head(`${hi}, ${S.me.user.name.split(" ")[0]}`, `${plan}${d.plan.exams.length ? `. ${d.plan.exams[0].name}: ${daysLeft(d.plan.exams[0].date)}` : d.plan.days_left > 0 ? `, ${plural(d.plan.days_left, "day")} left` : ""}. ${s.rest_today ? "Today is your rest day. Anything you do is a bonus." : s.met_today ? "Today's target is done." : `Today: ${plural(d.sessions.count, "sitting")} of ${d.sessions.minutes} minutes.`}`),
    h("div", { class: "stack lg" },
    !d.papers_chosen && p.goal !== "gate" ? h("div", { class: "note warn row between" }, h("span", {}, `Choose your ${p.branch} subjects and back papers, so the plan and syllabus are right for you.`), h("a", { class: "btn small", href: "#/setup/papers" }, "Choose subjects")) :
    !d.onboarded && h("div", { class: "note warn row between" }, h("span", {}, "There are new questions about your studies. Your answers make this plan fit you."), h("a", { class: "btn small", href: "#/setup" }, "Answer them")),
    d.subjects.some((x) => x.in_plan && !x.asked) && h("div", { class: "note warn row between" }, h("span", {}, "Add the exam date of each subject. Your plan then puts the nearest exam first."), h("a", { class: "btn small", href: "#/subjects" }, "Add dates")),
    !d.quiz_done && h("div", { class: "note warn row between" }, h("span", {}, "Take the short AI quiz so your route starts at the right place."), h("a", { class: "btn small", href: "#/quiz" }, "Start quiz")),
    h("div", { class: "cols" }, h("div", { class: "stack lg" },
      n ? h("section", { class: "now", style: lineStyle(n.topic) }, buddy(s.rest_today ? "sleep" : s.met_today ? "wow" : "happy"), h("div", {}, h("span", { class: "tag" }, "Next stop")), h("h2", {}, n.title), h("p", {}, h("b", {}, `${n.subject}, about ${n.hours} h. `), n.why),
          h("div", { class: "row" }, h("a", { class: "btn sun", href: "#/topic/" + n.topic }, "Start learning"), timerButton(n.topic, true)),
          h("ol", { class: "track", "aria-label": "Coming up" }, [n, ...d.upcoming].map((x) => h("li", {}, h("a", { href: "#/topic/" + x.topic }, x.title)))))
        : h("section", { class: "now" }, buddy("wow"), h("h2", {}, d.plan.over ? "All your exams are over" : "You reached the last stop"), h("p", {}, d.plan.over ? "Well done. Take a rest, then choose your next goal." : "Practise previous papers, or choose a new goal."), h("div", {}, h("a", { class: "btn sun", href: "#/setup/goal" }, "Choose a new goal"))),
      d.subjects.length ? h("section", {}, h("div", { class: "title-row" }, h("h2", {}, "Study any subject"), h("a", { href: "#/subjects" }, "Exam dates")), h("div", { class: "grid2" }, d.subjects.map(subjectCard))) : "",
      d.watching.length ? h("section", {}, h("div", { class: "title-row" }, h("h2", {}, "Continue watching")), h("div", { class: "vids" }, d.watching.map(watchCard))) : "",
      n && h("section", {}, h("div", { class: "title-row" }, h("h2", {}, "Picked for this stop"), h("a", { href: "#/topic/" + n.topic }, "See all")), resourceList(d.resources, n.topic)),
      d.new_videos.length ? h("section", {}, h("div", { class: "title-row" }, h("h2", {}, "New videos for you")), h("div", { class: "vids" }, d.new_videos.map(newCard))) : ""),
    h("div", { class: "stack" },
      h("section", { class: "card stack" }, h("div", { class: "row", style: "gap:18px;flex-wrap:nowrap;--line:#ffc629" }, ring(s.today / s.target, hm(s.today), `of ${hm(s.target)}`), h("div", { class: "tight" }, h("span", { class: "big num" }, plural(s.streak, "day")), h("b", {}, "streak"), h("span", { class: "soft small" }, s.rest_today ? "Rest day, your streak is safe." : s.met_today ? "Done for today!" : `${hm(left)} more to ${s.streak ? "keep it" : "start one"}.`))),
        weekStrip(s.week_days), h("a", { class: "btn small", href: "#/study" }, "Add study time")),
      d.tip && h("section", { class: "card field stack", style: "gap:8px" }, h("h2", {}, "Tip for today"), h("p", {}, d.tip)),
      d.reviews.length ? h("section", { class: "card" }, h("h2", {}, "Revise today"), d.reviews.slice(0, 4).map((r) => h("div", { class: "item-row" }, h("a", { href: "#/topic/" + r.topic }, r.title), h("a", { class: "btn small", href: "#/check/" + r.topic }, "Check")))) : "",
      h("section", { class: "card" }, h("div", { class: "title-row" }, h("h2", {}, "How ready you are"), h("span", { class: "big num" }, pct(d.readiness))),
        d.gaps.slice().sort((a, b) => a.mastery - b.mastery).slice(0, 5).map((g) => h("div", { class: "gap", style: lineStyle(g.topics[0].id) }, h("span", {}, g.name), bar(g.mastery, g.name), h("span", { class: "num" }, pct(g.mastery)))), h("a", { href: "#/roadmap" }, "Open the map")),
      d.career && h("section", { class: "card field stack", style: "gap:8px" }, h("h2", {}, "One step for your future"), h("p", {}, `${d.career.aim ? `You said: “${d.career.aim}”. ` : ""}From the ${d.career.track} track, spare an hour this week for ${d.career.title}.`), h("a", { href: "#/topic/" + d.career.topic }, "Open " + d.career.title)),
      h("section", { class: "card row between" }, h("div", { class: "tight" }, h("h2", {}, "Your college"), h("p", { class: "soft" }, d.classmates ? `${plural(d.classmates, "classmate")} here` : "You are the first one here")), h("a", { class: "btn small", href: "#/friends" }, "See them")),
      h("section", { class: "card row between" }, h("div", { class: "tight" }, h("h2", {}, "AKTU circulars"), h("p", { class: "soft" }, "Exam dates, forms and results")), h("a", { class: "btn small", href: "#/circulars" }, "Open"))))));
};
P.videos = async (main) => {
  const d = await api("dashboard"), sec = (t, body, link) => h("section", {}, h("div", { class: "title-row" }, h("h2", {}, t), link), body);
  main.replaceChildren(head("Videos", "They play right here, remember where you stopped, and count as study time."), h("div", { class: "stack lg" },
    h("section", { class: "note warn row between" }, h("b", {}, "3,000+ lectures of GateWay Classes and Multi Atoms, by subject and unit"), h("a", { class: "btn sun", href: "#/library" }, "Browse all")),
    d.watching.length ? sec("Continue watching", h("div", { class: "vids" }, d.watching.map(watchCard))) : "",
    d.next && sec(`For ${d.next.title}`, resourceList(d.resources, d.next.topic), h("a", { href: "#/topic/" + d.next.topic }, "See all")),
    sec("New for you", d.new_videos.length ? h("div", { class: "vids" }, d.new_videos.map(newCard)) : h("p", { class: "soft" }, "New uploads that match your goal and interests will appear here."))));
};
P.library = async (main, tid) => {
  const f = { q: "", channel: "", subject: "", topic: tid || "", page: 0 }; let turn = 0, wait;
  const load = () => api("library?" + new URLSearchParams(f));
  const list = h("div", { class: "vids" }), count = h("p", { class: "soft", role: "status" }), more = h("button", { class: "btn", onclick: () => { f.page++; draw(true); } }, "Show more");
  const paint = (d, add) => {
    if (!add) list.replaceChildren(); list.append(...d.videos.map(libraryCard));
    count.textContent = d.total ? plural(d.total, "video") : "No videos match. Try fewer words or another subject."; more.hidden = !d.more;
  };
  const draw = async (add) => { const mine = ++turn; try { const d = await load(); if (mine === turn) paint(d, add); } catch (e) { toast(e.message); } };
  const set = (k) => (e) => { f[k] = e.target.value; f.page = 0; draw(); };
  const first = await load();
  main.replaceChildren(head(first.topic ? "Lectures: " + first.topic.title : "All lectures", "GateWay Classes and Multi Atoms."), h("div", { class: "stack lg" },
    h("section", { class: "stack" }, h("div", { class: "grid2" },
      field("Search", h("input", { type: "search", placeholder: "For example: normalization", oninput: (e) => { clearTimeout(wait); wait = setTimeout(() => set("q")(e), 300); } })),
      !tid && field("Subject", h("select", { onchange: set("subject") }, h("option", { value: "" }, "All subjects"), first.subjects.map((x) => h("option", { value: x.id }, x.name)), h("option", { value: "other" }, "Other branches and updates")))),
      choices("chips", [["", "All channels"], ...first.channels.map((c) => [c, c])], (x) => f.channel === x, (x) => { f.channel = x; f.page = 0; draw(); }), tid && h("a", { href: "#/library" }, "See all subjects")),
    count, list, h("div", {}, more)));
  paint(first);
};

// ---------- roadmap: a line map, one lane and colour per subject ----------
function lineMap(items) {
  const lanes = [...new Set(items.map((i) => i.subject))], many = Math.min(5, lanes.length), lane = (i) => lanes.indexOf(i.subject) % 5;
  const step = innerWidth < 600 ? 15 : 34, art = svg("svg", { "aria-hidden": "true" }), dots = [];
  const box = h("div", { class: "map", style: `--gut:${many * step + 24}px` }, art); let week = 0;
  items.forEach((i, k) => {
    if (i.week && i.week !== week) { week = i.week; box.append(h("div", { class: "weekmark" }, h("span", {}, "Week " + week))); }
    const dot = h("i", { class: "st", style: `left:${lane(i) * step}px` }); dots.push([dot, i]);
    box.append(h("details", { class: "stop" + (k === 0 && !i.optional ? " first" : "") + (i.optional ? " opt" : ""), style: lineStyle(i.topic), open: k === 0 && !i.optional },
      h("summary", {}, dot, h("b", {}, i.title), h("span", { class: "small num" }, h("span", { class: "sub" }, i.subject), `, ${i.hours} h`, i.start && (i.start === i.end ? `, ${day(i.start)}` : `, ${day(i.start)} to ${day(i.end)}`)), (i.kind === "foundation" || i.said || i.exam) && h("span", { class: "row", style: "gap:6px;margin-top:4px" }, i.exam && h("span", { class: "tag" }, `Exam ${day(i.exam)}`), i.kind === "foundation" && h("span", { class: "tag warn" }, "Basic needed first"), i.said && h("span", { class: "tag" }, "Because you told us"))),
      h("div", { class: "more" }, h("p", {}, i.why), h("div", { class: "row" }, h("a", { class: "btn small main", href: "#/topic/" + i.topic }, "Open this stop"), h("a", { class: "btn small", href: "#/check/" + i.topic }, "I know this, test me")))));
  });
  const draw = () => {
    const b = box.getBoundingClientRect(); if (!b.width) return;
    const at = dots.map(([e, i]) => { const r = e.getBoundingClientRect(); return [r.left - b.left + 13, r.top - b.top + 13, i]; });
    art.replaceChildren(...at.slice(1).map(([x, y, i], k) => { const [px, py] = at[k], turn = y - 22, bend = Math.min(Math.abs(x - px), turn - py - 8); return svg("path", { d: `M${px} ${py}V${turn - bend}L${x} ${turn}V${y}`, style: `stroke:var(--l${lineNo(i.topic)})` + (i.optional ? ";stroke-dasharray:4 9" : "") }); }));
  };
  new ResizeObserver(draw).observe(box); return box;
}
P.roadmap = async (main) => {
  const { plan, done } = await api("roadmap"), must = plan.items.filter((i) => !i.optional), later = plan.items.filter((i) => i.optional);
  main.replaceChildren(head("Your route", must.length ? `${plural(must.length, "stop")}, ${plan.hours} hours. At ${plan.pace} h on each study day you finish on ${day(plan.finish)}.` : "Nothing left to study for this goal."), h("div", { class: "stack" },
    plan.adjusted && h("p", { class: "note warn" }, `You planned ${plan.hours_per_day} h a day but studied less in the last two weeks, so dates now use ${plan.pace} h a day.`),
    plan.over && h("p", { class: "note good" }, "All your exams are over. ", h("a", { href: "#/setup/goal" }, "Choose your next goal")),
    plan.exams.length > 0 && h("section", { class: "card" }, h("div", { class: "title-row" }, h("h2", {}, "Your exams"), h("a", { href: "#/subjects" }, "Change dates")), plan.exams.map((x) => h("div", { class: "item-row" }, h("a", { href: "#/subject/" + x.key }, x.name), h("span", { class: "small num", style: "text-align:right" }, `${day(x.date)}, ${daysLeft(x.date)}`)))),
    !plan.exams.length && !plan.over && plan.exam_date && plan.days_left <= 0 && h("p", { class: "note warn" }, "Your exam date has passed. ", h("a", { href: "#/setup/goal" }, "Set a new goal")),
    plan.skipped > 0 && h("p", { class: "note" }, `Everything does not fit ${plan.exams.length ? "before your exams" : `in ${plural(plan.days_left, "day")}`}. ${plural(plan.skipped, "stop")} moved to the end, and 15% of the time is kept for revision.`),
    h("div", { class: "cols" }, h("section", {}, must.length ? lineMap(must) : h("p", { class: "soft" }, "All done."), later.length ? [h("h2", { style: "margin:30px 0 6px" }, "If time is left"), lineMap(later)] : ""),
      h("div", { class: "stack" },
        h("section", { class: "card field stack" }, h("h2", {}, "Plan not right?"), h("p", {}, "Change your papers, exam date, hard topics or study days and the route is drawn again."), h("div", { class: "row" }, h("a", { class: "btn small", href: "#/setup/papers" }, "Subjects and backs"), h("a", { class: "btn small", href: "#/subjects" }, "Exam dates"), h("a", { class: "btn small", href: "#/setup/goal" }, "Goal"), h("a", { class: "btn small", href: "#/setup/routine" }, "Study days"))),
        done.length ? h("section", { class: "card" }, h("h2", {}, `Completed (${done.length})`), done.map((x) => h("div", { class: "item-row" }, h("a", { href: "#/topic/" + x.topic }, x.title), h("span", { class: "small soft" }, `Revise ${day(x.review_on)}`)))) : "",
        plan.known.length ? h("section", { class: "card stack" }, h("h2", {}, "Skipped, you know these"), h("ul", { class: "stack", style: "gap:8px" }, plan.known.map((x) => h("li", {}, h("a", { href: "#/topic/" + x.topic }, x.title))))) : ""))));
};

// ---------- study log ----------
P.study = async (main) => {
  const o = await opts(); let tickId;
  const mine = new Set([...(S.me.profile.papers || []), ...(S.me.profile.subjects || []), ...(S.me.profile.backlogs || [])]), inMine = (t) => mine.has(t.id.split(".")[0]);
  const group = (label, list) => list.length ? h("optgroup", { label }, list.map((t) => h("option", { value: t.id }, `${t.title} (${t.subject})`))) : "";
  const topicSelect = () => h("select", { name: "topic" }, h("option", { value: "" }, "No topic"), group("Your subjects", o.topics.filter(inMine)), group("Everything else", o.topics.filter((t) => !inMine(t))));
  function draw(d) {
    clearInterval(tickId); const s = d.stats; setStreak(s.streak, s.met_today);
    const top = Math.max(3600, d.hours * 3600), shade = (x) => (!x ? 0 : x < top * .34 ? 1 : x < top * .67 ? 2 : x < top - 1 ? 3 : 4);
    let timer;
    if (d.timer) {
      const face = h("b", { class: "num", style: "font:700 3rem/1 Baloo" }); const t0 = Date.now() - d.timer.elapsed * 1000;
      const sit = S.me.profile.session * 60; let rung = d.timer.elapsed >= sit;
      const paint = () => { const now = (Date.now() - t0) / 1000; face.textContent = clock(now); if (!rung && now >= sit) { rung = true; toast("One sitting done. Take a 5-minute break."); } }; paint(); tickId = setInterval(paint, 1000);
      const end = (action) => async () => { try { const r = await api("timer", { action }); toast(r.saved ? `Saved ${hm(r.saved)}${r.capped ? " (the timer stops at 4 hours)" : ""}` : action === "stop" ? "Less than 30 seconds, not saved" : "Timer cancelled"); draw(await api("study")); } catch (e) { toast(e.message); } };
      timer = h("div", { class: "stack" }, h("div", { class: "row between" }, h("h2", {}, "Timer running"), h("div", { style: "width:64px" }, buddy("wow"))), face, h("p", { class: "soft small" }, `Your sitting is ${S.me.profile.session} minutes. Then take a 5-minute break.`), h("div", { class: "row" }, h("button", { class: "btn main", onclick: end("stop") }, "Stop and save"), h("button", { class: "btn", onclick: end("cancel") }, "Cancel")));
    } else {
      const sel = topicSelect();
      timer = h("div", { class: "stack" }, h("h2", {}, "Study timer"), field("What are you studying?", sel), h("div", {}, h("button", { class: "btn main", onclick: async () => { try { await api("timer", { action: "start", topic: sel.value }); draw(await api("study")); } catch (e) { toast(e.message); } } }, "Start timer")));
    }
    const week = d.days.slice(-7);
    main.replaceChildren(head("Study log", `Reach ${d.hours} h in a day on a study day and your streak grows by one. Rest days never break it.`), h("div", { class: "cols" }, h("div", { class: "stack" },
      h("section", { class: "stats" }, [[String(s.streak), "day streak"], [String(s.best), "best streak"], [hm(s.week), "this week"], [hm(s.total), "in total"]].map(([a, b]) => h("div", { class: "tight" }, h("b", { class: "big num" }, a), h("span", { class: "soft" }, b)))),
      h("section", { class: "card stack" }, h("h2", {}, "Last 7 days"), dayBars(week), h("details", {}, h("summary", {}, "Show as table"), h("table", {}, h("tbody", {}, week.map((x) => h("tr", {}, h("td", {}, day(x.day)), h("td", { class: "num" }, hm(x.seconds)), h("td", {}, x.met ? "Target met" : ""))))))),
      h("section", { class: "card stack" }, h("h2", {}, "Last 16 weeks"), h("div", { class: "heat", role: "img", "aria-label": `Study calendar, target met on ${d.days.filter((x) => x.met).length} days` }, d.days.map((x) => tip(h("i", { class: x.met ? "met" : "", style: `background:var(--h${shade(x.seconds)})` }), `${day(x.day)}: ${hm(x.seconds)}${x.met ? ", target met" : ""}`))), h("p", { class: "soft small" }, "Darker means more hours. A yellow border means you met that day's target.")),
      h("section", { class: "card" }, h("h2", {}, "Recent entries"), d.entries.length ? d.entries.map((e) => h("div", { class: "item-row" }, h("div", { class: "tight" }, h("b", { class: "num" }, hm(e.seconds)), h("span", { class: "soft small" }, `${day(e.day)}, ${{ video: "video", timer: "timer", manual: "added by you" }[e.source]}${e.title ? ", " + e.title : ""}`)),
        h("button", { class: "btn small", "aria-label": `Delete entry of ${hm(e.seconds)}`, onclick: async () => { draw(await api("study/" + e.id, {}, "DELETE")); } }, "Delete"))) : h("p", { class: "soft" }, "No study time yet."))),
      h("div", { class: "stack" }, h("section", { class: "card field" }, timer),
        h("section", { class: "card" }, form([h("h2", {}, "Add time yourself"), field("Minutes", h("input", { name: "minutes", type: "number", inputmode: "numeric", min: 1, max: 960 })), field("Topic", topicSelect()), check("This was yesterday", false, "yesterday")], "Add", async (v) => { draw(await api("study", { ...v, yesterday: !!v.yesterday })); toast("Study time added"); pollNotes(); })),
        h("section", { class: "card stack" }, h("h2", {}, "Streak milestones"), h("div", { class: "miles" }, d.milestones.slice(0, 7).map((m) => h("span", { class: "mile" + (s.best >= m ? " got" : ""), "aria-label": `${m} days, ${s.best >= m ? "reached" : "not reached"}` }, String(m)))), s.next && h("p", { class: "soft small" }, `${plural(s.next - s.streak, "day")} to your ${s.next}-day streak.`)))));
  }
  draw(await api("study")); S.stop = () => clearInterval(tickId);
};

// ---------- mentor ----------
P.mentor = async (main) => {
  const log = h("div", { class: "chat", role: "log", "aria-live": "polite" }), input = h("input", { "aria-label": "Your message", placeholder: "Hindi, Hinglish or English", maxlength: 500, autocomplete: "off" });
  const add = (m) => {
    log.append(h("div", { class: "msg " + m.role }, m.role === "ai" && buddy(m.intent === "unknown" ? "think" : "happy"), h("div", { class: "say" }, h("div", {}, m.text), m.resources && h("div", { class: "vids" }, m.resources.map((r) => resourceCard(r, m.topic))),
      m.papers && h("div", { class: "row" }, h("a", { href: "#/papers/" + m.papers }, "Open the full list and papers")),
      m.topic && h("div", { class: "row" }, h("a", { href: "#/topic/" + m.topic }, m.topic_title || "Open topic"), m.check && h("a", { href: "#/check/" + m.topic }, "Take the check")))));
    log.scrollTop = log.scrollHeight;
  };
  const send = async (text) => { if (!text.trim()) return; input.value = ""; add({ role: "user", text }); try { add({ role: "ai", ...(await api("mentor", { text })) }); } catch (e) { add({ role: "ai", text: e.message }); } };
  main.replaceChildren(head("Ask Metro", "Your AI mentor. It reads your message, updates your plan and suggests what to do."), h("section", { class: "card" }, log,
    h("div", { class: "row", style: "margin-top:12px" }, ["Aaj kya padhu?", "Mera weak topic kaunsa hai?", "Mujhe normalization nahi aata", "Important questions batao", "Exam tak ho jayega?"].map((q) => h("button", { class: "btn small", onclick: () => send(q) }, q))),
    h("form", { class: "write", onsubmit: (e) => { e.preventDefault(); send(input.value); } }, input, h("button", { class: "btn main" }, "Send"))));
  const old = (await api("mentor")).messages; old.forEach(add); if (!old.length) add({ role: "ai", text: `Hi ${S.me.user.name.split(" ")[0]}! Ask me what to study, tell me what you find hard, or ask for a video.` });
};

// ---------- classmates ----------
P.friends = async (main) => {
  const d = await api("friends");
  main.replaceChildren(head("Classmates", d.college), h("div", { class: "stack" }, h("p", { class: "note" }, `Your profile is shown to: ${d.me.show_to.toLowerCase()}. `, h("a", { href: "#/setup/privacy" }, "Change")),
    h("section", { class: "card" }, d.people.length ? d.people.map((p, i) => h("div", { class: "person", style: `--line:var(--l${i % 7})` }, h("span", { class: "face", "aria-hidden": "true" }, p.name[0]), h("div", { class: "tight" }, h("h3", {}, h("a", { href: "#/person/" + p.id, style: "color:inherit" }, p.name)), h("span", { class: "soft small" }, `${p.goal}. ${p.semester ? `Semester ${p.semester}, ` : ""}${p.branch || ""}${p.section ? ", section " + p.section : ""}. ${plural(p.units, "unit")} done`)),
        h("div", { class: "row", style: "justify-content:flex-end" }, h("span", { class: "pill" + (p.streak ? " lit" : "") }, icon("fire"), h("span", { class: "num", "aria-label": plural(p.streak, "day") + " streak" }, String(p.streak))), p.chat && h("a", { class: "btn small", href: "#/chat/" + p.id, "aria-label": "Message " + p.name }, "Message"))))
      : h("p", { class: "soft" }, d.count ? "Your classmates keep their progress private." : "No one else from your college yet. Share this app with your friends."))));
};

// ---------- insights ----------
P.insights = async (main) => {
  const d = await api("insights"), ev = d.evaluation, max = Math.max(...d.weights.map((w) => Math.abs(w.now)), 2.4);
  main.replaceChildren(head("AI insights", "How the system decides what to recommend to you."), h("div", { class: "stack" },
    h("section", { class: "stats" }, [[d.counts.topics, "topics in the syllabus graph"], [d.counts.links, "“learn this first” links"], [d.counts.questions, "quiz questions"], [d.counts.resources, "free resources"]].map(([a, b]) => h("div", { class: "tight" }, h("b", { class: "big num" }, String(a)), h("span", { class: "soft" }, b)))),
    h("section", { class: "card stack" }, h("h2", {}, "1. What it believes you know"), h("p", { class: "soft" }, "Bayesian Knowledge Tracing keeps a probability for every topic and updates it after each answer. Each square is one unit."),
      d.gaps.map((g) => h("div", { class: "gap", style: "grid-template-columns:minmax(0,1fr) minmax(120px,220px) 44px" }, h("span", {}, g.name), h("div", { class: "row", style: "gap:4px;flex-wrap:nowrap" }, g.topics.map((t) => tip(h("i", { style: `flex:1;height:22px;border-radius:5px;background:var(--h${Math.min(4, Math.floor(t.mastery * 5))})`, "aria-label": `${t.title} ${pct(t.mastery)}` }), `${t.title}: ${pct(t.mastery)}`))), h("span", { class: "num small" }, pct(g.mastery))))),
    h("section", { class: "card stack" }, h("h2", {}, "2. Why the quiz asked those questions"), h("p", { class: "soft" }, "It picks the question that should remove the most uncertainty. “Information” is that expected value in bits."),
      d.trail.length ? h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["Question", "Topic", "Answer", "Information", "Level before", "Level after"].map((x) => h("th", { scope: "col" }, x)))), h("tbody", {}, d.trail.map((t) => h("tr", {}, h("td", { style: "min-width:220px" }, t.q), h("td", {}, t.topic), h("td", {}, h("span", { class: "tag " + (t.correct ? "good" : "bad") }, t.correct ? "Right" : "Wrong")), h("td", { class: "num" }, t.gain.toFixed(2)), h("td", { class: "num" }, pct(t.before)), h("td", { class: "num" }, pct(t.after))))))) : h("p", {}, h("a", { href: "#/quiz" }, "Take the quiz to see this"))),
    h("section", { class: "card stack" }, h("h2", {}, "3. What it has learned about your taste"), h("p", { class: "soft" }, `Every like or dislike moves these weights (online logistic regression). You have given ${plural(d.feedback, "vote")}. The dark line marks where everyone starts.`),
      h("div", { class: "weights" }, d.weights.map((w) => h("div", { class: "w" }, h("span", {}, w.name[0].toUpperCase() + w.name.slice(1)), h("div", { class: "lane" }, h("i", { style: `width:${Math.max(0, w.now) / max * 100}%` }), h("u", { style: `left:${Math.max(0, w.start) / max * 100}%` })), h("span", { class: "num small" }, `${w.now.toFixed(2)}${Math.abs(w.now - w.start) > .005 ? ` (${w.now > w.start ? "+" : ""}${(w.now - w.start).toFixed(2)})` : ""}`))))),
    ev && h("section", { class: "card stack" }, h("h2", {}, "4. Does it work?"), h("p", { class: "note" }, `Tested on ${ev.students} simulated students, not real ones. Real classroom results may differ.`),
      h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["Finding the student's level", "Accuracy", "Error (Brier, lower is better)"].map((x) => h("th", { scope: "col" }, x)))), h("tbody", {}, ev.diagnosis.map((r) => h("tr", {}, h("td", {}, r.name), h("td", { class: "num" }, (r.accuracy * 100).toFixed(1) + "%"), h("td", { class: "num" }, r.brier.toFixed(3))))))),
      h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, [`Units mastered after ${ev.hours} hours of study`, "Average", "Gain"].map((x) => h("th", { scope: "col" }, x)))), h("tbody", {}, ev.learning.map((r) => h("tr", {}, h("td", {}, r.name), h("td", { class: "num" }, r.mastered.toFixed(1)), h("td", { class: "num" }, "+" + r.gain.toFixed(1))))))))));
};

// ---------- help and profile ----------
P.help = async (main) => {
  const list = h("div", { class: "stack" });
  const draw = (d) => list.replaceChildren(...d.tickets.map((t) => ticketCard(t, async (message) => draw(await api("tickets", { ticket: t.id, message })))));
  main.replaceChildren(head("Help", "Ask the admin anything about your account, subjects or this app."), h("div", { class: "stack" }, h("section", { class: "card" }, form([field("Subject", h("input", { name: "subject", maxlength: 120 })), field("Message", h("textarea", { name: "message", maxlength: 2000 }))], "Send to admin", async (v, el) => { draw(await api("tickets", v)); el.reset(); toast("Sent to the admin"); })), list));
  draw(await api("tickets"));
};
function ticketCard(t, reply, tools) {
  return h("section", { class: "card stack" }, h("div", { class: "row between" }, h("h2", {}, t.subject), h("span", { class: "tag " + (t.status === "open" ? "warn" : "good") }, t.status === "open" ? "Open" : "Closed")), tools,
    t.messages.map((m) => h("div", { class: "tight" }, h("b", { class: "small" }, m.sender === "admin" ? "Admin" : t.account ? t.account.name : "Student", " ", h("span", { class: "soft" }, ago(m.ts))), h("p", { class: "pre" }, m.body))),
    h("form", { class: "write", onsubmit: async (e) => { e.preventDefault(); const i = e.target.elements[0]; if (!i.value.trim()) return; try { await reply(i.value); } catch (x) { toast(x.message); } } }, h("input", { "aria-label": "Reply", placeholder: "Write a reply" }), h("button", { class: "btn" }, "Reply")));
}
const passwordForm = () => form([h("h2", {}, "Change password"), pass("Current password", "old"), pass("New password", "new", "new-password", "At least 8 characters")], "Change password", async (v, el) => { await api("password", v); S.me.user.must_change = false; el.reset(); toast("Password changed"); if (S.me.user.role === "admin") boot(); },
  S.me.user.role === "student" && S.me.email_ready && h("button", { class: "btn", type: "button", onclick: async (e) => { const b = e.currentTarget; b.disabled = true; try { const d = await api("password/code", {}); b.closest("form").replaceWith(codeForm(d)); } catch (x) { toast(x.message); b.disabled = false; } } }, "Use an email OTP instead"));
const codeForm = (d) => form([h("h2", {}, "Change password"), h("p", { class: d.sent ? "note good" : "note warn" }, d.sent ? `We sent a 6-digit code to ${d.email}. It works for 10 minutes. Look in spam too.` : "The app cannot send emails yet. Ask the admin for a code."),
    field("Code (OTP)", h("input", { name: "code", autocomplete: "one-time-code", maxlength: 20, required: true })), pass("New password", "password", "new-password", "At least 8 characters")],
  "Save new password", async (v, el) => { await api("reset", { ...v, email: d.email }); toast("Password changed"); el.replaceWith(passwordForm()); });
P.profile = async (main) => {
  const p = S.me.profile, o = await opts(), nm = (k) => (o.subjects.find((s) => s.key === k) || {}).name, tr = (k) => (o.tracks.find((t) => t.id === k) || {}).name;
  const ex = (q) => [].concat(p.extra[q] || []).map((x) => o.extra[q].choices[x]).join(", ");
  const box = (title, id, rows) => h("section", { class: "card" }, h("div", { class: "title-row" }, h("h2", {}, title), h("a", { class: "btn small", href: "#/setup/" + id, "aria-label": "Edit " + title }, "Edit")),
    rows.map(([a, b]) => h("div", { class: "item-row", style: "align-items:start" }, h("span", { class: "soft" }, a), h("b", { style: "text-align:right;overflow-wrap:anywhere" }, b === null || b === undefined || b === "" ? "Not added" : String(b)))));
  main.replaceChildren(head(S.me.user.name, S.me.user.email), h("div", { class: "cols", style: "grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr))" },
    h("div", { class: "stack" },
      box("About you", "me", [["College", p.college], ["Branch", p.branch], ["Year and semester", `Year ${p.year}, semester ${p.semester}`], ["Section", p.section], ["Roll number", p.roll], ["Passing year", p.grad_year], ["Mobile", p.phone], ["City", p.city], ["Gender", p.gender], ["Stay", o.living[p.living]]]),
      box("Subjects and backs", "papers", [["This semester", p.papers.map(nm).join(", ") || "Not chosen yet"], ["Back papers", (p.backlogs || []).map(nm).join(", ") || "None"]]),
      box("Marks and skills", "skills", [["CGPA", p.cgpa], ["Exam preparation", ex("start")], ["Trouble in exams", ex("trouble")], ["Skills", Object.entries(p.skills || {}).map(([k, v]) => `${o.skills.find((s) => s.id === k).name} (${SKILL_LEVELS[v].toLowerCase()})`).join(", ") || "None yet"], ["After college", (p.career || []).map((x) => o.careers[x]).join(", ")], ["Dream companies", ex("companies")], ["Interests", (p.interests || []).map(tr).join(", ")]])),
    h("div", { class: "stack" },
      box("Goal", "goal", [["Goal", p.goal === "semester" ? `Semester ${p.semester} exam` : p.goal === "gate" ? "GATE CS" : p.track_name], p.goal === "semester" && ["Papers", p.subjects.map(nm).join(", ")], p.goal === "semester" && ["Exam dates", p.subjects.filter((k) => p.exam_dates[k]).sort((a, b) => p.exam_dates[a] < p.exam_dates[b] ? -1 : 1).map((k) => `${nm(k)}: ${day(p.exam_dates[k])}`).join(", ") || "Not added"], (p.goal !== "semester" || p.exam_date) && [p.goal === "semester" ? "Other exams start around" : "Date", p.exam_date ? day(p.exam_date, { day: "numeric", month: "long", year: "numeric" }) : "Not decided"], p.goal !== "skill" && ["Aim", (AIMS[p.target] || AIMS.good)[0]]].filter(Boolean)),
      box("Routine", "routine", [["Every study day", `${p.hours} h, in ${p.session}-minute sittings`], ["Study days", p.study_days.length % 7 ? p.study_days.map((i) => DAYS[i]).join(", ") : "Every day"], ["Best time", p.best_time.map((x) => SLOTS[x][0]).join(", ")], ["Language", { hi: "Hindi or Hinglish", en: "English", any: "Both" }[p.language]], ["Learns with", p.format.map((x) => TYPE[x]).join(", ") || "A mix"], ["Biggest problems", p.difficulty.map((x) => o.problems[x]).join(", ")], ["Studies on", ex("device")], ["Internet", ex("net")], ["Place", ex("place")], ["Distractions", ex("distract")], ["Used till now", ex("help")]]),
      box("Privacy", "privacy", [["Profile shown to", o.show_to[p.show_to]], ["Messages from students", p.chat && p.show_to !== "none" ? "On" : "Off"], ["Tell them my progress", p.share && p.show_to !== "none" ? "On" : "Off"], ["AKTU circular notifications", p.notify_aktu ? "On" : "Off"], ["Classmate notifications", p.notify_class ? "On" : "Off"], ["Video notifications", p.notify_videos ? "On" : "Off"]]),
      h("section", { class: "card stack" }, h("h2", {}, "Account"), h("div", { class: "row" }, h("a", { class: "btn small", href: "#/quiz" }, "Retake AI quiz"), h("button", { class: "btn small", onclick: logout }, "Log out")),
        h("details", {}, h("summary", {}, "Change password"), passwordForm()),
        h("details", {}, h("summary", {}, "Delete my account"), form([h("p", { class: "soft small" }, "This removes your profile, progress and messages for good."), pass("Password")], "Delete account", async (v) => { await api("account", v, "DELETE"); S.me = null; location.hash = ""; boot(); }))))));
};
