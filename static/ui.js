"use strict";
// Small helpers shared by every page. All text goes through textContent, never innerHTML.
const S = { me: null, options: null, lastNote: 0, unread: 0, stop: null };

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style") el.style.cssText = v;
    else if (k === "value") el.value = v;
    else if (k in el && typeof v === "boolean") el[k] = v;
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat(3)) if (kid !== null && kid !== undefined && kid !== false) el.append(kid);
  if (tag === "select" && props && props.value !== undefined) el.value = props.value;
  return el;
}

const ICONS = {
  today: "M3 10l9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z", roadmap: "M6 19a2 2 0 1 0 0-.01M18 5a2 2 0 1 0 0-.01M8 19h7a4 4 0 0 0 0-8H9a4 4 0 0 1 0-8h7",
  study: "M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18", videos: "M4 5h16v14H4zM10 9l5 3-5 3z", mentor: "M4 5h16v11H9l-5 4z",
  friends: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M2.5 20c.6-3.6 3-5.5 6.500-5.5s5.900 1.900 6.500 5.5M16 4.500a3.500 3.500 0 0 1 0 6.500M18 14.800c2 .8 3.200 2.500 3.500 5.200",
  insights: "M4 20V10M10 20V4M16 20v-8M22 20H2", help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M9.500 9.500a2.500 2.500 0 1 1 3.500 2.300c-.7.3-1 .8-1 1.700M12 16.500v.1",
  profile: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4 21c.8-4 3.700-6 8-6s7.200 2 8 6", bell: "M6 9a6 6 0 1 1 12 0c0 6 2 7 2 7H4s2-1 2-7M10 20a2 2 0 0 0 4 0",
  up: "M7 11v9H4v-9zM7 11l4-8c1.700 0 2.500 1.200 2.200 2.800L12.500 9H19a2 2 0 0 1 2 2.300l-1.200 7A2 2 0 0 1 17.800 20H7", down: "M17 13V4h3v9zM17 13l-4 8c-1.700 0-2.500-1.200-2.200-2.800l.7-3.200H5a2 2 0 0 1-2-2.300l1.200-7A2 2 0 0 1 6.200 4H17",
  fire: "M12 3c1 4 5 5.5 5 10.500A5 5 0 0 1 12 19a5 5 0 0 1-5-5.5c0-2 1-3.500 2-4.500.3 1.500 1 2.300 2 2.500C10.500 8.5 10.800 5.5 12 3",
  book: "M4 5c3-1.500 6-1 8 1v14c-2-2-5-2.500-8-1zM20 5c-3-1.500-6-1-8 1v14c2-2 5-2.500 8-1z", cap: "M2 9l10-5 10 5-10 5zM6 11.500V17c3.500 2.700 8.5 2.700 12 0v-5.5M22 9v6", bolt: "M13 3L5 13h6l-1 8 8-10h-6z",
  check: "M5 12.500l4.500 4.500L19 7", edit: "M4 20l1-5L16 4l4 4L9 19zM14 6l4 4", play: "M8 5l11 7-11 7z", sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.500 1.500M17.500 17.500L19 19M19 5l-1.500 1.500M6.500 17.500L5 19", moon: "M20 14A8.5 8.5 0 0 1 10 4a8.5 8.5 0 1 0 10 10",
  papers: "M8 3h11v14H8zM8 7H5v14h11v-4M11 7h5M11 11h5",
  syllabus: "M6 3h9l4 4v14H6zM14 3v5h5M9 12h7M9 16h7", bellpin: "M4 10v4h3l7 5V5L7 10zM17 9a4 4 0 0 1 0 6", chat: "M3 5h13v9H9l-4 3v-3H3zM19 9h2v9h-2v3l-4-3h-5",
  close: "M6 6l12 12M18 6L6 18", more: "M4 7h16M4 12h16M4 17h16",
};
function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "ic"); s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", ICONS[name] || ICONS.insights); s.append(p); return s;
}

function themeButton() {      // shows the mode a tap leads to
  const b = h("button", { type: "button", class: "pill theme", onclick: () => Theme.flip() });
  paintTheme(b); return b;
}
function paintTheme(b) {
  const to = Theme.now() === "night" ? "Day mode" : "Night mode";
  b.replaceChildren(icon(to === "Day mode" ? "sun" : "moon")); b.setAttribute("aria-label", to); b.title = to;
}
addEventListener("theme", () => document.querySelectorAll(".theme").forEach(paintTheme));

