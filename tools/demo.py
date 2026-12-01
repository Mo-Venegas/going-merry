"""Made-up demo data, so the page shows something on first run. Never real data.

    python3 tools/demo.py          # writes data/ (refuses to overwrite unless --force)
"""
import json, os, sys
from datetime import date, datetime, timedelta

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(HOME, "data")
if os.path.exists(os.path.join(D, "items.json")) and "--force" not in sys.argv:
    sys.exit("data/ already has files; add --force to replace them with demo data")
os.makedirs(D, exist_ok=True)
t = date.today()
items = [
    {"id": "passport", "group": "Life", "title": "Renew the passport", "next": "Book an appointment online", "effort": "15 min",
     "due": (t + timedelta(days=40)).isoformat(), "detail": "It expires in March; renewals take about six weeks.", "source": "Demo", "asof": t.isoformat(), "done": False},
    {"id": "backup-test", "group": "Server", "title": "Test a restore from last week's backup", "next": "Restore one folder to a scratch disk",
     "effort": "30 min", "detail": "A backup nobody has restored is a hope, not a backup.", "source": "Demo", "asof": t.isoformat(), "done": False},
    {"id": "router", "group": "Decide", "title": "Pick a new router", "next": "Compare the two shortlisted models", "effort": "20 min",
     "detail": "", "source": "Demo", "asof": t.isoformat(), "done": False},
    {"id": "dentist", "group": "Life", "title": "Dentist cleaning", "next": "Call to schedule", "effort": "5 min", "due": (t + timedelta(days=6)).isoformat(),
     "detail": "", "source": "Demo", "asof": t.isoformat(), "done": False},
]
json.dump(items, open(os.path.join(D, "items.json"), "w"), indent=1)
apps = [("Jellyfin", "https://jellyfin.example.com", "#0b3d3a", "Media"), ("Nextcloud", "https://cloud.example.com", "#0a2a5c", "Files"),
        ("Immich", "https://photos.example.com", "#2b2a12", "Media"), ("Home Assistant", "https://home.example.com", "#123a5c", "Home"),
        ("Uptime Kuma", "https://status.example.com", "#123b22", "Server"), ("Portainer", "https://docker.example.com", "#13315c", "Server"),
        ("Gmail", "https://mail.google.com", "#5a1414", "Web"), ("YouTube", "https://youtube.com", "#4a0f0f", "Web"),
        ("Wikipedia", "https://wikipedia.org", "#2a2f36", "Web"), ("GitHub", "https://github.com", "#1d2430", "Web")]
groups = sorted({g for *_, g in apps})
lib = [{"id": n.lower().replace(" ", "-"), "name": n, "url": u, "color": c, "tags": [g.lower()], "pinned": True} for n, u, c, g in apps]
gid = {g: "g-" + g.lower() for g in groups}
doc = {"version": 2, "rev": 1, "library": lib, "options": {"sky": {"mode": "live", "golden": 1, "night": 1}},
       "pages": [{"id": "home", "name": "Home", "template": "start", "design": {"tiles": "ports"}, "groups": [],
                  "items": [{"link": l["id"], "group": ""} for l in lib]},
                 {"id": "categories", "name": "Categories", "template": "categories", "design": {"tiles": "tiles"},
                  "groups": [{"id": gid[g], "name": g} for g in groups],
                  "items": [{"link": l["id"], "group": gid[g]} for l, (*_, g) in zip(lib, apps)]}]}
json.dump(doc, open(os.path.join(D, "links.json"), "w"), indent=1)
now = datetime.now()
json.dump({"written": now.isoformat(timespec="minutes"), "model": "sample", "headline": "This is a sample briefing: turn on the AI briefing to get your own.",
           "sections": [{"title": "Inbox", "items": [{"bold": "Sample", "text": "Each line says who or what, and what it needs from you."}]}],
           "events": [], "sources": ["Sample"], "gaps": []}, open(os.path.join(D, "briefing.json"), "w"), indent=1)
json.dump({"topics": [{"id": "example", "name": "A new hot hatch", "words": ["hot hatch"], "signals": ["announces", "unveils", "revealed", "official"],
                       "sources": {"news": True, "hn": False, "reddit": []}, "added": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "seen": "", "checked": "", "err": ""}],
           "hits": {}}, open(os.path.join(D, "outpost.json"), "w"), indent=1)
print("Demo data written to data/. Delete data/ to start empty.")
