"use strict";
// Syllabus, AKTU circulars, classmates' profiles and the chat between students.
const ext = (href, text, cls) => h("a", { href, target: "_blank", rel: "noopener", class: cls }, text);

// ---------- syllabus ----------
P.syllabus = async (main) => {
  const d = await api("syllabus"), keys = Object.keys(d.subjects), box = h("div", { class: "stack" }), hint = h("p", { class: "soft", role: "status" });
  const list = keys.map((k) => ({ key: k, name: d.subjects[k].name, code: d.subjects[k].codes, also: d.subjects[k].also, scheme: "" }));
  const rank = (k) => d.backs.includes(k) ? 0 : d.now.includes(k) ? 1 : 2;       // the student's own papers come first
  let view = "now"; const search = h("input", { type: "search", placeholder: "For example: M4, DBMS, normalization", oninput: () => draw() });
  const unit = (u) => h("li", { class: "unit" }, h("div", { class: "tight" }, h("h3", {}, `Unit ${u.n}: ${u.title}`), h("p", { class: "soft" }, u.keywords.join(", ") + "."), h("span", { class: "small soft num" }, `About ${u.hours} h. ${u.done ? "Completed." : `Your level ${pct(u.mastery)}.`}`)), h("a", { class: "btn small", href: "#/topic/" + u.id, "aria-label": "Study " + u.title }, u.done ? "Revise" : "Study"));
  const paper = (k, open) => {
    const s = d.subjects[k], lead = s.also.filter((x) => x.length > 3).slice(0, 2), body = h("div", { class: "stack", hidden: true });
    const fill = () => { if (!body.childElementCount) body.append(h("ol", {}, s.units.map(unit)), h("div", { class: "row" }, ext(s.pdf, "Official AKTU syllabus (PDF)", "btn small"), h("a", { class: "btn small", href: "#/papers/" + k }, "Old papers"), s.units.length && h("a", { class: "btn small", href: "#/library/" + s.units[0].id }, "Unit 1 lectures"))); };
    const el = h("details", { class: "card paper", style: lineStyle(s.units[0].id), open: !!open, ontoggle: () => { if (el.open) fill(); body.hidden = !el.open; } }, h("summary", {}, h("i", { class: "st" }), h("span", { class: "tight" }, h("b", {}, s.name), h("span", { class: "soft small" }, `${s.code}${lead.length ? `. Also called ${lead.join(", ")}` : ""}`))), body);
    if (open) { fill(); body.hidden = false; } return el;
  };
  function draw() {
    const q = search.value.trim();
    if (q) {
      const byName = findPapers({ subjects: list }, q, "").map((s) => s.key).sort((a, b) => rank(a) - rank(b)), low = q.toLowerCase();
      const byTopic = low.length > 2 ? keys.filter((k) => !byName.includes(k) && d.subjects[k].units.some((u) => (u.title + " " + u.keywords.join(" ")).toLowerCase().includes(low))).slice(0, 12) : [];
      hint.textContent = byName.length + byTopic.length ? "" : "Nothing found. Try the short name or the paper code.";
      return box.replaceChildren(...byName.map((k, i) => paper(k, i === 0)), byTopic.length ? h("h2", {}, "Papers with this topic") : "", ...byTopic.map((k) => paper(k)));
    }
    hint.textContent = "";
    if (view === "now") return box.replaceChildren(...(d.now.length ? d.now.map((k) => paper(k)) : [h("p", { class: "note" }, "No subject chosen for this semester. ", h("a", { href: "#/setup/papers" }, "Choose your subjects"))]), d.chosen ? "" : h("p", { class: "note warn" }, "These are the core papers only. ", h("a", { href: "#/setup/papers" }, "Choose your subjects to add electives")));
    if (view === "backs") return box.replaceChildren(...(d.backs.length ? d.backs.map((k) => paper(k)) : [h("p", { class: "note" }, "You have not added any back paper. ", h("a", { href: "#/setup/papers" }, "Add one"))]));
    const s = d.sems[view - 1];
    box.replaceChildren(...(d.unsure.includes(s.n) ? [h("p", { class: "note warn" }, "I could not confirm this branch's official list for this semester. Match it with AKTU's PDF.")] : []), ...s.groups.flatMap((g) => [h("h2", { style: "margin-top:8px" }, g.name), ...g.papers.map((k) => paper(k))]));
  }
  main.replaceChildren(head("Syllabus", `${d.branch}, semester ${d.semester}. Unit by unit, with AKTU's own PDF for each paper.`), h("div", { class: "stack lg" },
    h("section", { class: "stack" }, field("Find a paper or a topic", search, "Old names work too, like Maths 1 or M2."),
      choices("chips", [["now", "My subjects"], ["backs", `My backs${d.backs.length ? ` (${d.backs.length})` : ""}`], ...d.sems.map((s) => [s.n, "Sem " + s.n])], (x) => view === x, (x) => { view = x; search.value = ""; draw(); })), hint, box,
    h("p", { class: "soft small" }, "Units are written in short words for study. The official PDF is final. ", ext(d.index, "All AKTU syllabus files"))));
  draw();
};