const localDate = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
async function api(path, data, method) {
  const opt = { method: method || (data ? "POST" : "GET"), headers: { "X-App": "1", "X-Date": localDate(), "X-Hour": String(new Date().getHours()) } };
  if (data) { opt.body = JSON.stringify(data); opt.headers["Content-Type"] = "application/json"; }
  let r;
  try { r = await fetch("/api/" + path, opt); } catch { throw new Error("Cannot reach the server. Check that it is running."); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(j.error || "Something went wrong"); e.status = r.status; throw e; }
  return j;
}

// ---------- the look: line colours, the little train, rings and confetti ----------
const SVG = "http://www.w3.org/2000/svg";
function svg(tag, props, ...kids) { const e = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(props || {})) e.setAttribute(k, v); e.append(...kids.filter(Boolean)); return e; }
// every subject keeps one line colour on all pages; subjects of one semester sit next to each other, so they differ
const lineNo = (tid) => { const key = String(tid || "").split(".")[0], keys = S.lineKeys || []; return Math.max(0, keys.indexOf(key)) % 7; };
const lineStyle = (tid) => `--line:var(--l${lineNo(tid)})`;
function buddy(mood = "happy") {
  const eye = (x) => mood === "sleep" ? svg("path", { d: `M${x - 6} 45q6 6 12 0`, stroke: "#fff", "stroke-width": 4, fill: "none", "stroke-linecap": "round" })
    : svg("g", { class: "eye" }, svg("circle", { cx: x, cy: 44, r: mood === "wow" ? 10 : 8.5, fill: "#fff" }), svg("circle", { cx: x + (mood === "think" ? 3 : 1), cy: mood === "think" ? 40 : 45, r: 4.5, fill: "#17181c" }));
  const mouth = { happy: "M50 60q10 9 20 0", think: "M53 63h13", wow: "M51 58q9 18 18 0z", sad: "M51 65q9 -8 18 0", sleep: "M54 62h12" }[mood];
  return svg("svg", { viewBox: "0 0 120 120", class: "buddy", "aria-hidden": "true" },
    svg("path", { d: "M30 104l-9 12M90 104l9 12", stroke: "#17181c", "stroke-width": 6, "stroke-linecap": "round" }),
    svg("path", { d: "M20 34Q20 6 60 6t40 28v58q0 14-14 14H34q-14 0-14-14z", fill: "#e5392f" }), svg("path", { d: "M78 8.5Q100 13 100 34v58q0 14-14 14h-8z", fill: "#bd2620" }),
    svg("path", { d: "M28 36q0-16 14-16h36q14 0 14 16v24q0 12-14 12H42q-14 0-14-12z", fill: "#17181c" }), svg("rect", { x: 45, y: 10, width: 30, height: 6, rx: 3, fill: "#ffc629" }),
    eye(46), eye(74), svg("path", { d: mouth, stroke: "#fff", "stroke-width": 4, fill: mood === "wow" ? "#fff" : "none", "stroke-linecap": "round" }),
    svg("rect", { x: 20, y: 78, width: 80, height: 9, fill: "#fff" }), svg("circle", { cx: 35, cy: 96, r: 5.5, fill: "#ffe28a" }), svg("circle", { cx: 85, cy: 96, r: 5.5, fill: "#ffe28a" }));
}
function ring(x, top, below) {
  const len = 2 * Math.PI * 52, c = svg("circle", { cx: 60, cy: 60, r: 52, "stroke-dasharray": len, "stroke-dashoffset": len });
  if (x <= 0) c.style.visibility = "hidden";
  requestAnimationFrame(() => requestAnimationFrame(() => { c.style.strokeDashoffset = len * (1 - Math.min(1, x)); }));
  return h("div", { class: "ring", role: "img", "aria-label": `${top} ${below}` }, svg("svg", { viewBox: "0 0 120 120" }, svg("circle", { cx: 60, cy: 60, r: 52 }), c), h("div", {}, h("b", { class: "num" }, top), h("span", { class: "small soft" }, below)));
}
function party() {
  const box = h("div", { class: "party", "aria-hidden": "true" });
  for (let i = 0; i < 46; i++) box.append(h("i", { style: `left:${Math.random() * 100}%;background:${["#ffc629", "#e5392f", "#1f4fe0", "#0a7a4b", "#ad2878"][i % 5]};--dx:${Math.random() * 160 - 80}px;animation-delay:${Math.random() * .7}s` }));
  document.body.append(box); setTimeout(() => box.remove(), 3200);
}

