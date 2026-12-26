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
    const fill = () => { if (!body.childElementCount) body.append(h("ol", {}, s.units.map(unit)), h("div", { class: "row" }, ext(s.pdf, "Official AKTU syllabus (PDF)", "btn small"), s.units.length && h("a", { class: "btn small", href: "#/library/" + s.units[0].id }, "Unit 1 lectures"))); };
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
