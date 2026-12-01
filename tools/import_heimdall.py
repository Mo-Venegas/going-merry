#!/usr/bin/env python3
"""One-time import of Heimdall's apps into data/links.json, with their icons in data/icons/ (P2a, 2026-11-16).

Reads Heimdall the way a browser does (the dashboard, the item list, and the edit form of each app that isn't on the
dashboard); it never submits anything. Pinned on Heimdall's dashboard -> shown; unpinned -> hidden. Groups, names and
pins for the apps already in Merry's Launch menu come from config/merry.json, so the menu stays as it was.
  python3 tools/import_heimdall.py           write data/links.json (refuses to overwrite one that exists)
  python3 tools/import_heimdall.py --dry     print what it would write
  python3 tools/import_heimdall.py --force   overwrite (loses edits made since the import)
"""
import html, io, json, os, re, sys, urllib.request

MERRY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEIMDALL = "https://heimdall.example.com"
OUT = os.path.join(MERRY, "data", "links.json")
ICONS = os.path.join(MERRY, "data", "icons")
UA = "going-merry/1.0 (personal dashboard; one-time import)"

GROUPS = ["My apps", "Media", "Files & life", "Web", "Server"]
# Apps that aren't in the Launch menu: where they go. Everything else not listed lands in "Web".
EXTRA_GROUP = {"Going Merry": "My apps", "Plex": "Media", "Odysseus": "My apps", "Cockpit": "Server",
               "Portainer": "Server", "Pi-hole": "Server", "Heimdall": "Server"}
# Tags cut across groups; groups already sort the rest. the owner can change them on the page (P2b).
TAGS = {"Jellyfin": ["watch"], "Plex": ["watch"], "Seerr": ["watch"], "YouTube": ["watch"], "Twitch": ["watch"],
        "an app": ["read"], "BookStack": ["read"], "Ollama": ["ai"], "ChatGPT": ["ai"], "Claude": ["ai"],
        "Gmail": ["mail"], "Yahoo Mail": ["mail"], "Amazon": ["shopping"], "PC Part Picker": ["shopping"],
        "an app": ["pokemon"], "an app": ["pokemon", "dev"], "Log Pose Studio": ["dev"],
        "Netdata": ["monitor"], "Uptime Kuma": ["monitor"], "Glances": ["monitor"], "Dozzle": ["monitor"]}
PRIVATE_GROUPS = {"Server"}        # admin pages: shown only on the LAN or Tailscale
PRIVATE = {"Budgeting"}
RENAME = {"Nginx Proxy Manager": "Proxy Manager", "Bookstack": "BookStack", "Champions_Deck_Dev": "an app"}

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def main():
    dry, force = "--dry" in sys.argv, "--force" in sys.argv
    if os.path.exists(OUT) and not (dry or force):
        sys.exit(f"{OUT} exists; --force overwrites it (and loses edits since the import).")
    dash = get(HEIMDALL + "/").decode()
    pinned = {i: a == "active" for n, a, i in re.findall(r'<li>([^<]+)<a class="(active|)" data-tag="0" data-id="(\d+)"', dash)}
    tiles = {}
    for sec in re.findall(r'<section class="item-container[^"]*" data-name="[^"]*" data-id="(\d+)">(.*?)</section>', dash, re.S):
        i, body = sec
        col = re.search(r'background-color:\s*([^;"]+)', body)
        img = re.search(r'<img class="app-icon" src="([^"]+)"', body)
        tiles[i] = {"color": col and col.group(1).strip(), "icon": img and img.group(1)}
    items = get(HEIMDALL + "/items").decode()
    rows = re.findall(r'<td>([^<]*)</td>\s*<td><a href="([^"]+)">.*?/items/(\d+)/edit', items, re.S)
    conf = json.load(open(os.path.join(MERRY, "config", "merry.json")))
    launch = {}
    for g in conf.get("launch", {}).get("groups", []):
        for k, a in enumerate(g["apps"]):
            launch[a["url"].rstrip("/")] = (g["name"], k, a)
    links, order = [], {}
    for name, url, i in rows:
        name = RENAME.get(html.unescape(name).strip(), html.unescape(name).strip())
        url = html.unescape(url)
        t = tiles.get(i)
        if t is None:                                    # not on the dashboard: read its edit form
            form = get(f"{HEIMDALL}/items/{i}/edit").decode()
            col = re.search(r'name="colour"[^>]*value="([^"]*)"', form) or re.search(r'value="([^"]*)"[^>]*name="colour"', form)
            img = re.search(r'<img[^>]+src="([^"]*storage/icons/[^"]+)"', form)
            t = {"color": col and col.group(1), "icon": img and img.group(1)}
        hit = launch.get(url.rstrip("/"))
        group = hit[0] if hit else EXTRA_GROUP.get(name, "Web")
        if hit:
            name = hit[2]["name"]
        icon = None
        if t.get("icon"):
            ext = os.path.splitext(t["icon"])[1].lower() or ".png"
            icon = slug(name) + ext
            if not dry:
                os.makedirs(ICONS, exist_ok=True)
                data = get(t["icon"])
                if ext in (".png", ".webp"):
                    try:
                        from PIL import Image
                        im = Image.open(io.BytesIO(data)); im.thumbnail((128, 128))
                        buf = io.BytesIO(); im.save(buf, "PNG" if ext == ".png" else "WEBP"); data = buf.getvalue()
                    except Exception:  # noqa: BLE001 (keep the original if it can't be resized)
                        pass
                open(os.path.join(ICONS, icon), "wb").write(data)
        n = order.get(group, 0); order[group] = n + 1
        links.append({"id": slug(name), "name": name, "url": url, "icon": icon, "color": t.get("color") or "#1d2b38",
                      "tags": TAGS.get(name, []), "group": group, "order": hit[1] if hit else 100 + n,
                      "hidden": not pinned.get(i, True), "private": group in PRIVATE_GROUPS or name in PRIVATE,
                      "pinned": bool(hit)})
    h = conf["launch"]["home"]                           # Heimdall itself, for the trial
    if not any(l["url"].rstrip("/") == h["url"].rstrip("/") for l in links):
        if not dry:
            import shutil
            shutil.copy(os.path.join(MERRY, "icon", "apps", h["icon"]), os.path.join(ICONS, h["icon"]))
        links.append({"id": "heimdall", "name": "Heimdall", "url": h["url"], "icon": h["icon"], "color": h.get("color", "#1d2b38"),
                      "tags": [], "group": "Server", "order": 999, "hidden": False, "private": True, "pinned": False})
    links.sort(key=lambda l: (GROUPS.index(l["group"]), l["order"], l["name"].lower()))
    for g in GROUPS:                                      # tidy order numbers: 0, 1, 2 … within each group
        for k, l in enumerate(x for x in links if x["group"] == g):
            l["order"] = k
    doc = {"version": 1, "imported": f"from Heimdall, {len(links)} links", "groups": GROUPS, "links": links}
    for l in links:
        print(f'{l["group"]:13} {l["name"]:20} {"hidden " if l["hidden"] else ""}{"private " if l["private"] else ""}'
              f'{"pinned " if l["pinned"] else ""}{l["color"]:8} {l["icon"]} {l["url"]}')
    if not dry:
        tmp = OUT + ".tmp"
        json.dump(doc, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, OUT)
        print(f"wrote {OUT}")

if __name__ == "__main__":
    main()
