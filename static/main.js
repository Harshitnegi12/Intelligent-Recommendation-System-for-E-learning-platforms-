"use strict";
const NAV = [["", "Home", "today"], ["roadmap", "Roadmap", "roadmap"], ["subjects", "My subjects", "book"], ["videos", "Videos", "videos"], ["syllabus", "Syllabus", "syllabus"], ["papers", "Old papers", "papers"], ["mentor", "AI mentor", "mentor"], ["study", "Study log", "study"], ["friends", "Classmates", "friends"], ["chat", "Chat", "chat"], ["circulars", "AKTU circulars", "bellpin"], ["insights", "AI insights", "insights"], ["help", "Help", "help"], ["profile", "Profile", "profile"]];
const ADMIN_NAV = [["admin", "Overview", "insights"], ["admin/students", "Students", "friends"], ["admin/help", "Help requests", "help"], ["admin/account", "Account", "profile"]];
const isAdmin = () => S.me.user.role === "admin";

function setStreak(n, met) { const el = document.getElementById("streak"); if (el) { el.lastChild.textContent = String(n); el.classList.toggle("lit", !!met); el.setAttribute("aria-label", `${n} day streak`); } }
async function logout() { await api("logout", {}); S.me = null; location.hash = "#/login"; boot(); }

function shell() {
  const nav = isAdmin() ? ADMIN_NAV : NAV, link = ([r, t, i]) => h("a", { href: "#/" + r, "data-r": r }, icon(i), t);
  const small = isAdmin() ? ADMIN_NAV : [NAV[0], NAV[1], ["videos", "Videos", "videos"], ["mentor", "Mentor", "mentor"], ["more", "More", "more"]];
  document.getElementById("app").replaceChildren(h("div", { class: "shell" },
    h("aside", { class: "side" }, h("a", { class: "brand", href: "#/" }, buddy(), h("span", {}, "Intelligent Recommendation System for ", h("span", { style: "white-space:nowrap" }, "E-Learning"), " Platforms")), h("nav", { class: "nav", "aria-label": "Main" }, nav.map(link))),
    h("div", {}, h("header", { class: "top" }, h("a", { class: "brand", href: "#/" }, buddy(), h("span", {}, "E-Learning Recommender")),
      !isAdmin() && h("a", { class: "pill", id: "streak", href: "#/study", "aria-label": "Streak" }, icon("fire"), h("span", { class: "num" }, "0")),
      themeButton(), h("button", { class: "pill", id: "bell", "aria-label": "Notifications", onclick: openNotes }, icon("bell"))), h("main", { id: "main", tabindex: -1 })),
    h("nav", { class: "bottom", "aria-label": "Main", style: isAdmin() ? "grid-template-columns:repeat(4,1fr)" : null }, small.map(link))));
  paintBell();
}
P.more = async (main) => main.replaceChildren(head("More"), h("nav", { class: "card nav" }, NAV.filter((n) => !["", "roadmap", "videos", "mentor"].includes(n[0])).map(([r, t, i]) => h("a", { href: "#/" + r, "data-r": r }, icon(i), t))));

// ---------- notifications ----------
function paintBell() { const b = document.getElementById("bell"); if (!b) return; b.querySelector(".dot")?.remove(); if (S.unread) b.append(h("span", { class: "dot" }, S.unread > 99 ? "99+" : String(S.unread)));
  document.querySelectorAll('[data-r="chat"],[data-r="more"]').forEach((a) => { a.querySelector(".count")?.remove(); if (S.chat) a.append(h("span", { class: "count num", "aria-label": "chats with new messages" }, String(S.chat))); }); }