// ---------- my subjects: exam dates, and each subject to study on its own ----------
const subjectCard = (s) => h("a", { class: "card oldcard", href: "#/subject/" + s.key, style: lineStyle(s.key) }, h("i", { class: "st" }), h("div", { class: "tight" }, h("b", {}, s.name),
  h("span", { class: "small num" }, s.date ? `${day(s.date)}, ${daysLeft(s.date)}` : "No exam date yet"), h("span", { class: "soft small num" }, `${s.done} of ${plural(s.units, "unit")} done${s.back ? ", back paper" : ""}`)));
P.subjects = async (main) => {
  const d = await api("subjects"), dates = {}, list = h("div", { class: "grid2" }), box = h("div"), note = h("p", { class: "small", role: "status" });
  const btn = h("button", { class: "btn main", onclick: async () => { btn.disabled = true; try { draw(await api("subjects", { dates })); note.textContent = "Saved. Your roadmap and daily plan follow these dates now."; } catch (e) { toast(e.message); } btn.disabled = false; } }, "Save dates");
  const draw = (x) => { list.replaceChildren(...x.subjects.map(subjectCard)); for (const s of x.subjects) dates[s.key] = s.date; box.replaceChildren(examRows(x.subjects, (k, v) => { dates[k] = v; note.textContent = "Not saved yet"; })); };
  if (!d.subjects.length) return main.replaceChildren(head("My subjects"), h("p", { class: "note" }, "No subject chosen yet. ", h("a", { href: "#/setup/papers" }, "Choose your subjects")));
  draw(d);
  const missing = d.subjects.some((x) => x.in_plan && !x.asked);       // then the dates come first
  const cards = h("section", { class: "stack" }, list, h("div", {}, h("a", { class: "btn small", href: "#/setup/papers" }, "Change subjects and backs")));
  const dateBox = h("section", { class: "card stack" }, h("h2", {}, "Exam dates"), h("p", { class: "soft" }, d.goal === "semester" ? "Leave a date empty if AKTU has not announced it." : "Your goal is not the semester exam now, so the roadmap does not use these dates."), box, h("div", { class: "row" }, btn, note), h("a", { href: "#/circulars" }, "Look for the date sheet in AKTU circulars"));
  main.replaceChildren(head("My subjects", "Open any subject and study it, or set its exam date. The nearest exam comes first."), h("div", { class: "cols", style: "grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))" }, missing ? [dateBox, cards] : [cards, dateBox]));
};
P.subject = async (main, key) => {
  const d = await api("subject/" + key), m = d.mine, n = d.units.find((u) => u.id === d.next), first = n || d.units[0];
  const unit = (u) => h("li", { class: "unit" }, h("div", { class: "tight" }, h("h3", {}, `Unit ${u.n}: ${u.title}`), h("p", { class: "soft" }, u.keywords.slice(0, 8).join(", ") + "."), h("span", { class: "small soft num" }, `About ${u.hours} h. ${u.done ? "Completed." : `Your level ${pct(u.mastery)}.`}`)),
    h("div", { class: "row", style: "gap:8px" }, h("a", { class: "btn small main", href: "#/topic/" + u.id, "aria-label": "Study " + u.title }, u.done ? "Revise" : "Study"), h("a", { class: "btn small", href: "#/check/" + u.id, "aria-label": "Quiz on " + u.title }, "Quiz"), u.videos ? h("a", { class: "btn small", href: "#/library/" + u.id, "aria-label": "Lectures on " + u.title }, plural(u.videos, "lecture")) : ""));
  main.replaceChildren(h("div", { style: lineStyle(key) }, h("section", { class: "now", style: "margin-bottom:24px" }, h("div", { class: "row" }, h("span", { class: "tag" }, d.code), m && m.back && h("span", { class: "tag" }, "Back paper"), m && h("span", { class: "tag" }, m.date ? `Exam ${day(m.date)}, ${daysLeft(m.date)}` : "No exam date yet")),
      h("h1", { tabindex: -1 }, d.name), h("p", {}, n ? `Start with unit ${n.n}: ${n.title}.` : "You know every unit. Revise, or practise the old papers."), h("div", { class: "row" }, h("a", { class: "btn sun", href: "#/topic/" + first.id }, n ? "Start learning" : "Revise unit 1"), timerButton(first.id, true), m && h("a", { class: "btn ghost", href: "#/subjects" }, m.date ? "Change exam date" : "Add exam date"))),
    h("div", { class: "cols" }, h("div", { class: "stack lg" }, h("section", { class: "card field" }, h("h2", {}, "All units"), h("ol", { class: "units" }, d.units.map(unit))), h("section", {}, h("div", { class: "title-row" }, h("h2", {}, `Videos and notes for unit ${first.n}`), h("a", { href: "#/topic/" + first.id }, "See all")), resourceList(d.resources, first.id))),
      h("div", { class: "stack" }, h("section", { class: "card field stack" }, h("h2", {}, "Most important questions"), d.top.length ? [d.old && h("p", { class: "soft small" }, `From the old subject ${d.old}. Match it with your syllabus.`), h("ul", { class: "qs" }, d.top.map((r) => h("li", {}, h("b", {}, r.title), h("span", { class: "soft small num" }, `Unit ${r.unit}, in ${r.papers} of ${plural(d.papers, "paper")}`), r.ask.map((q) => h("span", { class: "small" }, q))))), h("a", { href: "#/papers/" + key }, "All important questions and papers")] : h("p", { class: "soft" }, "I found no real old paper of this subject yet.")),
        h("section", { class: "card field stack" }, h("h2", {}, "Syllabus"), h("div", {}, ext(d.pdf, "Official AKTU syllabus (PDF)", "btn small")), h("a", { href: "#/subjects" }, "All my subjects"))))));
};

