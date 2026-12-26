"""Finds new YouTube uploads from the channels in data/channels.json using their public RSS feeds (no API key)."""
import http.client
import json
import re
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from engine import language, library
from engine.content import DATA

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
EVERY = 6 * 3600
# Channels also post news, career talk and offers. Those are not lessons.
NOT_A_LESSON = re.compile(r"\b(offers?|careers?|scared|hottest|brutal|truth|waste|news|quits|office|bubble|future|still|"
                          r"becom(e|ing)|get ahead|vlog|giveaway|new era|stop following|live \d+)\b", re.I)


def parse(xml_text, channel):
    out = []
    for e in ET.fromstring(xml_text).findall("a:entry", NS):
        title = e.findtext("a:title", "", NS)
        if channel.get("lectures"):     # college lecture channels name the subject and unit in the title
            topic = library.classify(title)[1]
            topics = [topic] if topic else []
        else:
            topics = [] if NOT_A_LESSON.search(title) else language.find_topics(title, strict=True)
        if topics:   # keep only lessons that clearly name a topic
            out.append({"id": e.findtext("yt:videoId", "", NS), "title": title, "channel": channel["name"],
                        "topic": topics[0], "lang": channel["lang"], "published": e.findtext("a:published", "", NS)[:10]})
    return out


def fetch_one(ch):
    try:
        with urllib.request.urlopen("https://www.youtube.com/feeds/videos.xml?channel_id=" + ch["id"], timeout=15) as r:
            return parse(r.read().decode("utf-8"), ch)
    except (OSError, http.client.HTTPException, ET.ParseError):
        return None


def fetch_all():
    channels = json.loads((DATA / "channels.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(fetch_one, channels))
    found = [v for videos in got for v in videos or []]
    if None in got and not found:
        print("New videos will be checked again later. Everything else works normally.", flush=True)
    return found


def start(save):
    def loop():
        while True:
            videos = fetch_all()
            if videos:
                save(videos)
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()