async function pollNotes() {
  if (!S.me || !S.me.user) return;
  try {
    const first = !S.lastNote, d = await api("notifications?after=" + S.lastNote);
    if (d.items.length) S.lastNote = d.items[0].id;
    // each notification pops up once per browser; the rest wait behind the bell
    const newest = d.items.find((n) => !n.seen), key = "popped-" + S.me.user.key, popped = +localStorage.getItem(key) || 0, fresh = d.items.filter((n) => !n.seen && n.id > popped);
    if (/#\/(quiz|check|setup)/.test(location.hash) || !S.me.user) fresh.length = 0;
    if (/#\/chat/.test(location.hash)) for (let i = fresh.length; i--;) if (fresh[i].kind === "chat") fresh.splice(i, 1);      // no popups over a question; they stay behind the bell
    fresh.slice(0, innerWidth < 860 || first ? 1 : 3).reverse().forEach((n) => toast(n.text, n.link, n.kind));
    if (fresh.length) localStorage.setItem(key, newest.id);
    S.unread = d.unread; S.chat = d.chat; paintBell(); if (first && !S.lastNote) S.lastNote = 0;
  } catch (e) { if (e.status === 401) { S.me = null; boot(); } }
}
async function openNotes() {
  document.querySelector(".panel")?.remove();
  const d = await api("notifications"), shut = () => { p.remove(); document.getElementById("bell")?.focus(); };
  const p = h("div", { class: "panel", role: "dialog", "aria-label": "Notifications", onkeydown: (e) => { if (e.key === "Escape") shut(); } }, h("div", { class: "row between" }, h("h2", {}, "Notifications"), h("button", { class: "link", "aria-label": "Close", onclick: shut }, icon("close"))),
    d.items.length ? d.items.map((n) => h(n.link ? "a" : "div", { class: "item" + (n.seen ? "" : " new"), href: n.link ? "#/" + n.link : null, onclick: n.link ? shut : null }, icon(NOTE_ICONS[n.kind] || "bell"), h("div", { class: "tight" }, h("span", {}, n.text), h("span", { class: "soft small", style: "font-weight:500" }, ago(n.created))))) : h("p", { class: "soft", style: "padding:20px 4px" }, "Nothing yet. New videos, classmates and streaks will show here."));
  document.body.append(p); p.querySelector("button").focus(); await api("notifications/read", {}); S.unread = 0; paintBell();
}

// ---------- routing ----------
const OPEN = ["login", "signup", "verify", "waiting", "forgot", "reset", "ask"];
let turn = 0;
async function route() {
  const mine = ++turn;
  if (S.stop) { try { S.stop(); } catch { /* page already gone */ } S.stop = null; }
  document.querySelector(".panel")?.remove(); if (tipEl) { tipEl.remove(); tipEl = null; }
  let [page, a, b] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  if (!S.me || !S.me.user) { S.me ||= await api("me"); if (!S.me.user) return P[OPEN.includes(page) ? page : "login"](); return boot(); }
  if (page === "setup" || isAdmin()) document.getElementById("toasts").replaceChildren();      // nothing may cover the buttons there
  if (!isAdmin() && (page === "setup" || !S.me.profile.goal)) {      // the starting questions fill the whole screen
    const box = document.getElementById("app");
    try { return await setupPage(box, page === "setup" ? a : ""); }
    catch (e) { return box.replaceChildren(h("p", { class: "loading" }, e.message, " ", h("button", { class: "btn", onclick: route }, "Try again"))); }
  }
  if (!document.querySelector(".shell")) { shell(); pollNotes(); }
  let fn;
  if (isAdmin()) { if (S.me.user.must_change) { page = "admin"; a = "account"; } if (page !== "admin") { page = "admin"; a = ""; } fn = A[a || "overview"] || A.overview; }
  else {
    if (!page || OPEN.includes(page)) page = "today";
    fn = Object.hasOwn(P, page) && !OPEN.includes(page) ? P[page] : page === "watch" ? null : P.today;
  }
  paintBell();
  const here = isAdmin() ? "admin" + (a && a !== "overview" ? "/" + a : "") : page === "today" ? "" : page;
  document.querySelectorAll("[data-r]").forEach((x) => { const on = x.dataset.r === here; x.classList.toggle("on", on); on ? x.setAttribute("aria-current", "page") : x.removeAttribute("aria-current"); });
  // draw into a fresh element, so a slow earlier page cannot overwrite a newer one
  const main = h("main", { id: "main", tabindex: -1 }, h("p", { class: "loading" }, "Loading…"));
  document.getElementById("main").replaceWith(main); scrollTo(0, 0);
  try { await (fn ? fn(main, a, b) : watchPage(main, a, b)); if (mine === turn) main.focus({ preventScroll: true }); }
  catch (e) {
    if (e.status === 401) { S.me = null; return boot(); }
    main.replaceChildren(h("div", { class: "card stack" }, h("h2", {}, "This page did not load"), h("p", {}, e.message), h("div", {}, h("button", { class: "btn", onclick: route }, "Try again"))));
  }
}
let poll;
async function boot() {
  clearInterval(poll); document.getElementById("app").replaceChildren(h("p", { class: "loading" }, "Loading…"));
  try { S.me = await api("me"); } catch (e) { document.getElementById("app").replaceChildren(h("p", { class: "loading" }, e.message)); return; }
  if (S.me.user) { const o = await opts().catch(() => null); if (o) S.lineKeys = [...new Set(o.topics.map((t) => t.id.split(".")[0]))]; if (isAdmin() || S.me.profile.goal) shell(); else document.getElementById("app").replaceChildren(); S.lastNote = 0; pollNotes(); poll = setInterval(pollNotes, 20000); api("refresh").catch(() => {}); if (!isAdmin() && S.me.profile.goal) api("study").then((d) => setStreak(d.stats.streak, d.stats.met_today)).catch(() => {}); }
  await route();
}
addEventListener("hashchange", route);
boot();
