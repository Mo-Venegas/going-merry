"""Feed sources (RSS/Atom, Reddit JSON, Hacker News) and the background warmer that keeps them fresh."""
import html, json, os, re, time
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
from app.core import CACHE, CACHEDIR, cfg, fetch

def _text(el, *names):
    for n in names:
        x = el.find(n)
        if x is not None and (x.text or x.get("href")):
            return (x.text or x.get("href") or "").strip()
    return ""

def feed(url):
    root = ET.fromstring(fetch(url))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    items = []
    entries = root.findall(".//item") or root.findall(".//a:entry", ns)
    for e in entries[:25]:
        if e.tag.endswith("entry"):
            title = _text(e, "{http://www.w3.org/2005/Atom}title")
            link_el = e.find("{http://www.w3.org/2005/Atom}link")
            link = link_el.get("href") if link_el is not None else ""
            when = _text(e, "{http://www.w3.org/2005/Atom}updated", "{http://www.w3.org/2005/Atom}published")
        else:
            title, link, when = _text(e, "title"), _text(e, "link"), _text(e, "pubDate")
        items.append({"title": html.unescape(title), "link": link, "when": when})
    return items

# ---------- feed sources (fetched by a background thread; page loads only read the cache) ----------

MEDIA = "{http://search.yahoo.com/mrss/}"
ATOM = "{http://www.w3.org/2005/Atom}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
IMG = re.compile(r'<img[^>]+src="([^"]+)"', re.I)

def _img(e):
    for tag in (f"{MEDIA}thumbnail", f"{MEDIA}content", "enclosure"):
        for x in e.iter(tag):
            u = x.get("url") or ""
            if u and (tag != "enclosure" or (x.get("type") or "").startswith("image")):
                if tag == f"{MEDIA}content" and x.get("medium") not in (None, "image") and not re.search(r"\.(jpe?g|png|webp)", u):
                    continue
                return u
    for tag in ("description", f"{CONTENT}encoded", f"{ATOM}content", f"{ATOM}summary"):
        x = e.find(tag)
        if x is not None and x.text:
            m = IMG.search(html.unescape(x.text) if "&lt;" in x.text else x.text)
            if m:
                return html.unescape(m.group(1))
    return ""

def rss(url, name):
    root = ET.fromstring(fetch(url))
    out = []
    for e in (root.findall(".//item") or root.findall(f".//{ATOM}entry"))[:25]:
        if e.tag == "item":
            title, link, when = _text(e, "title"), _text(e, "link"), _text(e, "pubDate", "{http://purl.org/dc/elements/1.1/}date")
        else:
            title = _text(e, f"{ATOM}title")
            l = e.find(f"{ATOM}link")
            link = l.get("href") if l is not None else ""
            when = _text(e, f"{ATOM}updated", f"{ATOM}published")
        raw = next((x.text for x in (e.find("description"), e.find(f"{ATOM}summary"), e.find(f"{CONTENT}encoded"), e.find(f"{ATOM}content")) if x is not None and x.text), "")
        desc = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(raw)))).strip()[:280]
        out.append({"title": html.unescape(re.sub(r"<[^>]+>", "", title)).strip(), "link": link, "when": when,
                    "thumb": _img(e), "src": name, "desc": desc})
    return out

def reddit(subs):
    root = ET.fromstring(fetch(f"https://www.reddit.com/r/{'+'.join(subs)}/hot/.rss?limit=50"))
    out = []
    for e in root.findall(f"{ATOM}entry"):
        title = html.unescape(_text(e, f"{ATOM}title"))
        low = title.lower()
        if ("weekly" in low or "daily" in low or "megathread" in low) and ("thread" in low or "discussion" in low):
            continue  # pinned question threads crowd out real posts
        cat = e.find(f"{ATOM}category")
        a = e.find(f"{ATOM}author")
        out.append({"title": title, "link": e.find(f"{ATOM}link").get("href"), "when": _text(e, f"{ATOM}updated", f"{ATOM}published"),
                    "thumb": (e.find(f"{MEDIA}thumbnail").get("url") if e.find(f"{MEDIA}thumbnail") is not None else ""),
                    "src": "r/" + (cat.get("term") if cat is not None else subs[0]),
                    "who": _text(a, f"{ATOM}name").replace("/u/", "") if a is not None else ""})
    return out

def hn():
    d = json.loads(fetch("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30"))
    out = []
    for h in d["hits"]:
        url = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
        out.append({"title": h["title"], "link": url, "when": h.get("created_at", ""), "points": h.get("points") or 0,
                    "comments": h.get("num_comments") or 0, "src": "HN", "domain": urlparse(url).netloc.replace("www.", ""),
                    "thread": f"https://news.ycombinator.com/item?id={h['objectID']}", "thumb": ""})
    return sorted(out, key=lambda x: -x["points"])

def src_key(s):
    return s["type"] + ":" + (s.get("url") or "+".join(s.get("subs", [])) or "hn")

def fetch_source(s):
    if s["type"] == "reddit":
        return reddit(s["subs"])
    if s["type"] == "hn":
        return hn()
    return rss(s["url"], s["name"])

FEEDDISK = os.path.join(CACHEDIR, "feeds.json")

def feed_warmer():
    """Refresh every source about every 30 min, one at a time with gaps (Reddit throttles bursts).
    Results are also saved to cache/feeds.json, so a restart doesn't re-fetch everything at once."""
    try:
        for k, v in json.load(open(FEEDDISK)).items():
            CACHE.setdefault(k, v)
    except (OSError, ValueError):
        pass
    while True:
        for mode in cfg()["feed"].values():
            for g in mode:
                for s in g["sources"]:
                    k = "feed:" + src_key(s)
                    ent = CACHE.get(k)
                    if ent and time.time() - ent["t"] < 1700:
                        continue
                    try:
                        CACHE[k] = {"t": time.time(), "v": fetch_source(s), "err": None}
                    except Exception as e:  # noqa: BLE001
                        old = (ent or {}).get("v")
                        CACHE[k] = {"t": time.time() - 1500, "v": old, "err": str(e)[:120]}  # retry in ~5 min
                    try:
                        disk = {k: {"t": v["t"], "v": v["v"], "err": v.get("err")} for k, v in CACHE.items() if k.startswith("feed:") and v.get("v")}
                        tmp = FEEDDISK + ".tmp"; json.dump(disk, open(tmp, "w")); os.replace(tmp, FEEDDISK)
                    except (OSError, TypeError):
                        pass
                    time.sleep(30 if s["type"] == "reddit" else 1)
        time.sleep(60)
