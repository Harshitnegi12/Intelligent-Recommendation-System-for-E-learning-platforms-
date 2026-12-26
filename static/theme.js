"use strict";
// Day and night mode. Loaded before the page is drawn, so the wrong colours never flash. Until the person chooses, the device decides.
const Theme = {
  key: "theme",
  device: matchMedia("(prefers-color-scheme: dark)"),
  chosen() { try { const v = localStorage.getItem(this.key); return v === "day" || v === "night" ? v : ""; } catch { return ""; } },
  now() { return document.documentElement.dataset.theme || (this.device.matches ? "night" : "day"); },
  show(v) { if (v) document.documentElement.dataset.theme = v; else delete document.documentElement.dataset.theme; dispatchEvent(new Event("theme")); },
  flip() { const v = this.now() === "night" ? "day" : "night"; try { localStorage.setItem(this.key, v); } catch { /* works until the page is closed */ } this.show(v); },
};
Theme.show(Theme.chosen());
Theme.device.addEventListener("change", () => dispatchEvent(new Event("theme")));
addEventListener("storage", (e) => { if (e.key === Theme.key || e.key === null) Theme.show(Theme.chosen()); });      // another open tab follows
