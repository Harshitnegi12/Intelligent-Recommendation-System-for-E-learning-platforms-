"use strict";
const A = {};
A.overview = async (main) => {
  const d = await api("admin/overview"), o = await opts();
  const topic = h("select", { name: "topic" }, h("option", { value: "" }, "Choose a topic"), o.topics.map((t) => h("option", { value: t.id }, `${t.title} (${t.subject})`)));
  main.replaceChildren(head("Admin overview"), h("div", { class: "stack" }, d.waiting > 0 && h("div", { class: "note warn row between" }, h("b", {}, `${plural(d.waiting, "new student")} waiting for your approval`), h("a", { class: "btn small main", href: "#/admin/students" }, "See them")),
    h("section", { class: "stats" }, [[d.students, "students"], [d.active, "studied this week"], [d.hours + " h", "studied this week"], [d.open, "open help requests"]].map(([a, b]) => h("div", { class: "tight" }, h("b", { class: "big num" }, String(a)), h("span", { class: "soft" }, b)))),
    h("div", { class: "cols" }, h("div", { class: "stack" }, h("section", { class: "card stack" }, h("h2", {}, "Study time, last 14 days"), dayBars(d.days, "by all students")),
      h("section", { class: "card stack" }, h("h2", {}, "Topics students get wrong most"), d.weak.length ? d.weak.map((w) => h("div", { class: "gap" }, h("span", {}, w.title), bar(w.accuracy, "Correct answers"), h("span", { class: "num small" }, pct(w.accuracy)))) : h("p", { class: "soft" }, "Shows up after a few quizzes.")),
      h("section", { class: "card" }, h("h2", {}, "Videos added"), d.videos.length ? d.videos.map((v) => h("div", { class: "item-row" }, h("div", { class: "tight" }, h("a", { href: "https://www.youtube.com/watch?v=" + v.id, target: "_blank", rel: "noopener" }, v.title), h("span", { class: "soft small" }, `${v.channel}, ${v.source === "admin" ? "added by admin" : "found automatically"}`)), h("button", { class: "btn small", onclick: async () => { await api("admin/videos/" + v.id, {}, "DELETE"); A.overview(main); } }, "Remove"))) : h("p", { class: "soft" }, "None yet."))),
    h("div", { class: "stack" }, h("section", { class: "card" }, form([h("h2", {}, "Add a video"), h("p", { class: "soft small" }, "Students whose goal or interests match get a popup."), field("YouTube link", h("input", { name: "url", type: "url" })), field("Title", h("input", { name: "title" })), field("Channel", h("input", { name: "channel" })), field("Topic", topic), field("Language", h("select", { name: "lang" }, h("option", { value: "hi" }, "Hindi"), h("option", { value: "en" }, "English")))], "Add and notify", async (v) => { const r = await api("admin/videos", v); toast(`Added. ${plural(r.sent, "student")} notified.`); A.overview(main); })),
      h("section", { class: "card" }, form([h("h2", {}, "Message all students"), field("Message", h("textarea", { name: "message", maxlength: 300 }))], "Send", async (v, el) => { const r = await api("admin/announce", v); el.reset(); toast(`Sent to ${plural(r.sent, "student")}`); })),
      h("section", { class: "card stack" }, h("h2", {}, "Colleges"), d.colleges.map((c) => h("div", { class: "row between", style: "flex-wrap:nowrap" }, h("span", {}, c.name), h("b", { class: "num" }, String(c.n)))))))));
};
async function giveCode(id, name) {
  const r = await api(`admin/students/${id}/code`, {});
  return h("div", { class: "note good tight" }, h("b", { class: "num", style: "font-size:1.3rem;letter-spacing:.08em" }, r.code), h("span", { class: "small" }, `Give this to ${name} after checking who they are. It works for ${r.minutes} minutes. They use it on Forgot password, “I have a code”.`));
}
const askDelete = (s, out, done) => out.replaceChildren(h("div", { class: "note warn stack" }, h("p", {}, `Delete the account of ${s.name} (${s.email})? Their profile, progress and messages go for good. This cannot be undone.`),
  h("div", { class: "row" }, h("button", { class: "btn small bad", onclick: async () => { try { await api(`admin/students/${s.id}/delete`, {}); toast("Account deleted"); done(); } catch (e) { toast(e.message); } } }, "Yes, delete"), h("button", { class: "btn small", onclick: () => out.replaceChildren() }, "Cancel"))));