// ---------- old papers and what matters most in them ----------
const LEVEL = { must: ["Do first", "bad"], next: ["Do next", "warn"], later: ["If time is left", ""] };
P.papers = async (main, key) => key ? onePaper(main, key) : paperList(main);
async function paperList(main) {
  const d = await api("papers"), keys = Object.keys(d.subjects), box = h("div", { class: "grid2" }), hint = h("p", { class: "soft", role: "status" });
  const list = keys.map((k) => ({ key: k, name: d.subjects[k].name, code: d.subjects[k].code, also: d.subjects[k].also, scheme: "" }));
  let view = d.now.length ? "now" : "all"; const search = h("input", { type: "search", placeholder: "For example: M4, DBMS, KCS501", oninput: () => draw() });
  const card = (k) => { const s = d.subjects[k]; return h("a", { class: "card oldcard", href: "#/papers/" + k, style: lineStyle(k) }, h("i", { class: "st" }), h("div", { class: "tight" }, h("b", {}, s.name),
    h("span", { class: "soft small num" }, s.papers ? `${plural(s.papers, "paper")}, ${s.from === s.to ? s.to : `${s.from} to ${s.to}`}` : "No old paper found yet"), s.papers && s.top.length ? h("span", { class: "small" }, "Most asked: " + s.top.join("; ")) : "")); };
  function draw() {
    const q = search.value.trim(), show = q ? findPapers({ subjects: list }, q, "").map((s) => s.key) : view === "now" ? d.now : view === "backs" ? d.backs : view === "all" ? keys : keys.filter((k) => d.subjects[k].sems.includes(view));
    hint.textContent = q && !show.length ? "Nothing found. Try the short name or the paper code." : ""; box.replaceChildren(...show.filter((k) => d.subjects[k]).map(card));
    if (!q && !show.length) box.replaceChildren(h("p", { class: "note" }, view === "backs" ? "You have not added any back paper. " : "No subject chosen for this semester. ", h("a", { href: "#/setup/papers" }, view === "backs" ? "Add one" : "Choose your subjects")));
  }
  main.replaceChildren(head("Old papers", `The AI compared ${d.questions.toLocaleString("en-IN")} questions from ${d.total} real AKTU papers of the last 10 sessions. Open a subject to see its most important questions.`), h("div", { class: "stack lg" },
    h("section", { class: "stack" }, field("Find a subject", search, "Old names work too, like Maths 4 or M4."),
      choices("chips", [["now", "My subjects"], ["backs", `My backs${d.backs.length ? ` (${d.backs.length})` : ""}`], ["all", "All"], ...[1, 2, 3, 4, 5, 6, 7, 8].map((n) => [n, "Sem " + n])], (x) => view === x, (x) => { view = x; search.value = ""; draw(); })), hint, box,
    h("section", { class: "card field stack" }, h("h2", {}, "Preparing for GATE?"), h("p", {}, "The GATE organisers share all papers with answer keys for free. The AI has not compared GATE papers yet."), h("div", {}, ext("https://gate2027.iitm.ac.in/download", "Official GATE papers and keys", "btn small")))));
  draw();
}
async function onePaper(main, key) {
  const d = await api("papers/" + key), back = h("p", {}, h("a", { href: "#/papers" }, "All subjects"));
  if (!d.papers.length) return main.replaceChildren(head(d.name, `${d.code}. Old papers`), h("div", { class: "stack" }, h("p", { class: "note warn" }, "I could not find any real old paper of this subject, so there is no important list. Nothing here is guessed."), h("div", { class: "row" }, h("a", { class: "btn", href: "#/syllabus" }, "Open the syllabus"), ext(d.site, "Look for a paper online", "btn")), back));
  const weak = (r) => r.score * (1.15 - (r.mastery ?? .5)), have = new Set(d.papers.map((p) => p.session)), few = have.size < 4; let mine = false, all = false;
  const when = (q) => `${q.sessions.length > 4 ? q.sessions.slice(0, 4).join(", ") + ` and ${q.sessions.length - 4} more` : q.sessions.join(", ")}. ${q.marks.join(" to ")} marks`;
  const box = h("div", { class: "stack lg" }), row = (r) => h("li", { class: "pyq" }, h("div", { class: "tight" }, h("h3", {}, r.title), h("span", { class: "small soft num" }, `Unit ${r.unit}. Asked in ${r.papers} of ${plural(d.papers.length, "paper")}, about ${r.marks} marks when it comes.${r.mastery === null ? "" : ` Your level ${pct(r.mastery)}.`}`),
      h("div", { class: "years", role: "img", "aria-label": `Asked in ${r.sessions.join(", ")}` }, d.sessions.slice().reverse().map((y) => h("i", { class: r.sessions.includes(y) ? "on" : have.has(y) ? "" : "none", title: `${y}: ${r.sessions.includes(y) ? "asked" : have.has(y) ? "not asked" : "no paper found"}` }, y.slice(2, 4)))),
      r.ask && r.ask.length ? h("ul", { class: "qs" }, r.ask.map((q) => h("li", {}, h("span", {}, q.text), h("span", { class: "small soft num" }, when(q))))) : ""),
    r.study && h("a", { class: "btn small", href: "#/topic/" + r.study, "aria-label": "Study " + r.title }, "Study"));
  function draw() {
    const rows = d.ranking.slice().sort((a, b) => mine ? weak(b) - weak(a) : 0);
    if (mine) return box.replaceChildren(h("section", { class: "card field" }, h("h2", {}, "Best use of your time"), h("p", { class: "soft" }, "These come often, and your level is still low."), h("ol", {}, rows.slice(0, 10).map(row))));
    box.replaceChildren(...["must", "next", ...(all ? ["later"] : [])].map((l) => [l, rows.filter((r) => r.level === l)]).filter(([, x]) => x.length).map(([l, x]) => h("section", { class: "card field" }, h("div", { class: "title-row" }, h("h2", {}, LEVEL[l][0]), h("span", { class: "tag " + LEVEL[l][1] }, plural(x.length, "topic"))), h("ol", {}, x.map(row)))),
      !all && rows.some((r) => r.level === "later") ? h("div", {}, h("button", { class: "btn", onclick: () => { all = true; draw(); } }, "Show the other topics")) : "");
  }
  const spread = have.size === 1 ? `from ${d.papers[0].session}` : `from ${d.papers[d.papers.length - 1].session} to ${d.papers[0].session}`;
  main.replaceChildren(head(d.name, `${d.code}. The AI compared ${plural(d.questions, "question")} from ${plural(d.papers.length, "real paper")}, ${spread}.`), h("div", { style: lineStyle(key) },
    h("div", { class: "stack" }, d.old && h("p", { class: "note warn" }, `This is a new subject and I found no papers of its own yet. The list below comes from the old subject ${d.old}. Match it with your syllabus.`),
      few && h("p", { class: "note warn" }, `Only ${plural(have.size, "exam session")} found for this subject, so this list is a weak hint. Study the full syllabus.`)),
    h("div", { class: "cols gap-top" }, h("div", { class: "stack" }, choices("chips", [[false, "Most important questions"], [true, "For my level"]], (x) => mine === x, (x) => { mine = x; draw(); }),
        h("p", { class: "soft small yearkey" }, h("span", {}, h("i", { class: "on" }), "asked"), h("span", {}, h("i"), "not asked"), h("span", {}, h("i", { class: "none" }), "no paper found")),
        h("p", { class: "soft small" }, "Under each topic are its real questions in short words, with the years a question like it came. Numbers and exact wording change, so open the paper too."), box),
      h("div", { class: "stack" }, h("section", { class: "card" }, h("h2", {}, "Open the real papers"), d.papers.map((p) => h("div", { class: "item-row" }, h("div", { class: "tight" }, h("b", { class: "num" }, p.session), h("span", { class: "soft small num" }, `${p.code}, ${plural(p.questions, "question")}${p.scan ? ", scanned" : ""}`)), ext(p.url, "Open", "btn small")))),
        h("section", { class: "card field stack", style: "gap:8px" }, h("h2", {}, "How the AI does this"), h("p", {}, "It read every paper, put each question under its topic, grouped the similar ones, then counted how often they come. Newer papers and bigger marks count more."),
          h("p", {}, `I tested it by hiding the newest papers: ${pct(d.test.came)} of its top ${d.test.top} topics really came. Without ranking it would be ${pct(d.test.usual)}. So use it to decide the order, not to skip units.`),
          h("p", { class: "soft small" }, "A question can sometimes sit under the wrong topic or year, mostly from scanned papers. Papers are on ", ext(d.site, "aktuquestionpaper.com"), ", which is not AKTU's own website.")), back))));
  draw();
}

