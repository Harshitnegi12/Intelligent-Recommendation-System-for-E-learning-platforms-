"use strict";
// The starting questions. One small screen at a time; every answer is used by the AI or shown on the profile.
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const SLOTS = { morning: ["Morning", "5 am to 11 am", "sun"], afternoon: ["Afternoon", "12 pm to 4 pm", "bolt"], evening: ["Evening", "5 pm to 8 pm", "book"], night: ["Night", "9 pm to midnight", "moon"] };
const LEVELS = ["New to me", "Basics", "Comfortable", "Strong"], SKILL_LEVELS = ["", "Basic", "Good", "Strong"];
const AIMS = { pass: ["Just clear it", "Covers more units, stops at the basics"], good: ["Score well", "A solid level in every unit"], top: ["Be a topper", "Goes deeper before moving on"] };
const SECTIONS = { me: ["name", "college", "class"], papers: ["class", "papers", "backs", "pick", "levels", "exam"], skills: ["marks", "skills", "aim"], goal: ["goal", "pick", "levels", "exam"], routine: ["routine", "tools", "style", "habits"], privacy: ["privacy"] };
const WHOLE = ["name", "college", "class", "papers", "backs", "marks", "skills", "aim", "routine", "tools", "style", "habits", "goal", "pick", "levels", "exam", "privacy", "ready"];
const LISTS = ["subjects", "papers", "interests", "backlogs", "hard", "career", "difficulty", "best_time", "format"];
// AKTU renamed the first-year papers for students who joined in 2026: old paper -> new paper
const RENAMED = { M1: "CAL", M2: "NM", PPS: "PL", PHY: "QP", CHEM: "ACHEM", OEE: "EE", OEC: "EC", OME: "MECH", EVS: "ESUS", SOFT: "PCTW" };
const yearNow = () => { const d = new Date(); return d.getFullYear() + (d.getMonth() >= 6 ? 1 : 0); };   // the session ends in this year
const studyDaysUntil = (date, days) => { let n = 0; for (let d = new Date(localDate() + "T12:00"), end = new Date(date + "T12:00"); d < end; d.setDate(d.getDate() + 1)) if (!days.length || days.includes((d.getDay() + 6) % 7)) n++; return n; };
const inDays = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return localDate(d); };

// Buttons that keep focus: a tap only repaints the pressed state.
function choices(cls, items, isOn, tap, extra) {
  const btns = items.map(([id, title, sub, ic]) => h("button", { type: "button", onclick: () => { tap(id); paint(); } }, ic && icon(ic), cls === "pick" || cls === "pick two" ? h("b", {}, title) : title, sub && h("span", { class: "soft small" }, sub), extra && h("em")));
  const paint = () => btns.forEach((b, i) => { const on = !!isOn(items[i][0]); b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); if (extra) b.querySelector("em").textContent = extra(items[i][0]); });
  paint(); const box = h("div", { class: cls }, btns); box.paint = paint; return box;
}
const block = (title, body, hint) => h("div", { class: "stack", role: "group", "aria-label": title, style: "gap:10px" }, h("div", { class: "tight" }, h("h2", {}, title), hint && h("p", { class: "soft" }, hint)), body);
const flip = (list, x) => { const i = list.indexOf(x); i < 0 ? list.push(x) : list.splice(i, 1); };

// ---------- papers: the official list of a branch, and a search that knows old names ----------
const firstYear = (d) => d.grad_year ? (d.grad_year - 4 >= 2026 ? "new" : "old") : d.semester <= 2 ? "new" : "old";
function planOf(o, d, sem) {
  const b = o.plan.branches.find((x) => x.name === d.branch) || o.plan.branches[0];
  return { groups: sem <= 2 ? o.plan.first[firstYear(d)][sem] : sem <= 4 ? o.plan.second[sem] : o.plan.later[b.scheme][sem], unsure: b.unsure.includes(sem) };
}
const plainWords = (s) => s.toLowerCase().replace(/engineering |engg\.? /g, "").replace(/mathematics|maths|math/g, "maths ").replace(/[^a-z0-9+]+/g, " ").trim().split(" ").map((w) => ({ i: "1", ii: "2", iii: "3", iv: "4", v: "5" }[w] || w)).filter(Boolean);
function findPapers(o, q, scheme) {
  const want = plainWords(q), all = want.join("");
  if (!want.length) return [];
  return o.subjects.map((s) => {
    const names = [s.name, ...s.code.split(" / "), ...s.also].map(plainWords);
    const best = Math.max(...names.map((n) => n.join("") === all ? 3 : want.every((w) => n.some((x) => x.startsWith(w))) ? 1 : 0));
    return [best ? best * 2 + (s.scheme === scheme ? 1 : s.scheme ? 0 : 1) : 0, s];
  }).filter(([n]) => n).sort((a, b) => b[0] - a[0]).slice(0, 7).map(([, s]) => s);
}
function otherName(o, s) {     // "Earlier: Maths 1" on new papers, "New name: Calculus…" on old ones
  if (RENAMED[s.key]) return `New name: ${o.subjects.find((x) => x.key === RENAMED[s.key]).name}`;
  const old = Object.keys(RENAMED).find((k) => RENAMED[k] === s.key);
  return old ? `Earlier: ${o.subjects.find((x) => x.key === old).name}` : "";
}
function paperSearch(o, d, has, add, ok, hint) {
  const out = h("div", { class: "found" }), box = h("input", { type: "search", placeholder: "For example: Maths 1, M4, DBMS, KCS501", autocomplete: "off", oninput: () => list() });
  const list = () => {
    const hit = findPapers(o, box.value, firstYear(d)).filter(ok);
    out.hidden = !box.value.trim();
    out.replaceChildren(...(hit.length ? hit.map((s) => h("button", { type: "button", class: has(s.key) ? "on" : "", "aria-pressed": has(s.key), onclick: () => { add(s.key); list(); } }, h("b", {}, s.name), h("span", { class: "soft small" }, ` ${s.code}. ${otherName(o, s)}${has(s.key) ? " Added" : ""}`))) : [h("p", { class: "soft small", style: "padding:10px 14px" }, "No paper with this name. Try the short name or the code.")]));
  };
  list(); return h("div", { class: "stack", style: "gap:8px" }, field("Search any paper", box, hint), out);
}