// new accounts that wait for a yes or no
function waitingBox(changed) {
  const box = h("div", {}); let seen = "";
  const draw = async () => {
    const { students, count } = await api("admin/waiting"), now = students.map((s) => s.id).join();
    if (now === seen) return; seen = now;
    const act = (s, a, said) => async (e) => { e.currentTarget.disabled = true; try { await api(`admin/students/${s.id}/${a}`, {}); toast(said); } catch (x) { toast(x.message); } seen = "?"; await draw(); changed(); };
    box.replaceChildren(students.length ? h("section", { class: "card" }, h("h2", {}, `Waiting for approval (${count})`), students.map((s) => h("div", { class: "item-row", style: "flex-wrap:wrap" }, h("div", { class: "tight", style: "flex:1 1 220px;min-width:0" }, h("b", { style: "overflow-wrap:anywhere" }, s.name), h("span", { class: "soft small", style: "overflow-wrap:anywhere" }, `${s.email}, ${ago(s.created)}`)),
      h("div", { class: "row" }, h("button", { class: "btn small main", "aria-label": "Approve " + s.name, onclick: act(s, "approve", `${s.name} can log in now`) }, "Approve"), h("button", { class: "btn small bad", "aria-label": "Refuse " + s.name, onclick: act(s, "delete", "Request refused") }, "Refuse"))))) : "");
  };
  return { box, draw };
}
A.students = async (main) => {
  const body = h("div", {}), search = h("input", { type: "search", placeholder: "Name, email, college or roll number", "aria-label": "Search students" });
  const draw = async () => {
    const { students } = await api("admin/students?q=" + encodeURIComponent(search.value));
    body.replaceChildren(...(students.length ? students.map((s) => {
      const out = h("div", {}); const act = (a) => async () => { try { await api(`admin/students/${s.id}/${a}`, {}); draw(); } catch (e) { toast(e.message); } };
      return h("details", { class: "card", style: "margin-bottom:10px" }, h("summary", {}, s.name, " ", h("span", { class: "soft", style: "font-weight:400" }, `${s.college || "details not filled"}, streak ${s.streak}`), !s.active && h("span", { class: "tag bad", style: "margin-left:8px" }, "Blocked")),
        h("div", { class: "stack", style: "margin-top:12px" }, h("div", { class: "grid2" }, [["Email", s.email], ["Mobile", s.phone], ["Branch", s.branch], ["Semester", s.semester], ["Roll number", s.roll], ["Passing year", s.grad_year], ["CGPA", s.cgpa], ["Backlogs", s.backlogs], ["Section", s.section], ["City", s.city], ["Gender", s.gender], ["Stay", s.living], ["After college", s.career], ["Biggest problems", s.difficulty], ["Subjects", s.papers], ["Goal", s.goal === "skill" ? s.track : { semester: "Semester exam", gate: "GATE" }[s.goal]], ["This week", hm(s.week)], ["Units done", String(s.units)], ["Joined", day(s.created.slice(0, 10))]].map(([a, b]) => h("div", { class: "tight" }, h("span", { class: "soft small" }, a), h("b", { style: "overflow-wrap:anywhere" }, b === null || b === undefined || b === "" ? "Not added" : String(b))))),
          out, h("div", { class: "row" }, h("button", { class: "btn small main", onclick: async () => { try { out.replaceChildren(await giveCode(s.id, s.name)); } catch (e) { toast(e.message); } } }, "Give password reset code"), h("button", { class: "btn small" + (s.active ? " bad" : ""), onclick: act(s.active ? "block" : "allow") }, s.active ? "Block login" : "Allow login"), h("button", { class: "btn small bad", onclick: () => askDelete(s, out, draw) }, "Delete account"))));
    }) : [h("p", { class: "card soft" }, "No students found.")]));
  };
  let t; search.oninput = () => { clearTimeout(t); t = setTimeout(draw, 250); };
  const wait = waitingBox(draw), timer = setInterval(() => wait.draw().catch(() => {}), 20000); S.stop = () => clearInterval(timer);
  main.replaceChildren(head("Students"), h("div", { class: "stack" }, wait.box, search, body)); await Promise.all([wait.draw(), draw()]);
};
A.help = async (main) => {
  const box = h("div", { class: "stack" });
  const draw = (d) => box.replaceChildren(...(d.tickets.length ? d.tickets.map((t) => {
    const out = h("div", {});
    const tools = h("div", { class: "stack" }, h("p", { class: "soft small" }, t.email, t.account ? `, account: ${t.account.name}, ${t.account.college || "no college"}${t.account.roll ? ", roll " + t.account.roll : ""}${t.account.phone ? ", " + t.account.phone : ""}` : ", no account with this email"),
      t.about && h("div", { class: "note warn row between" }, h("span", {}, `This report is about ${t.about.name}, ${t.about.email}.`), h("button", { class: "btn small", onclick: async () => { await api(`admin/students/${t.about.id}/${t.about.active ? "block" : "allow"}`, {}); draw(await api("admin/tickets")); } }, t.about.active ? "Block login" : "Allow login")), out,
      h("div", { class: "row" }, t.account && t.kind === "password" && h("button", { class: "btn small main", onclick: async () => { try { out.replaceChildren(await giveCode(t.account.id, t.account.name)); } catch (e) { toast(e.message); } } }, "Give password reset code"),
        h("button", { class: "btn small", onclick: async () => draw(await api("admin/tickets/" + t.id, { status: t.status === "open" ? "closed" : "open" })) }, t.status === "open" ? "Mark as solved" : "Open again")));
    return ticketCard(t, async (message) => draw(await api("admin/tickets/" + t.id, { message })), tools);
  }) : [h("p", { class: "card soft" }, "No help requests.")]));
  main.replaceChildren(head("Help requests", "Check who the student is before giving a reset code."), box); draw(await api("admin/tickets"));
};
A.account = async (main) => {
  const u = S.me.user, first = u.must_change, fresh = pass(first ? "Your new password" : "New password (optional)", "new", "new-password", "At least 8 characters");
  if (!first) fresh.querySelector("input").required = false;
  main.replaceChildren(head("My admin account", u.email), h("div", { class: "stack", style: "max-width:460px" },
    first && h("p", { class: "note warn" }, "Make this account yours. Choose your ID and a password that only you know."),
    h("section", { class: "card" }, form([field("Your name", h("input", { name: "name", value: first && u.name === "Admin" ? "" : u.name, required: true, autocomplete: "name", maxlength: 80 })),
      loginId(u.email.endsWith("@local.app") ? "" : u.email, "Admin ID or email", "You log in with this. It must be different from your student email."),
      pass("Current password", "old", "current-password", first && "The one you logged in with"), fresh], "Save my account",
      async (v) => { await api("admin/account", v); toast("Saved. Log in with this ID from now on."); await boot(); })),
    h("button", { class: "btn", onclick: logout }, "Log out")));
};