// ---------- circulars ----------
P.circulars = async (main) => {
  const f = { office: "", q: "", only: false }; let d = await api("circulars"), shown = 20;
  const list = h("div", {}), when = h("p", { class: "soft small", role: "status" }), more = h("button", { class: "btn", onclick: () => { shown += 30; draw(); } }, "Show more");
  const btn = h("button", { class: "btn small", onclick: async () => { btn.disabled = true; btn.textContent = "Checking…"; try { d = await api("circulars", {}); toast("The list is up to date."); } catch (e) { toast(e.message); } btn.disabled = false; btn.textContent = "Check now"; draw(); } }, "Check now");
  const offices = h("div");
  function draw() {
    const names = [...new Set(d.rows.map((r) => r.office))].slice(0, 7);
    offices.replaceChildren(choices("chips", [["", "All"], ["!", "Exam, result, forms"], ...names.map((x) => [x, x])], (x) => f.office === x, (x) => { f.office = x; shown = 20; draw(); }));
    const hit = d.rows.filter((r) => (!f.office || (f.office === "!" ? r.important : r.office === f.office)) && r.title.toLowerCase().includes(f.q.toLowerCase()));
    when.textContent = d.live ? `Read from AKTU's website ${ago(d.checked)}.` : `This is a saved list from ${day(d.checked)}. AKTU's website has not answered yet.`;
    list.replaceChildren(...(hit.length ? hit.slice(0, shown).map((r) => h("article", { class: "circ" }, h("time", { datetime: r.day, class: "date" }, h("b", { class: "num" }, String(+r.day.slice(8))), day(r.day, { month: "short" })), h("div", { class: "tight" }, ext(r.url, r.title), h("span", { class: "soft small" }, `${r.office}, ${day(r.day, { day: "numeric", month: "long", year: "numeric" })}`)), r.important && h("span", { class: "tag warn" }, "Important"))) : [h("p", { class: "soft" }, "No circular matches.")]));
    more.hidden = hit.length <= shown;
  }
  main.replaceChildren(head("AKTU circulars", "The newest notices from the university. Each one opens on AKTU's own website."), h("div", { class: "cols" },
    h("div", { class: "stack" }, h("div", { class: "row between" }, when, btn), field("Search", h("input", { type: "search", placeholder: "For example: exam form", oninput: (e) => { f.q = e.target.value; shown = 20; draw(); } })), offices, h("section", { class: "card" }, list), h("div", {}, more)),
    h("section", { class: "card stack" }, h("h2", {}, "Official AKTU links"), d.links.map(([t, u]) => ext(u, t, "btn")), h("p", { class: "soft small" }, "Never give your AKTU password to anyone, not even in this app."))));
  draw();
};