function setupSteps(o, d, changed) {
  const input = (key, props) => h("input", { value: d[key] ?? "", ...props, oninput: (e) => { d[key] = e.target.value; changed(); } });
  const one = (key, items, cls = "pick", canClear) => choices(cls, items, (x) => d[key] === x, (x) => { d[key] = canClear && d[key] === x ? "" : x; changed(); });
  const many = (key, items, cls = "chips", after) => choices(cls, items, (x) => d[key].includes(x), (x) => { flip(d[key], x); after && after(); changed(); });
  const paper = (k) => o.subjects.find((s) => s.key === k);
  const extra = (q, cls = "chips") => {         // one of the extra questions; "none" clears the rest
    const { choices: c, several } = o.extra[q], items = Object.entries(c);
    if (!several) return choices(cls, items, (x) => d.extra[q] === x, (x) => { d.extra[q] = d.extra[q] === x ? "" : x; changed(); });
    const list = () => Array.isArray(d.extra[q]) ? d.extra[q] : (d.extra[q] = d.extra[q] ? [d.extra[q]] : []);
    return choices(cls, items, (x) => list().includes(x), (x) => { const l = list(); if (x === "none") d.extra[q] = l.includes(x) ? [] : [x]; else { flip(l, x); d.extra[q] = l.filter((y) => y !== "none"); } changed(); });
  };
  const several = "You can choose more than one.";
  const subjectName = (k) => (o.subjects.find((s) => s.key === k) || {}).name;
  const goalReady = () => d.goal === "gate" || (d.goal === "skill" && d.track) || (d.goal === "semester" && d.subjects.length);

  return {
    name: { title: "Hi! What should I call you?", hint: "I am Metro, your study guide. A few quick questions, then I make a plan only for you.",
      draw: () => [h("div", { class: "grid2" }, field("Your name", input("name", { autocomplete: "name", maxlength: 80 })), field("Mobile number (optional)", input("phone", { type: "tel", autocomplete: "tel", maxlength: 16 }), "Only the admin can see it"), field("Home city (optional)", input("city", { maxlength: 60 }))),
        block("Gender (optional)", one("gender", ["Female", "Male", "Other"].map((x) => [x, x]), "chips", true))],
      ok: () => !d.name.trim() ? "Write your name first" : d.phone && !/^(\+91|0)?[6-9]\d{9}$/.test(d.phone.replace(/[\s-]/g, "")) ? "Enter a 10-digit mobile number, or leave it empty" : "",
      say: () => d.name.trim() && `Nice to meet you, ${d.name.trim().split(" ")[0]}!` },

    college: { title: "Which college are you in?", hint: "You will see classmates from the same college, their streaks and new joiners.",
      draw: () => {
        const found = h("div", { class: "found" });
        const words = (s) => s.toLowerCase().replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter(Boolean);
        const list = () => {
          const w = words(d.college), hit = o.colleges.filter((c) => { const t = words(c).join(" "); return w.every((x) => t.includes(x)); }).slice(0, 6);
          found.hidden = !hit.length || !d.college.trim();
          found.replaceChildren(...hit.map((c) => h("button", { type: "button", class: c === d.college ? "on" : "", onclick: () => { d.college = c; box.value = c; list(); changed(); } }, c)));
        };
        const box = h("input", { value: d.college, placeholder: "For example: IET Lucknow", maxlength: 160, autocomplete: "off", oninput: (e) => { d.college = e.target.value; list(); changed(); } });
        list(); return [field("College name", box, "Pick it from the list. If it is not there, type the full name."), found, block("Where do you stay?", one("living", Object.entries(o.living), "chips", true))];
      },
      ok: () => /[a-z]{2}/i.test(d.college) ? "" : "Write your college name", say: () => o.colleges.includes(d.college) ? "Found it." : /[a-z]{3}/i.test(d.college) && "Not in the list? Write the full name and city. That works too." },

    class: { title: "Which year are you in?", hint: "This decides your AKTU subjects.",
      draw: () => {
        const sems = h("div"), pass = input("grad_year", { type: "number", inputmode: "numeric", min: 2024, max: 2040 });
        const paint = () => { const y = Math.ceil(d.semester / 2); sems.replaceChildren(d.semester ? block("Semester", one("semester", [2 * y - 1, 2 * y].map((n) => [n, "Semester " + n]), "chips")) : ""); };
        paint();
        return [choices("pick two", [[1, "1st year"], [2, "2nd year"], [3, "3rd year"], [4, "4th year"]], (y) => Math.ceil(d.semester / 2) === y, (y) => {
          if (Math.ceil(d.semester / 2) !== y) { d.semester = 2 * y - (new Date().getMonth() >= 6 ? 1 : 0); d.grad_year = pass.value = yearNow() + 4 - y; } paint(); changed(); }), sems,
          block("Branch", one("branch", o.branches.map((b) => [b, b]), "chips"), "Your papers depend on this."),
          h("div", { class: "grid2" }, field("AKTU roll number", input("roll", { maxlength: 20, inputmode: "text", autocomplete: "off", placeholder: "2200290100001" }), "13 digits, on your result or admit card. New student? Write your enrolment or admission number."), field("Section (optional)", input("section", { maxlength: 20 })), field("Passing year", pass, "The year your BTech ends"))];
      },
      ok: () => !d.semester ? "Choose your year" : !d.branch ? "Choose your branch" : !/^(?=.*\d{3})[a-z0-9/]{5,20}$/i.test((d.roll || "").replace(/[\s-]/g, "")) ? "Write your roll number. It has at least 5 letters or digits." : !(d.grad_year >= 2024 && d.grad_year <= 2040) ? "Write your passing year, for example 2028" : "",
      say: () => d.semester ? `${d.branch}, semester ${d.semester}.` : "" },

    papers: { title: "Choose your subjects", hint: () => `This is AKTU's list for ${d.branch}, semester ${d.semester}. Tap your electives, and remove what you don't have.`,
      draw: () => {
        const { groups, unsure } = planOf(o, d, d.semester), key = [d.branch, d.semester, firstYear(d)].join("|");
        if (d.papersFor !== key) { if (d.papersFor || !d.papers.length) d.papers = groups.filter((x) => !x.choose).flatMap((x) => x.papers.map((p) => p[1])); d.papersFor = key; }
        const listed = new Set(groups.flatMap((x) => x.papers.map((p) => p[1]))), others = h("div"), boxes = [];
        const toggle = (k) => { flip(d.papers, k); boxes.forEach((b) => b.paint()); more(); changed(); };
        const more = () => { const x = d.papers.filter((k) => !listed.has(k) && paper(k)); others.replaceChildren(x.length ? block("Added by you", choices("pick", x.map((k) => [k, paper(k).name, paper(k).code]), (k) => d.papers.includes(k), toggle)) : ""); };
        const rows = groups.map((x) => { const c = choices("pick", x.papers.map(([code, k]) => [k, paper(k).name, [code, otherName(o, paper(k))].filter(Boolean).join(". ")]), (k) => d.papers.includes(k), toggle); boxes.push(c); return block(x.name, c); });
        more();
        return [unsure && h("p", { class: "note warn" }, "I could not confirm this branch's official list for this semester, so this is the closest one. Match it with your exam form."), ...rows, others,
          paperSearch(o, d, (k) => d.papers.includes(k), toggle, () => true, "Not in the list? Add it here. Old names and codes work too."),
          h("p", { class: "soft small" }, d.semester < 3 ? "First-year papers changed for students who joined in 2026. Your passing year decides which list you see. Labs are not included." : "Labs, projects and a few open electives are not included.")];
      },
      ok: () => d.papers.length || d.semester === 8 ? "" : "Choose at least one subject", say: () => d.papers.length ? `${plural(d.papers.length, "subject")} chosen.` : "" },

    backs: { title: "Any back papers?", hint: "From any semester, as many as you have. Only you and the admin can see this.",
      skip: () => d.semester < 2,
      draw: () => {
        const area = h("div", { class: "stack lg" }), boxes = []; let open = d.backlogs.length > 0;
        const toggle = (k) => { flip(d.backlogs, k); boxes.forEach((b) => b.paint()); mine(); changed(); };
        const chosen = h("div", { "aria-live": "polite" }), mine = () => chosen.replaceChildren(d.backlogs.length ? h("p", { class: "note" }, h("b", {}, "Your backs: "), d.backlogs.map(subjectName).join(", ")) : "");
        const fill = () => {
          boxes.length = 0; if (!open) return area.replaceChildren();
          const rows = []; mine();
          for (let n = 1; n < d.semester; n++) {
            const c = choices("chips", planOf(o, d, n).groups.flatMap((x) => x.papers).map(([, k]) => [k, paper(k).name]), (k) => d.backlogs.includes(k), toggle); boxes.push(c); rows.push(block(`Semester ${n}`, c));
          }
          area.replaceChildren(chosen, paperSearch(o, d, (k) => d.backlogs.includes(k), toggle, (s) => Math.min(...s.sems) <= d.semester, "Write the name on your marksheet: Maths 1, M2, Engineering Mathematics-IV, KAS103…"), ...rows,
            h("p", { class: "soft small" }, "Some old papers now have a new name. AKTU may give you the new paper for an old back, so check the paper code on your exam form."));
        };
        fill();
        return [choices("pick two", [[0, "No, all clear"], [1, "Yes, I have back papers"]], (x) => !!x === open, (x) => { open = !!x; if (!x) d.backlogs.length = 0; fill(); changed(); }), area];
      }, ok: () => "", say: () => d.backlogs.length ? `${plural(d.backlogs.length, "back")}. I will give ${d.backlogs.length > 1 ? "them" : "it"} more time.` : "" },

    marks: { title: "How have your exams gone so far?", hint: "Be honest. Only you and the admin can see this.",
      draw: () => {
        const show = h("b", { class: "big num" }), slide = h("input", { type: "range", min: 4, max: 10, step: .1, value: d.cgpa || 7, "aria-label": "CGPA", oninput: (e) => { d.cgpa = +e.target.value; skip.checked = false; paint(); changed(); } });
        const skip = h("input", { type: "checkbox", checked: !d.cgpa, onchange: (e) => { d.cgpa = e.target.checked ? "" : +slide.value; paint(); changed(); } });
        const paint = () => { show.textContent = d.cgpa ? (+d.cgpa).toFixed(1) : "Not added"; slide.style.opacity = d.cgpa ? 1 : .45; }; paint();
        return [h("div", { class: "stack", style: "gap:4px" }, h("div", { class: "row between" }, h("h2", {}, "CGPA"), show), slide, h("label", { class: "check" }, skip, "No result yet, or I will add it later")),
          block("When do you really start for an exam?", extra("start", "pick two")), block("What goes wrong in the exam?", extra("trouble"), several)];
      }, ok: () => "", say: () => ({ night: "Then one unit a day from now. No more all-nighters.", week: "Then short one-shot videos come first.", month: "Good. A month is enough with a plan.", daily: "Great habit!" }[d.extra.start] || "") },

    skills: { title: "What can you already do?", hint: "Tap once for basic, twice for good, three times for strong. I will not waste your time on these.",
      draw: () => [choices("chips", o.skills.map((s) => [s.id, s.name]), (x) => d.skills[x], (x) => { const n = ((d.skills[x] || 0) + 1) % 4; n ? d.skills[x] = n : delete d.skills[x]; changed(); }, (x) => SKILL_LEVELS[d.skills[x] || 0]),
        h("p", { class: "soft" }, "Know none of these? That is fine, just continue.")],
      ok: () => "", say: () => { const n = Object.keys(d.skills).length; return n ? `${plural(n, "skill")} noted.` : ""; } },

    aim: { title: "What do you want after college?", hint: "I will add one small career step next to your studies.",
      draw: () => [block("Your plan after BTech", many("career", Object.entries(o.careers).map(([k, v]) => [k, v]), "pick two"), several), block("Which companies do you dream of?", extra("companies"), several), block("Which fields interest you?", many("interests", o.tracks.map((t) => [t.id, t.name])), "The first one you tap becomes your career track. New videos on all of them reach your notifications.")],
      ok: () => d.career.length ? "" : "Choose at least one. You can change it later.", say: () => d.interests.length && `Career track: ${o.tracks.find((t) => t.id === d.interests[0]).name}.` },

    goal: { title: "What should we work on now?", hint: "Pick the main one. You can switch any time.",
      draw: () => [one("goal", [["semester", "Semester exam", "Unit-wise plan for your AKTU papers", "book"], ["skill", "Learn a skill", "Placements, web, data, AI, cloud or security", "bolt"], ["gate", "GATE CS", "The full GATE syllabus", "cap"]])],
      ok: () => d.goal ? "" : "Choose your goal" },

    pick: { title: () => d.goal === "skill" ? "Which skill first?" : "Which papers?", hint: () => d.goal === "skill" ? "One path at a time works best." : "All your subjects are on. Tap to remove what you don't want help with now.",
      skip: () => d.goal === "gate" || (d.section === "papers" && d.goal !== "semester"),
      draw: () => {
        if (d.goal === "skill") return [one("track", o.tracks.map((t) => [t.id, t.name, t.blurb]))];
        const back = d.backlogs.filter((k) => !d.papers.includes(k)), key = [...d.papers, "|", ...back].join();
        if (d.pickedFor !== key) { d.subjects = [...d.papers, ...back]; d.pickedFor = key; }
        const row = (list) => many("subjects", list.map((k) => [k, paper(k).name, paper(k).code]), "pick");
        return [d.papers.length ? block(`Semester ${d.semester}`, row(d.papers)) : h("p", { class: "note warn" }, "No subject is chosen for this semester. Go back and choose your subjects, or pick another goal."), back.length ? block("Back papers", row(back), "Keep only those you will write this time.") : ""];
      }, ok: () => goalReady() ? "" : d.goal === "skill" ? "Choose one skill" : "Choose at least one paper" },

    levels: { title: "How well do you know these?", hint: "A rough guess is enough. The AI quiz checks it next.", skip: () => d.section === "papers" && d.goal !== "semester",
      draw: () => {
        const rows = h("div", {}, h("p", { class: "soft" }, "Loading…")), about = h("textarea", { placeholder: "Example: mujhe SQL aati hai, normalization nahi aata", maxlength: 1000, value: d.about, "aria-label": "Tell me in your own words", oninput: (e) => { d.about = e.target.value; changed(); } }), out = h("span", { role: "status" });
        const load = async (read) => {
          const g = await api("groups", { goal: d.goal, track: d.track, subjects: d.subjects, about: read ? d.about : "", skills: d.skills });
          for (const [id, x] of Object.entries(g.hints)) if (read || d.ratings[id] === undefined) d.ratings[id] = x.level;
          d.groups = g.groups.map((x) => ({ id: x.id, name: x.name }));
          d.hard = d.hard.filter((x) => d.groups.some((y) => y.id === x));
          const n = Object.values(g.hints).filter((x) => x.phrase !== "from your skills").length;
          if (read) out.replaceChildren(h("span", { class: "tag " + (n ? "good" : "warn") }, n ? `Filled ${plural(n, "level")}` : "No topic from your goal found. Name the topic, like “SQL nahi aati”."));
          rows.replaceChildren(...g.groups.map((x) => h("div", { class: "lvl" }, h("div", { class: "row between" }, h("div", { class: "tight" }, h("h3", {}, x.name), x.code && !["SKILL", "GATE"].includes(x.code) && h("span", { class: "soft small" }, x.code)),
            choices("chips", [[x.id, "Hard for me"]], () => d.hard.includes(x.id), () => { flip(d.hard, x.id); changed(); })), choices("seg", LEVELS.map((l, i) => [i, l]), (i) => d.ratings[x.id] === i, (i) => { d.ratings[x.id] = i; changed(); }))));
          changed();
        };
        load().catch((e) => rows.replaceChildren(h("p", { class: "note bad" }, e.message)));
        return [h("div", { class: "card field stack" }, h("h3", {}, "Or just tell me in Hindi, Hinglish or English"), about, h("div", { class: "row" }, h("button", { type: "button", class: "btn small", onclick: () => load(true).catch((e) => toast(e.message)) }, "Read my text"), out)), rows];
      }, ok: () => "", say: () => d.hard.length ? `${plural(d.hard.length, "hard topic")} will get more time.` : "Anything left blank counts as new to you." },

    exam: { title: () => d.goal === "skill" ? "By when do you want to finish?" : d.goal === "semester" ? "When is each exam?" : "When is your exam?",
      hint: () => d.goal === "semester" ? "The nearest exam comes first in your plan. Leave a date empty if AKTU has not announced it, and add it later from My subjects." : "I fit the plan to your real days and keep time for revision.",
      skip: () => d.section === "papers" && d.goal !== "semester",
      draw: () => {
        const far = (block("How far do you want to go?", one("target", Object.entries(AIMS).map(([k, v]) => [k, ...v]))));
        if (d.goal === "semester") {
          for (const k of d.subjects) d.exam_dates[k] ||= "";
          const order = h("div", { "aria-live": "polite" }), rough = h("div", { class: "stack" }), other = h("input", { type: "date", min: localDate(), value: d.exam_date, oninput: (e) => { d.exam_date = e.target.value; changed(); } });
          rough.append(block("For subjects without a date", field("Exams start around (optional)", other), "Only a rough guess, so the plan knows how much time there is."));
          const paint = () => {
            const known = d.subjects.filter((k) => d.exam_dates[k] >= localDate()).sort((a, b) => d.exam_dates[a] < d.exam_dates[b] ? -1 : 1);
            rough.hidden = d.subjects.every((k) => d.exam_dates[k]);
            order.replaceChildren(known.length ? h("div", { class: "note stack", style: "gap:6px" }, h("b", {}, "Your exams in order"), h("ol", { style: "padding-left:22px" }, known.map((k) => h("li", {}, `${subjectName(k)}, ${day(d.exam_dates[k])}: ${daysLeft(d.exam_dates[k])}`)))) : "");
          };
          paint();
          return [examRows(d.subjects.map((k) => ({ key: k, name: paper(k).name, code: paper(k).code, back: d.backlogs.includes(k), date: d.exam_dates[k] })), (k, v) => { d.exam_dates[k] = v; paint(); changed(); }), order, rough, far];
        }
        const date = h("input", { type: "date", min: inDays(1), value: d.exam_date, oninput: (e) => { d.exam_date = e.target.value; quick.replaceChildren(pills()); info(); changed(); } }), quick = h("div"), note = h("p", { class: "note", "aria-live": "polite" });
        const pills = () => choices("chips", [[14, "2 weeks"], [30, "1 month"], [60, "2 months"], [90, "3 months"], [180, "6 months"], [0, "Not decided"]], (n) => n ? d.exam_date === inDays(n) : !d.exam_date, (n) => { d.exam_date = date.value = n ? inDays(n) : ""; info(); changed(); });
        const info = () => { const n = d.exam_date ? studyDaysUntil(d.exam_date, d.study_days) : 0; note.textContent = n ? `${plural(n, "study day")} left. At ${d.hours} h a day that is about ${Math.round(n * d.hours)} hours.` : "No date yet. I will order the topics and you can add a date later."; };
        quick.append(pills()); info();
        return [quick, field("Or pick the exact date", date), note, d.goal !== "skill" && far];
      }, ok: () => {
        const saved = S.me.profile.exam_dates || {}, past = d.goal === "semester" && d.subjects.find((k) => d.exam_dates[k] && d.exam_dates[k] < localDate() && d.exam_dates[k] !== saved[k]);
        if (past) return `The exam date of ${subjectName(past)} has already passed`;
        return d.exam_date && d.exam_date <= localDate() && (d.goal !== "semester" || d.exam_date !== S.me.profile.exam_date) ? "The date must be in the future" : "";
      }, say: () => { const n = d.goal === "semester" ? d.subjects.filter((k) => !d.exam_dates[k]).length : 0; return n ? `${plural(n, "subject")} without a date.` : ""; } },

    routine: { title: "When do you study?", hint: "Pick what you can really keep. Your streak depends on it.",
      draw: () => {
        const big = h("b", { class: "big num" }), paint = () => { big.textContent = `${d.hours} h a day`; }; paint();
        return [h("div", { class: "stack", style: "gap:4px" }, h("div", { class: "row between" }, h("h2", {}, "Daily hours"), big), h("input", { type: "range", min: .5, max: 10, step: .5, value: d.hours, "aria-label": "Hours a day", oninput: (e) => { d.hours = +e.target.value; paint(); changed(); } })),
          block("Study days", choices("chips days", DAYS.map((x, i) => [i, x]), (i) => d.study_days.includes(i), (i) => { flip(d.study_days, i); changed(); }), "Rest days never break your streak."),
          block("Best time for you", many("best_time", Object.entries(SLOTS).map(([k, v]) => [k, ...v]), "pick two"), "You can choose more than one. I remind you once a day if the app is open."),
          block("One sitting", one("session", o.sessions.map((n) => [n, `${n} minutes`]), "chips"))];
      }, ok: () => !d.study_days.length ? "Choose at least one study day" : !d.best_time.length ? "Choose your best time" : "", say: () => `${Math.round(d.hours * d.study_days.length * 10) / 10} hours a week, ${plural(Math.max(1, Math.round(d.hours * 60 / d.session)), "sitting")} a day.` },

    tools: { title: "What do you study with?", hint: "So I don't suggest things you cannot use.",
      draw: () => [block("Your devices", extra("device"), several), block("Your internet", extra("net")), block("Where do you usually study?", extra("place"), several)],
      ok: () => "", say: () => ({ data: "Notes come higher, so you save data.", weak: "Notes come higher, videos can wait for good internet." }[d.extra.net] || "") },

    style: { title: "How do you learn best?", hint: "This changes which videos and notes come first.",
      draw: () => [block("Language", one("language", [["hi", "Hindi or Hinglish"], ["en", "English"], ["any", "Both are fine"]], "chips")),
        block("You like", many("format", [["video", "Videos"], ["notes", "Notes"], ["practice", "Practice questions"]]), "Choose one or more. Leave empty for a mix."),
        block("Your biggest problems", choices("pick two", Object.entries(o.problems), (x) => d.difficulty.includes(x), (x) => { flip(d.difficulty, x); if (x === "focus" && d.difficulty.includes(x)) d.session = 25; changed(); }), several)],
      ok: () => "", say: () => d.difficulty.map((x) => ({ focus: "Short 25-minute sittings.", forget: "Revision comes back sooner.", concepts: "Easier videos first.", time: "One-shot videos first.", exam: "More practice sets.", start: "One clear next step, always." }[x])).slice(-2).join(" ") },

    habits: { title: "Two last things about studying", hint: "I turn these into one small tip every day.",
      draw: () => [block("What breaks your focus?", extra("distract"), several), block("What have you used till now?", extra("help"), several)], ok: () => "", say: () => "" },

    privacy: { title: "Who can see you?", hint: "Phone, email, roll number, marks and back papers are never shown to other students.",
      draw: () => {
        const chat = h("p", { class: "soft small", "aria-live": "polite" }), tell = () => { chat.textContent = d.show_to === "none" ? "You are hidden, so you cannot chat with other students." : "They see your first name, branch, semester, section, goal, skills, streak and finished units."; }; tell();
        return [block("My profile is shown to", choices("pick", Object.entries(o.show_to), (x) => d.show_to === x, (x) => { d.show_to = x; tell(); changed(); })), chat,
          h("div", { class: "card field" }, [["chat", "Students who can see me may send me messages"], ["share", "Tell them when I join, finish a unit or hit a streak"], ["notify_class", "Notify me about my classmates"], ["notify_aktu", "Notify me about new AKTU exam, result and form circulars"], ["notify_videos", "Notify me about new videos on my subjects"]].map(([k, l]) => { const c = check(l, d[k]); c.firstChild.onchange = (e) => { d[k] = e.target.checked; changed(); }; return c; }))];
      }, ok: () => "" },

    ready: { title: () => `${d.name.trim().split(" ")[0]}, this is what I understood`, hint: "Tap Edit if something is wrong.", mood: "wow",
      draw: () => {
        const names = d.goal === "gate" ? "GATE CS" : d.goal === "skill" ? o.tracks.find((t) => t.id === d.track).name : d.subjects.map(subjectName).join(", ");
        const hard = (d.groups || []).filter((g) => d.hard.includes(g.id)).map((g) => g.name), strong = Object.entries(d.skills).filter(([, v]) => v > 1).map(([k]) => o.skills.find((s) => s.id === k).name);
        const dated = d.subjects.filter((k) => d.exam_dates[k] >= localDate()).sort((a, b) => d.exam_dates[a] < d.exam_dates[b] ? -1 : 1);
        const track = d.interests.length && o.tracks.find((t) => t.id === d.interests[0]).name, off = DAYS.filter((_, i) => !d.study_days.includes(i));
        const rows = [["papers", `${d.branch}, semester ${d.semester}`, d.papers.map(subjectName).join(", ") || "No subjects chosen."], ["goal", names, d.goal === "semester" ? "" : d.exam_date ? `Finish by ${day(d.exam_date)}. ${plural(studyDaysUntil(d.exam_date, d.study_days), "study day")} left.` : "No date yet, so only the order matters."],
          d.goal === "semester" && ["exam", dated.length ? `First exam: ${subjectName(dated[0])}, ${day(d.exam_dates[dated[0]])}` : d.exam_date ? `Exams start around ${day(d.exam_date)}` : "No exam date yet", dated.length ? `${dated.length} of ${plural(d.subjects.length, "subject")} with a date. The nearest exam comes first.` : "Add the dates when AKTU announces them. Your plan follows them."],
          ["routine", `${d.hours} h a day, ${d.study_days.length} days a week`, `In ${d.session}-minute sittings, best in the ${d.best_time.join(" and ")}.${off.length ? ` ${off.join(", ")} off.` : ""}`],
          ["levels", hard.length ? `More time for ${hard.join(", ")}` : "Equal time for every topic", strong.length ? `Less time where you are already good: ${strong.join(", ")}.` : "The quiz will find what you already know."],
          d.backlogs.length && ["backs", `Backs: ${d.backlogs.map(subjectName).join(", ")}`, "Marked as weak, so they get more time."],
          ["style", { hi: "Hindi or Hinglish", en: "English", any: "Hindi and English" }[d.language] + ", " + (d.format.length ? d.format.map((x) => ({ video: "videos", notes: "notes", practice: "practice" }[x])).join(" and ") + " first" : "a mix of videos and notes"), steps.style.say() || "Likes and dislikes will tune this further."],
          track && d.goal !== "skill" && ["aim", `Side track: ${track}`, `One small step at a time, for “${d.career.map((x) => o.careers[x]).join(", ")}”.`]].filter(Boolean);
        return [h("ul", { class: "got" }, rows.map(([id, a, b], i) => h("li", { style: `--line:var(--l${i % 7})` }, h("i"), h("div", { class: "tight" }, h("h3", {}, a), h("p", { class: "soft" }, b)), h("button", { type: "button", class: "btn small", "aria-label": "Edit: " + a, onclick: () => d.jump(id) }, "Edit"))))];
      }, ok: () => "" },
  };
}
let steps;
const daysTo = (date) => Math.round((new Date(date + "T12:00") - new Date(localDate() + "T12:00")) / 864e5);
const daysLeft = (date) => { const n = daysTo(date); return n < 0 ? "exam over" : n === 0 ? "exam today" : n === 1 ? "exam tomorrow" : `${n} days left`; };
// one row and one date for each subject
function examRows(rows, set) {
  return h("div", { class: "exams" }, rows.map((r) => {
    const left = h("span", { class: "small num" }), tell = (v) => { left.textContent = v ? daysLeft(v) : "Not announced yet"; }; tell(r.date);
    return h("div", { class: "exam", style: lineStyle(r.key) }, h("i"), h("div", { class: "tight" }, h("b", {}, r.name), h("span", { class: "soft small" }, r.code, r.back ? ", back paper" : "")),
      h("div", { class: "tight" }, h("input", { type: "date", min: localDate(), value: r.date || "", "aria-label": "Exam date of " + r.name, oninput: (e) => { tell(e.target.value); set(r.key, e.target.value); } }), left));
  }));
}

