"use strict";
// YouTube player inside the app: resume, speed, full screen, and automatic study time.
let ytReady;
function loadYouTube() {
  return ytReady ||= new Promise((ok, no) => {
    if (window.YT && YT.Player) return ok();
    window.onYouTubeIframeAPIReady = ok;
    const s = h("script", { src: "https://www.youtube.com/iframe_api" });
    s.onerror = () => { ytReady = null; no(new Error("YouTube could not load. Check your internet connection.")); };
    document.head.append(s);
    setTimeout(() => no(new Error("YouTube is taking too long to load.")), 20000);
  });
}
const SPEEDS = [0.75, 1, 1.25, 1.5, 1.75, 2];

async function watchPage(main, rid, tid) {
  const d = await api("watch/" + encodeURIComponent(rid));
  const r = d.resource, resume = d.resume, isList = !!d.embed.list;
  let player, playing = 0, last = 0, rate = (resume && resume.rate) || 1, closed = false;
  const host = h("div", {}), screen = h("div", { class: "screen" }, host);
  const title = h("p", { class: "soft" }, " "), today = h("span", { class: "tag" }, "Study time counts while the video plays");
  const status = h("p", { class: "note", hidden: true });
  const speed = h("div", { class: "seg", role: "group", "aria-label": "Speed" }, SPEEDS.map((x) => h("button", { type: "button", class: x === rate ? "on" : "", "aria-pressed": x === rate, onclick: () => setRate(x) }, x + "x")));
  const mark = () => [...speed.children].forEach((b, i) => { b.className = SPEEDS[i] === rate ? "on" : ""; b.setAttribute("aria-pressed", SPEEDS[i] === rate); });
  const setRate = (x) => { rate = x; if (player && player.setPlaybackRate) player.setPlaybackRate(x); mark(); };
  const full = () => document.fullscreenElement ? document.exitFullscreen() : screen.requestFullscreen ? screen.requestFullscreen() : toast("Use the full screen button inside the video.");

  main.replaceChildren(
    h("div", { class: "head" }, h("div", { class: "row" }, h("a", { href: tid ? "#/topic/" + tid : "#/videos" }, "Back"), today), h("h1", {}, r.title), title),
    h("div", { class: "stack" }, status, screen,
      h("div", { class: "row between" }, h("div", { class: "row" }, h("span", { class: "soft" }, "Speed"), speed),
        h("div", { class: "row" }, isList && h("button", { class: "btn small", onclick: () => player && player.previousVideo() }, "Previous"),
          isList && h("button", { class: "btn small", onclick: () => player && player.nextVideo() }, "Next video"),
          h("button", { class: "btn small", onclick: full }, "Full screen"))),
      h("div", { class: "row" }, tid && h("a", { class: "btn main", href: "#/check/" + tid }, "I finished this unit, test me"),
        h("a", { class: "btn", href: r.url, target: "_blank", rel: "noopener" }, "Open on YouTube"))));

  function snap() {
    if (!player || !player.getCurrentTime) return null;
    const info = player.getVideoData ? player.getVideoData() : {};
    return { resource: rid, topic: tid, video: info.video_id || "", title: info.title || "", index: isList ? Math.max(0, player.getPlaylistIndex()) : 0,
      position: player.getCurrentTime() || 0, duration: player.getDuration() || 0, rate };
  }
  function tick() { if (last) { const n = performance.now(); playing += (n - last) / 1000; last = n; } }
  async function save(leaving) {
    tick(); const s = snap(); if (!s || (!playing && !leaving) || !s.duration) return;
    s.played = Math.round(playing * 10) / 10; playing = 0;
    const req = fetch("/api/watch", { method: "POST", keepalive: true, headers: { "X-App": "1", "X-Date": localDate(), "Content-Type": "application/json" }, body: JSON.stringify(s) });
    if (leaving) return;
    try { const j = await (await req).json(); if (j.target) { today.textContent = j.met ? `Today's target done: ${hm(j.today)}` : `Today: ${hm(j.today)} of ${hm(j.target)}`; if (j.met) today.className = "tag good"; setStreak(j.streak, j.met); } } catch { /* next save retries */ }
  }
  const timer = setInterval(() => { if (last) save(); }, 10000);
  const hide = () => { if (document.visibilityState === "hidden") save(true); };
  document.addEventListener("visibilitychange", hide); addEventListener("pagehide", hide);
  S.stop = () => { if (closed) return; save(true); closed = true; clearInterval(timer); document.removeEventListener("visibilitychange", hide); removeEventListener("pagehide", hide); if (player && player.destroy) player.destroy(); };

  try { await loadYouTube(); } catch (e) { status.hidden = false; status.className = "note bad"; status.textContent = e.message + " You can still open it on YouTube with the button below."; return; }
  if (closed) return;
  const start = resume ? Math.max(0, Math.floor(resume.position) - 3) : 0;
  const vars = { rel: 0, playsinline: 1, origin: location.origin, start };
  const cfg = isList ? { playerVars: { ...vars, listType: "playlist", list: d.embed.list, index: resume ? resume.index : 0 } } : { videoId: d.embed.video, playerVars: vars };
  player = new YT.Player(host, { ...cfg, width: "100%", height: "100%", events: {
    onReady: () => {
      if (isList && resume) player.cuePlaylist({ listType: "playlist", list: d.embed.list, index: resume.index, startSeconds: start });
      if (start > 5) { status.hidden = false; status.replaceChildren(`Continuing from ${clock(start)}${isList ? `, video ${resume.index + 1}` : ""}. `, h("button", { class: "link", onclick: () => { player.seekTo(0, true); status.hidden = true; } }, "Start this video again")); }
    },
    onStateChange: (e) => {
      if (e.data === 1) { if (!last) last = performance.now(); if (player.getPlaybackRate() !== rate) player.setPlaybackRate(rate); title.textContent = (player.getVideoData() || {}).title || ""; }
      else if (last && e.data !== 3) { tick(); last = 0; save(); }
    },
    onPlaybackRateChange: (e) => { if (SPEEDS.includes(e.data)) { rate = e.data; mark(); } },
    onError: () => { status.hidden = false; status.className = "note warn"; status.textContent = "The owner does not allow this video to play here, or it was removed. Try the next video or open it on YouTube."; },
  } });
}