// ---------- a classmate's profile ----------
P.person = async (main, id) => {
  const d = await api("person/" + id), row = (a, b) => b && h("div", { class: "item-row", style: "align-items:start" }, h("span", { class: "soft" }, a), h("b", { style: "text-align:right" }, b));
  main.replaceChildren(head(d.name, `${d.branch}, semester ${d.semester}${d.section ? ", section " + d.section : ""}`), h("div", { class: "stack", style: "max-width:680px" },
    h("section", { class: "card stack" }, h("div", { class: "row", style: "gap:18px" }, h("span", { class: "face", "aria-hidden": "true" }, d.name[0]), h("div", { class: "tight" }, h("b", { class: "big num" }, plural(d.streak, "day")), h("span", { class: "soft" }, `streak. Best: ${plural(d.best, "day")}`))),
      h("div", {}, row("Working on", d.goal), row("Good at", d.skills.join(", ")), row("Interested in", d.interests.join(", "))),
      d.chat ? h("div", {}, h("a", { class: "btn main", href: "#/chat/" + id }, "Send a message")) : h("p", { class: "note" }, "Chat is not open between you two.")),
    d.done.length ? h("section", { class: "card" }, h("h2", {}, "Finished units"), h("ul", {}, d.done.map((x) => h("li", { class: "item-row" }, x)))) : "", h("a", { href: "#/friends" }, "Back to classmates")));
};

