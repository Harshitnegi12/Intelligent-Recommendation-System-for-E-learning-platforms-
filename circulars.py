"""Reads the newest circulars from AKTU's own public list. Only titles, dates and links are kept; the PDF opens on AKTU's site."""
import datetime as dt
import html
import http.client
import json
import re
import threading
import time
import urllib.parse
import urllib.request

from engine.content import DATA

SOURCE = "https://erp.aktu.ac.in/Webpages/Public/Circular/frmCircularForWebsite.aspx"
PAGE = "https://aktu.ac.in/circulars.html"
LINKS = [["Results (One View)", "https://oneview.aktu.ac.in/webpages/aktu/oneview.aspx"], ["Student login (ERP)", "https://erp.aktu.ac.in/Login.aspx"],
         ["Syllabus", "https://aktu.ac.in/syllabus.html"], ["All circulars", PAGE]]
EVERY = 3 * 3600
KEEP = 80
LIMIT = 6 * 1024 * 1024         # the page is about 10 MB; the newest rows sit in the first 3 MB
HOSTS = {"fms.aktu.ac.in", "aktu.ac.in", "www.aktu.ac.in", "erp.aktu.ac.in"}
CELL = re.compile(r'id="rpAttachments_(lblDepartment|lblTitle|lblCreateTs)_(\d+)"[^>]*>(.*?)</span>', re.S)
LINK = re.compile(r'<a\s[^>]*id="rpAttachments_hlpkAttachment_(\d+)"[^>]*>', re.S)
# what a student has to act on, so it is worth a notification
URGENT = re.compile(r"exam|result|scrutiny|carry ?over|back ?paper|admit card|time ?table|date ?sheet|enrol|registration|fee|schedule|scholarship", re.I)


def _clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def safe_link(url):
    """Only AKTU's own addresses are shown, always over https."""
    try:
        u = urllib.parse.urlsplit(html.unescape(url).strip())
        if u.hostname not in HOSTS or u.scheme not in ("http", "https") or u.port not in (None, 80, 443):
            return None
    except ValueError:
        return None
    return urllib.parse.urlunsplit(("https", u.hostname, urllib.parse.quote(u.path, safe="/%()&-_.~"), u.query, ""))


def parse(page):
    rows = {}
    for kind, n, value in CELL.findall(page):
        rows.setdefault(int(n), {})[kind] = _clean(value)
    for m in LINK.finditer(page):
        href = re.search(r'href="([^"]+)"', m.group(0))
        if href:
            rows.setdefault(int(m.group(1)), {})["url"] = safe_link(href.group(1))
    out = []
    for _, r in sorted(rows.items()):
        try:
            day = dt.datetime.strptime(r["lblCreateTs"], "%d-%b-%Y").date().isoformat()
        except (KeyError, ValueError):
            continue
        if r.get("url") and r.get("lblTitle"):
            out.append({"title": r["lblTitle"][:300], "office": r.get("lblDepartment", "")[:80] or "AKTU", "day": day, "url": r["url"]})
    return out[:KEEP]


def fetch():
    """Read the page in pieces and stop as soon as the newest rows are in. An empty list means AKTU did not answer."""
    req = urllib.request.Request(SOURCE, headers={"User-Agent": "Mozilla/5.0 (compatible; study-helper/1.0)", "Accept": "text/html"})
    data = bytearray()
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            while len(data) < LIMIT:
                piece = r.read(65536)
                if not piece:
                    break
                data += piece
                if b"hlpkAttachment_%d" % KEEP in data[-140000:]:
                    break
    except (OSError, http.client.HTTPException):
        if not data:
            return []
    return parse(data.decode("utf-8", "ignore"))


def bundled():
    """A dated copy that ships with the app, shown until the first live check works."""
    return json.loads((DATA / "circulars.json").read_text(encoding="utf-8"))


def start(save):
    def loop():
        while True:
            rows = fetch()
            save(rows)
            time.sleep(EVERY if rows else 600)      # AKTU's site is often busy, so an empty answer is tried again soon
    threading.Thread(target=loop, daemon=True).start()
