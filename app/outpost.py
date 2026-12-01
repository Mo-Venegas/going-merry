"""Crow's Nest (named Outpost until 2026-11-29; the code keeps "outpost"): watch for things that might be coming (the owner, 2026-11-29: "I'm hoping to hear about a new Hot Hatch X car but
there's nothing like official yet… I'd actually call it outpost and make it a button in the News Feed header that brings up
a popup menu where you can set key words and topics and what sources to search for them in or like recommended ones").

No AI. Each topic has search words, signal words and sources (Google News search, subreddit searches, Hacker News). A
background loop checks each topic every few hours, one request at a time (Reddit throttles bursts), and keeps the headlines
whose title actually mentions a search word. "New" means first seen after you last opened the topic. A headline with a
signal word ("announces", "official", …) is marked as a stronger sign than the usual rumor churn.

Data: data/outpost.json {topics: [...], hits: {topic_id: [...]}}. Only from home or Tailscale (personal interests)."""
import json, os, re, threading, time
from datetime import datetime, timezone
from urllib.parse import quote_plus
from app.core import HOME, fetch
from app.sources.feeds import rss, ATOM, _text
import html as _html
import xml.etree.ElementTree as ET

FILE = os.path.join(HOME, "data", "outpost.json")
WLOCK = threading.RLock()
EVERY = 3 * 3600          # each topic is checked about every 3 hours
KEEP = 80                 # headlines kept per topic
SIGNALS = ["announces", "announced", "official", "confirmed", "confirms", "unveils", "unveiled", "revealed", "launch", "release date", "on sale"]
SOURCES = {"news": "Google News", "hn": "Hacker News"}   # plus "reddit": [subreddits]

def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def load():
    try:
        d = json.load(open(FILE))
    except (OSError, ValueError):
        d = {"topics": [], "hits": {}}
    d.setdefault("topics", []); d.setdefault("hits", {})
    return d

def save(d):
    tmp = FILE + ".tmp"
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(tmp, "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)

def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())

def clean_topic(t, old=None):
    """Validate a topic from the page. words: what to search for (any of them); signals: words that make a headline count more."""
    old = old or {}
    name = str(t.get("name") or old.get("name") or "").strip()[:60]
    if not name:
        raise ValueError("A topic needs a name")
    words = [w.strip()[:60] for w in (t.get("words") if isinstance(t.get("words"), list) else str(t.get("words") or "").split(",")) if w.strip()][:8]
    if not words:
        words = [name]
    sig = t.get("signals", old.get("signals", SIGNALS))
    sig = [w.strip().lower()[:40] for w in (sig if isinstance(sig, list) else str(sig).split(",")) if w.strip()][:16]
    src = t.get("sources") or old.get("sources") or {"news": True}
    subs = [re.sub(r"[^A-Za-z0-9_]", "", x)[:30] for x in (src.get("reddit") or []) if re.sub(r"[^A-Za-z0-9_]", "", x)][:6]
    tid = old.get("id") or (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "topic")
    return {"id": tid, "name": name, "words": words, "signals": sig,
            "sources": {"news": bool(src.get("news")), "hn": bool(src.get("hn")), "reddit": subs},
            "added": old.get("added") or now(), "seen": old.get("seen", ""), "checked": old.get("checked", ""), "err": old.get("err", "")}

# ---------- fetching ----------

def query(t):
    return " OR ".join(f'"{w}"' if " " in w else w for w in t["words"])

def _reddit_search(sub, q):
    """A subreddit's newest 50 posts (Reddit's search endpoint 404s or throttles without an account; its listings are
    what Merry's feed already reads reliably). fetch_topic() keeps only titles that mention a search word."""
    root = ET.fromstring(fetch(f"https://www.reddit.com/r/{sub}/new/.rss?limit=50"))
    out = []
    for e in root.findall(f"{ATOM}entry"):
        l = e.find(f"{ATOM}link")
        out.append({"title": _html.unescape(_text(e, f"{ATOM}title")), "link": l.get("href") if l is not None else "",
                    "when": _text(e, f"{ATOM}updated", f"{ATOM}published"), "src": "r/" + sub})
    return out