// ---------- chat ----------
P.chat = async (main, id) => id ? talk(main, id) : chatList(main);
async function chatList(main) {
  const d = await api("chat"), f = await api("friends"), known = new Set(d.chats.map((c) => c.id)), free = f.people.filter((p) => p.chat && !known.has(p.id));
  if (!main.isConnected) return;
  const person = (c, i, sub, right) => h("a", { class: "person", href: "#/chat/" + c.id, style: `--line:var(--l${i % 7})` }, h("span", { class: "face", "aria-hidden": "true" }, c.name[0]), h("div", { class: "tight" }, h("h3", {}, c.name), h("span", { class: "soft small" }, sub)), right || "");
  main.replaceChildren(head("Chat", "Talk to students of your college about papers, notes and doubts."), h("div", { class: "cols" },
    h("section", { class: "card" }, h("h2", {}, "Your chats"), d.chats.length ? d.chats.map((c, i) => person(c, i, c.blocked ? "Blocked" : (c.mine ? "You: " : "") + c.last, h("span", { class: "tight", style: "justify-items:end" }, h("span", { class: "soft small" }, ago(c.ts)), c.unread ? h("span", { class: "count num", "aria-label": plural(c.unread, "new message") }, String(c.unread)) : ""))) : h("p", { class: "soft" }, "No chats yet. Choose a classmate and say hi.")),
    h("section", { class: "card" }, h("h2", {}, "Start a new chat"), !f.me.share ? h("p", { class: "note" }, "Your profile is hidden, so chat is closed. ", h("a", { href: "#/setup/privacy" }, "Change who can see you")) : free.length ? free.slice(0, 30).map((p, i) => person(p, i, `${p.branch}, semester ${p.semester}`)) : h("p", { class: "soft" }, "No other classmate is open for chat now."))));
  const tick = setInterval(async () => { try { const n = await api("chat"); if (JSON.stringify(n) !== JSON.stringify(d) && location.hash === "#/chat") chatList(main); } catch { /* next time */ } }, 8000);
  const old = S.stop; if (old) old(); S.stop = () => clearInterval(tick);
}
async function talk(main, id) {
  const first = await api("chat/" + id), name = first.person.name; let last = 0, busy = false;
  const log = h("div", { class: "chat", role: "log", "aria-live": "polite", tabindex: 0, "aria-label": "Messages with " + name }), bar_ = h("div");
  const add = (list) => { for (const m of list) if (m.id > last) { last = m.id; log.append(h("div", { class: "msg " + (m.mine ? "user" : "ai") }, h("div", { class: "say pre" }, h("span", {}, m.body), h("span", { class: "when" }, new Date(m.ts).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }))))); } if (list.length) log.scrollTop = log.scrollHeight; };
  const input = h("input", { "aria-label": "Message to " + name, placeholder: "Write a message", maxlength: 1000, autocomplete: "off" });
  const send = async (e) => { e.preventDefault(); const text = input.value.trim(); if (!text || busy) return; busy = true; try { const r = await api("chat/" + id, { text }); input.value = ""; empty.remove(); await pull(); add([r.message]); } catch (x) { toast(x.message); } busy = false; input.focus(); };
  const paint = (d) => bar_.replaceChildren(d.problem ? h("p", { class: "note", style: "margin-top:14px" }, d.problem) : h("form", { class: "write", onsubmit: send }, input, h("button", { class: "btn main" }, "Send")));
  if (!main.isConnected) return;
  let state = first.problem;
  const pull = async () => { const d = await api(`chat/${id}?after=${last}`); add(d.messages); if (d.problem !== state) { state = d.problem; paint(d); } return d; };
  const why = h("textarea", { "aria-label": "What happened?", placeholder: "What happened?", maxlength: 500 });
  const empty = h("p", { class: "soft", hidden: !!first.messages.length }, `Say hi to ${name}. Be kind, and never share passwords or OTPs.`);
  main.replaceChildren(h("div", { class: "head" }, h("div", { class: "row between" }, h("div", { class: "row" }, h("span", { class: "face", "aria-hidden": "true" }, name[0]), h("div", { class: "tight" }, h("h1", { tabindex: -1, style: "font-size:1.7rem" }, name), h("span", { class: "soft small" }, `${first.person.branch}, semester ${first.person.semester}`))), h("a", { class: "btn small", href: "#/chat" }, "All chats"))),
    h("div", { class: "stack", style: "max-width:820px" }, h("section", { class: "card" }, empty, log, bar_),
      h("details", {}, h("summary", {}, "Block or report"), h("div", { class: "card field stack" },
        h("div", { class: "row between" }, h("span", {}, first.blocked ? `${name} is blocked.` : `After blocking, ${name} cannot see you or write to you.`), h("button", { class: "btn small", onclick: async () => { await api(`chat/${id}/block`, { on: !first.blocked }); toast(first.blocked ? "Unblocked" : "Blocked"); first.blocked ? talk(main, id) : go("chat"); } }, first.blocked ? "Unblock" : "Block")),
        why, h("p", { class: "soft small" }, "A report sends the last 10 messages of this chat to the admin and blocks this student."), h("div", {}, h("button", { class: "btn small bad", onclick: async () => { try { await api(`chat/${id}/report`, { reason: why.value }); toast("Reported. The admin will look at it."); go("help"); } catch (e) { toast(e.message); } } }, "Report to the admin"))))));
  paint(first); add(first.messages); pollNotes();
  const tick = setInterval(() => pull().catch(() => {}), 4000);
  if (S.stop) S.stop(); S.stop = () => clearInterval(tick);
}