async function setupPage(app, section) {
  const o = await opts(), p = S.me.profile, fresh = !p.goal, key = "setup3-" + S.me.user.key;
  const list = [...(SECTIONS[section] || WHOLE)], whole = !SECTIONS[section];
  const d = { name: S.me.user.name, phone: "", city: "", gender: "", college: "", living: "", section: "", roll: "", grad_year: "", cgpa: "", track: "", goal: "", exam_date: "", target: "good", show_to: "college", extra: {},
    ...Object.fromEntries(Object.entries(p).filter(([, v]) => v !== null)), branch: p.branch || o.branches[0], skills: { ...(p.skills || {}) }, ratings: { ...(p.ratings || {}) }, study_days: p.study_days && p.study_days.length ? [...p.study_days] : [0, 1, 2, 3, 4, 5, 6],
    share: fresh || !!p.share, chat: !!p.chat, notify_class: !!p.notify_class, notify_videos: !!p.notify_videos, notify_aktu: !!p.notify_aktu };
  d.extra = { ...(p.extra || {}) }; d.exam_dates = { ...(p.exam_dates || {}) };
  for (const k of LISTS) d[k] = [...(p[k] || [])];
  if (d.papers.length) { d.papersFor = [d.branch, d.semester, firstYear(d)].join("|"); if (p.goal === "semester") d.pickedFor = [...d.papers, "|", ...d.backlogs.filter((k) => !d.papers.includes(k))].join(); }
  if (!whole && !d.roll && !list.includes("class")) list.unshift("class");          // roll number and subjects are needed since the last update
  if (!whole && !d.papers.length && list.includes("pick") && !list.includes("papers")) list.splice(list.indexOf("pick"), 0, "papers");
  let at = 0, saving = false, back = null;
  if (whole) try { const old = JSON.parse(localStorage.getItem(key)); if (old) { Object.assign(d, old.d); at = Math.min(old.at, list.length - 1); } } catch { /* start clean */ }
  const keep = () => { if (whole) localStorage.setItem(key, JSON.stringify({ at, d })); };
  const say = h("p", { class: "soft", "aria-live": "polite" }), err = h("p", { class: "note bad", role: "alert", hidden: true });
  const changed = () => { err.hidden = true; say.textContent = (steps[list[at]].say && steps[list[at]].say()) || ""; keep(); };
  Object.defineProperty(d, "section", { value: section, enumerable: false });
  steps = setupSteps(o, d, changed); const val = (x) => typeof x === "function" ? x() : x;
  Object.defineProperty(d, "jump", { value: (id) => { back = list.length - 1; at = list.indexOf(id); draw(); }, enumerable: false });
  const skipped = (i) => steps[list[i]].skip && steps[list[i]].skip();
  const move = (n) => { do at += n; while (list[at] && skipped(at)); draw(); };
  const isLast = () => !list.slice(at + 1).some((_, i) => !skipped(at + 1 + i));

  async function save() {
    S.me = await api("student", { ...d, name: d.name.trim() });
    if (d.goal && (section !== "me" || (p.semester === d.semester && p.branch === d.branch))) S.me = await api("goal", d);
    localStorage.removeItem(key);
  }
  async function next() {
    if (saving) return;
    const bad = steps[list[at]].ok(); if (bad) { err.textContent = bad; err.hidden = false; err.scrollIntoView({ block: "center" }); return; }
    if (!isLast()) { if (back !== null && !["goal", "class", "papers", "backs", "pick", "levels"].includes(list[at])) { at = back; back = null; return draw(); } return move(1); }
    saving = true; btn.disabled = true;
    try {
      const old = JSON.stringify([p.goal, p.track, [...(p.subjects || [])].sort()]); await save();
      const n = S.me.profile; S.lastNote = 0;
      const same = p.quiz_done && old === JSON.stringify([n.goal, n.track, [...(n.subjects || [])].sort()]);
      if (section === "me" && (n.semester !== p.semester || n.branch !== p.branch)) { toast("Now choose your subjects."); return go("setup/papers"); }
      if (whole) party();
      go(same ? "profile" : "quiz"); if (same) toast("Saved. Your plan is updated.");
    } catch (e) { err.textContent = e.message; err.hidden = false; err.scrollIntoView({ block: "center" }); }
    finally { saving = false; btn.disabled = false; }
  }
  const btn = h("button", { type: "submit", class: "btn main" });
  function draw() {
    const s = steps[list[at]], last = isLast(), x = (at / Math.max(1, list.length - 1)) * 100; err.hidden = true;
    btn.textContent = last ? (whole ? "Make my roadmap" : "Save") : back !== null && !["goal", "pick"].includes(list[at]) ? "Done" : "Continue";
    const title = h("h1", { tabindex: -1 }, val(s.title));
    app.replaceChildren(h("form", { class: "setup", novalidate: true, onsubmit: (e) => { e.preventDefault(); next(); } },
      h("header", {}, h("b", { class: "num" }, `${at + 1} of ${list.length}`), h("div", { class: "stops", role: "progressbar", "aria-label": "Questions", "aria-valuemin": 1, "aria-valuemax": list.length, "aria-valuenow": at + 1 }, h("u", { style: `width:${x}%` }), list.length > 1 && list.map((_, i) => h("i", { class: i === at ? "at" : i < at ? "on" : "", style: `left:${(i / (list.length - 1)) * 100}%` }))),
        themeButton(), fresh ? h("button", { type: "button", class: "link", style: "color:inherit", onclick: logout }, "Log out") : h("a", { href: "#/profile", style: "color:inherit" }, "Close")),
      h("section", { id: "main" }, h("div", { class: "ask" }, buddy(s.mood || ["happy", "think"][at % 2]), h("div", {}, title, h("p", { class: "soft" }, val(s.hint)))), ...s.draw().filter(Boolean), err),
      h("footer", {}, h("div", {}, at > 0 ? h("button", { type: "button", class: "btn", onclick: () => { back = null; move(-1); } }, "Back") : h("span"), say, btn))));
    changed(); scrollTo(0, 0); title.focus({ preventScroll: true });
  }
  draw();
}