const pct = (x) => Math.round(x * 100) + "%";
const hm = (s) => { const m = Math.round(s / 60), a = Math.floor(m / 60); return a ? `${a}h ${m % 60}m` : `${m}m`; };
const clock = (s) => { s = Math.max(0, Math.floor(s)); const a = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = String(s % 60).padStart(2, "0"); return a ? `${a}:${String(m).padStart(2, "0")}:${x}` : `${m}:${x}`; };
const day = (iso, o = { day: "numeric", month: "short" }) => new Date(iso + "T12:00").toLocaleDateString("en-IN", o);
const ago = (iso) => { const m = (Date.now() - new Date(iso)) / 6e4; return m < 1 ? "just now" : m < 60 ? `${Math.floor(m)} min ago` : m < 1440 ? `${Math.floor(m / 60)} h ago` : `${Math.floor(m / 1440)} d ago`; };
const bar = (x, label) => h("div", { class: "bar", role: "img", "aria-label": `${label || "Level"} ${pct(x)}` }, h("i", { style: `width:${pct(x)}` }));
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

function field(label, control, hint) { return h("label", { class: "f" }, label, hint && h("span", { class: "soft small" }, hint), control); }
function check(label, on, name) { return h("label", { class: "check" }, h("input", { type: "checkbox", checked: !!on, name }), h("span", {}, label)); }

// A form with one submit button that shows errors next to it.
function form(kids, label, submit, extra) {
  const err = h("p", { class: "note bad", role: "alert", hidden: true });
  const btn = h("button", { class: "btn main", type: "submit" }, label);
  return h("form", { class: "stack", novalidate: true, onsubmit: async (e) => {
    e.preventDefault(); err.hidden = true; btn.disabled = true;
    try { await submit(Object.fromEntries(new FormData(e.target)), e.target); }
    catch (x) { err.textContent = x.message; err.hidden = false; }
    btn.disabled = false;
  } }, kids, err, h("div", { class: "row" }, btn, extra));
}

const NOTE_ICONS = { video: "videos", streak: "fire", join: "friends", unit: "roadmap", subject: "roadmap", skill: "roadmap", help: "help", revision: "study", chat: "chat", aktu: "bellpin" };
function toast(text, link, kind) {
  const box = document.getElementById("toasts");
  const shut = () => t.remove();
  const t = h("div", { class: "toast" }, icon(NOTE_ICONS[kind] || "bell"),
    h("div", { class: "grow tight" }, h("span", {}, text), link && h("a", { href: "#/" + link, class: "small", onclick: shut }, "Open")),
    h("button", { class: "link", "aria-label": "Close", onclick: shut }, icon("close")));
  box.append(t); while (box.children.length > 3) box.firstChild.remove();
  setTimeout(shut, 9000);
}

let tipEl;
function tip(el, text) {   // hover and keyboard tooltip for chart marks
  const show = (x, y) => { hide(); tipEl = h("div", { class: "tip" }, text); document.body.append(tipEl); const w = tipEl.offsetWidth; tipEl.style.left = Math.max(6, Math.min(innerWidth - w - 6, x - w / 2)) + "px"; tipEl.style.top = Math.max(6, y - tipEl.offsetHeight - 10) + "px"; };
  const hide = () => { if (tipEl) tipEl.remove(); tipEl = null; };
  el.addEventListener("pointerenter", () => { const r = el.getBoundingClientRect(); show(r.left + r.width / 2, r.top); });
  el.addEventListener("pointerleave", hide); return el;
}

function dayBars(days, unit = "studied") {
  const max = Math.max(3600, ...days.map((d) => d.seconds));
  return h("figure", { style: "margin:0" },
    h("div", { class: "bars", role: "img", "aria-label": days.map((d) => `${day(d.day)} ${hm(d.seconds)}`).join(", ") },
      days.map((d) => tip(h("div", {}, h("i", { style: `height:${(d.seconds / max) * 100}%` })), `${day(d.day, { weekday: "short", day: "numeric", month: "short" })}: ${hm(d.seconds)} ${unit}`))),
    h("div", { class: "axis", "aria-hidden": "true" }, days.map((d) => h("span", {}, days.length > 7 ? new Date(d.day + "T12:00").getDate() : day(d.day, { weekday: "short" })))));
}