def _hn(q):
    d = json.loads(fetch(f"https://hn.algolia.com/api/v1/search_by_date?query={quote_plus(q)}&tags=story&hitsPerPage=20"))
    return [{"title": h.get("title") or "", "link": h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
             "when": h.get("created_at", ""), "src": "Hacker News"} for h in d.get("hits", [])]

def _news(q):
    out = []
    for x in rss(f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en", "Google News"):
        title, src = x["title"], "Google News"
        m = re.match(r"(.*) - ([^-]{2,60})$", title)                   # Google News titles end with " - Publisher"
        if m:
            title, src = m.group(1).strip(), m.group(2).strip()
        out.append({"title": title, "link": x["link"], "when": x["when"], "src": src})
    return out

def fetch_topic(t, gap=0):
    """All of a topic's sources, one request at a time. Returns (headlines, errors)."""
    q, got, errs = query(t), [], []
    jobs = ([("news", lambda: _news(q))] if t["sources"].get("news") else []) + \
           ([("hn", lambda: _hn(q))] if t["sources"].get("hn") else []) + \
           [(f"r/{s}", (lambda s=s: _reddit_search(s, q))) for s in t["sources"].get("reddit", [])]
    for i, (name, fn) in enumerate(jobs):
        if i and gap and name.startswith("r/"):
            time.sleep(gap)
        try:
            got += fn()
        except Exception as e:  # noqa: BLE001
            errs.append(f"{name}: {str(e)[:80]}")
    keys = [norm(w) for w in t["words"]]
    return [h for h in got if h["title"] and any(k and k in norm(h["title"]) for k in keys)], errs

def _when(s):
    for f in ("%a, %d %b %Y %H:%M:%S %Z", "%a, %d %b %Y %H:%M:%S %z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            d = datetime.strptime(s, f)
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (ValueError, TypeError):
            pass
    return ""

NEG = re.compile(r"\b(no|not|hasn'?t|haven'?t|isn'?t|won'?t|doesn'?t|denies|denied|deny|rumou?rs?|unlikely|cancel(?:s|ed|led)?)\b")

def signal(t, low):
    """The first signal word in a headline, unless the headline is a denial or a rumor ("No, Mazda Hasn't Confirmed…")."""
    if NEG.search(low):
        return ""
    return next((s for s in t["signals"] if re.search(r"\b" + re.escape(s), low)), "")

def refresh(tid, gap=20):
    """Check one topic now and merge what's new."""
    with WLOCK:
        d = load(); t = next((x for x in d["topics"] if x["id"] == tid), None)
    if not t:
        return
    found, errs = fetch_topic(t, gap)
    with WLOCK:
        d = load(); t = next((x for x in d["topics"] if x["id"] == tid), None)
        if not t:
            return
        hits = d["hits"].setdefault(tid, [])
        have = {h["link"] for h in hits} | {norm(h["title"]) for h in hits}
        stamp = now()
        for h in found:
            if h["link"] in have or norm(h["title"]) in have:
                continue
            have |= {h["link"], norm(h["title"])}
            low = h["title"].lower()
            hits.append({"title": h["title"][:200], "link": h["link"], "src": h["src"][:40], "when": _when(h["when"]),
                         "first": stamp, "signal": signal(t, low)})
            if hits[-1]["signal"]:
                hits[-1]["pin"] = True        # big news goes to the top of the News feed until dismissed
        hits.sort(key=lambda h: h.get("when") or h["first"], reverse=True)
        del hits[KEEP:]
        t["checked"], t["err"] = stamp, "; ".join(errs)
        save(d)

def loop():
    """Background: check whichever topic is due, one at a time; Reddit searches 20 s apart."""
    time.sleep(60)
    while True:
        try:
            d = load()
            due = [t for t in d["topics"] if not t.get("checked") or
                   (datetime.now(timezone.utc) - datetime.strptime(t["checked"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).total_seconds() > EVERY]
            if due:
                refresh(due[0]["id"])
        except Exception:  # noqa: BLE001
            pass
        time.sleep(90)

# ---------- the page's API ----------

def shown(h, prefs):
    """A headline counts unless you hid it or muted (disliked) its source."""
    return not h.get("hidden") and prefs.get(h["src"], 0) >= 0

def state():
    d = load()
    prefs = d.get("prefs", {})
    out, pins = [], []
    for t in d["topics"]:
        hs = d["hits"].get(t["id"], [])
        vis = [h for h in hs if shown(h, prefs)]
        fresh = [h for h in vis if h["first"] > (t.get("seen") or "")]
        out.append({**t, "new": len(fresh), "count": len(vis), "hidden": len(hs) - len(vis), "signals_new": sum(1 for h in fresh if h["signal"])})
        pins += [{**h, "topic": t["id"], "tname": t["name"]} for h in vis if h.get("pin")]
    pins.sort(key=lambda h: h.get("when") or h["first"], reverse=True)
    return {"topics": out, "hits": d["hits"], "prefs": prefs, "pins": pins[:4], "sources": SOURCES, "default_signals": SIGNALS}

def suggest(words):
    """Subreddits for these words (Reddit's own subreddit search), as a recommendation the page can add with one click."""
    q = " ".join(words)[:80]
    try:
        d = json.loads(fetch(f"https://www.reddit.com/subreddits/search.json?q={quote_plus(q)}&limit=8"))
    except Exception:  # noqa: BLE001
        return []
    return [{"name": c["data"]["display_name"], "subs": c["data"].get("subscribers") or 0,
             "about": (c["data"].get("public_description") or "")[:120]}
            for c in d.get("data", {}).get("children", []) if not c["data"].get("over18")][:8]

def post(a):
    op = a.get("op")
    with WLOCK:
        d = load()
        if op == "add":
            t = clean_topic(a.get("topic") or {})
            base, n = t["id"], 2
            while any(x["id"] == t["id"] for x in d["topics"]):
                t["id"], n = f"{base}-{n}", n + 1
            d["topics"].append(t); save(d)
            threading.Thread(target=refresh, args=(t["id"],), daemon=True).start()
            return {"note": f"Watching {t['name']}", "id": t["id"]}
        t = next((x for x in d["topics"] if x["id"] == a.get("id")), None)
        if not t and op not in ("suggest", "pref"):
            raise ValueError("That topic is gone")
        if op == "update":
            i = d["topics"].index(t)
            d["topics"][i] = clean_topic({**(a.get("topic") or {})}, t); save(d)
            threading.Thread(target=refresh, args=(t["id"],), daemon=True).start()
            return {"note": f"Updated {t['name']}"}
        if op == "remove":
            d["topics"].remove(t); d.setdefault("removed", []).append({**t, "removed": now(), "hits": d["hits"].pop(t["id"], [])})
            d["removed"] = d["removed"][-20:]; save(d)
            return {"note": f"Stopped watching {t['name']}"}
        if op == "move":                 # reorder the topic list: {id, by: -1 | 1}
            i = d["topics"].index(t); j = max(0, min(len(d["topics"]) - 1, i + int(a.get("by") or 0)))
            d["topics"].insert(j, d["topics"].pop(i)); save(d)
            return {"note": ""}
        if op == "hit":                  # one headline: {id, link, pin: bool} or {id, link, hidden: bool}
            h = next((x for x in d["hits"].get(t["id"], []) if x["link"] == a.get("link")), None)
            if not h:
                raise ValueError("That headline is gone")
            for k in ("pin", "hidden"):
                if k in a:
                    h[k] = bool(a[k])
            if h.get("hidden"):
                h["pin"] = False
            save(d)
            return {"note": ""}
        if op == "seen":
            t["seen"] = now(); save(d)
            return {"note": ""}
        if op == "refresh":
            threading.Thread(target=refresh, args=(t["id"], 5), daemon=True).start()
            return {"note": f"Checking {t['name']}…"}
    if op == "pref":                     # like (1), mute (-1) or clear (0) a source, for every topic
        with WLOCK:
            d = load(); src = str(a.get("src") or "")[:40]; v = int(a.get("v") or 0)
            pr = d.setdefault("prefs", {})
            if v:
                pr[src] = 1 if v > 0 else -1
            else:
                pr.pop(src, None)
            save(d)
        return {"note": ""}
    if op == "suggest":
        return {"subs": suggest(a.get("words") or [])}
    raise ValueError("Unknown action")
