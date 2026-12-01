"""Links data (P2b, 2026-11-17): data/links.json version 2, saving with history and Undo, and quick-add lookups.

Shape (version 2):
  library   every link: id, name, url, icon (a file in data/icons/), color, tags, description, private, pinned
  pages     the pages that show links, as tabs (2026-11-17: the owner's Homepage and Categories). Each: id, name,
            template (grid, categories, start, directory; P2c, 2026-11-17), design {tiles: the page's look},
            groups [{id, name, design, place}] (shown as "categories") and items [{link, group, hidden, design, place}]
            in page order. An item with group "" has no category: those come first, as one open grid. hidden: the
            link is Hidden on that page but keeps its place, so Show puts it back. A link with no item on a page is
            Hidden there too (a Directory page shows every link except the hidden ones). A link can be on several
            pages; search, All links and the link list find every link.
  options   default_page: the page /links opens (P2c-3)
  rev       goes up by one on every save; a client that sends an old rev gets a 409 and fresh data.
Version 1 (P2a: one flat list with group, order, hidden) is migrated on first load; the original is kept as
data/links.v1.json.bak. Every save first copies the current file into data/links-history/ (the newest 30 are kept);
Undo puts the newest one back.
"""
import base64, hashlib, html, json, os, re, threading, time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import urljoin, urlparse
from app.core import HOME, UA

LINKS = os.path.join(HOME, "data", "links.json")
ICONDIR = os.path.join(HOME, "data", "icons")
HISTDIR = os.path.join(HOME, "data", "links-history")
KEEP = 30
WLOCK = threading.RLock()     # re-entrant: load() may save a migration while change() holds it
ICON_RE = re.compile(r"[a-z0-9-]+\.(png|svg|webp|jpg|ico|gif)")
COLOR_RE = re.compile(r"#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?")
DEFAULT_COLOR = "#1d2b38"
MAX_ICON = 512 * 1024

class Conflict(Exception):
    """The client's rev is out of date (another tab or device saved first)."""

class Bad(ValueError):
    """A request Merry won't apply; the message is shown to the owner."""

def slug(s, n=40):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n].strip("-")

LOOKS = ("cards", "tiles", "ports", "index")
TEMPLATES = ("grid", "categories", "start", "directory")
TEMPLATE_LOOK = {"grid": "tiles", "categories": "cards", "start": "ports", "directory": "index"}

def new_page(pid="home", name="Homepage", template="grid"):
    return {"id": pid, "name": name, "template": template, "design": {}, "groups": [], "items": []}

def template_of(pg):
    t = pg.get("template")
    return t if t in TEMPLATES else ("categories" if pg.get("groups") else "grid")

def item(pg, lid):
    return next((it for it in pg["items"] if it["link"] == lid), None)

def link_name(doc, lid):
    l = next((x for x in doc["library"] if x["id"] == lid), None)
    if not l:
        raise Bad("That link is gone (maybe deleted elsewhere)")
    return l["name"]

def group_of(pg, gid):
    g = next((g for g in pg["groups"] if g["id"] == gid), None)
    if not g:
        raise Bad("That category is gone (maybe deleted elsewhere)")
    return g

def _insert(pg, it, before):
    """Put item it just before the item for link `before`, or at the end of its category when before is empty."""
    items = [x for x in pg["items"] if x is not it]
    i = next((k for k, x in enumerate(items) if x["link"] == before), None) if before else None
    if i is None:
        same = [k for k, x in enumerate(items) if x["group"] == it["group"]] if template_of(pg) == "categories" else []
        i = same[-1] + 1 if same else len(items)
    items.insert(i, it)
    pg["items"] = items

def empty():
    return {"version": 2, "rev": 0, "options": {}, "library": [], "pages": [new_page()]}

def migrate(v1):
    """Version 1 → 2. Hidden links stay in the library and leave the page."""
    links = v1.get("links", [])
    names = list(v1.get("groups", [])) + sorted({l.get("group", "") for l in links} - set(v1.get("groups", [])))
    gids, groups = {}, []
    for g in names:
        gid, n = slug(g) or "group", 2
        while gid in gids.values():
            gid, n = f"{slug(g) or 'group'}-{n}", n + 1
        gids[g] = gid
        groups.append({"id": gid, "name": g, "design": {}, "place": {}})
    lib = [{"id": l["id"], "name": l["name"], "url": l["url"], "icon": l.get("icon") or "", "color": l.get("color") or DEFAULT_COLOR,
            "tags": list(l.get("tags", [])), "description": l.get("description", ""), "private": bool(l.get("private")),
            "pinned": bool(l.get("pinned"))} for l in links]
    items = []
    for g in names:
        for l in sorted((l for l in links if l.get("group", "") == g and not l.get("hidden")),
                        key=lambda l: (l.get("order", 0), l["name"].lower())):
            items.append({"link": l["id"], "group": gids[g], "design": {}, "place": {}})
    doc = empty()
    doc["imported"] = v1.get("imported", "")
    doc["pages"] = [new_page("links", "Links")]
    doc["library"], doc["pages"][0]["groups"], doc["pages"][0]["items"] = lib, groups, items
    return doc

def _write(doc):
    tmp = LINKS + ".tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    os.replace(tmp, LINKS)

def load():
    try:
        with open(LINKS) as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return empty()
    if doc.get("version", 1) < 2:
        with WLOCK:
            bak = os.path.join(HOME, "data", "links.v1.json.bak")
            if not os.path.exists(bak):
                with open(bak, "w") as f:
                    json.dump(doc, f, indent=1, ensure_ascii=False)
            doc = migrate(doc)
            _write(doc)
    if not doc.get("pages"):
        doc["pages"] = [new_page()]
    if grid24(doc):
        with WLOCK:
            _write(doc)
    return doc

def grid24(doc):
    """Block grids went from 12 columns × 6 rows a screen to 24 × 12 (the owner, 2026-11-17: "more resize squares"): a page
    whose places are in the old units gets every number doubled, so the layout looks the same. True when changed."""
    changed = False
    for pg in doc.get("pages", []):
        des = pg.setdefault("design", {})
        if des.get("grid") == 24 and des.get("unit") not in (12, "sq"):   # rows of about 66 px became steps of 12 px (heights now
            for g in pg.get("groups", []):                     # follow the links; the page sets h): y × 5.5
                p = g.get("place") or {}
                if all(isinstance(p.get(k), int) for k in ("x", "y", "w", "h")):
                    g["place"] = {**p, "y": round(p["y"] * 5.5), "h": round(p["h"] * 5.5)}
            des["unit"] = 12
            changed = True
        if des.get("grid") == 24 and des.get("unit") == 12:   # 12 px steps became square rows (about 79 px)
            for g in pg.get("groups", []):
                p = g.get("place") or {}
                if all(isinstance(p.get(k), int) for k in ("x", "y", "w", "h")):
                    g["place"] = {**p, "y": round(p["y"] * 12 / 79), "h": max(2, round(p["h"] * 12 / 79))}
            des["unit"] = "sq"
            changed = True
        if des.get("grid") == 24:
            continue
        for g in pg.get("groups", []):
            p = g.get("place") or {}
            if all(isinstance(p.get(k), int) for k in ("x", "y", "w", "h")):
                g["place"] = {k: p[k] * 2 for k in ("x", "y", "w", "h")}
        pg.setdefault("design", {})["grid"] = 24
        pg["design"]["unit"] = "sq"
        for g in pg.get("groups", []):
            p = g.get("place") or {}
            if all(isinstance(p.get(k), int) for k in ("x", "y", "w", "h")):
                g["place"] = {**p, "y": round(p["y"] * 5.5 * 12 / 79), "h": max(2, round(p["h"] * 5.5 * 12 / 79))}
        changed = True
    return changed

def page(doc, pid):
    pg = next((p for p in doc["pages"] if p["id"] == pid), None)
    if not pg:
        raise Bad("That page is gone (maybe deleted elsewhere)")
    return pg

def unique(base, taken):
    base = base or "x"
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    return out

# ---------- history and Undo ----------

def history():
    """Saved versions, newest first: [{name, saved, note}] (note: the change made after this version)."""
    try:
        names = sorted((n for n in os.listdir(HISTDIR) if n.endswith(".json")), reverse=True)
    except OSError:
        return []
    out = []
    for n in names:
        try:
            h = json.load(open(os.path.join(HISTDIR, n)))
            out.append({"name": n, "saved": h.get("saved", ""), "note": h.get("note", "")})
        except (OSError, ValueError):
            continue
    return out

def _push(doc, note):
    os.makedirs(HISTDIR, exist_ok=True)
    name = f"{time.time_ns() // 1_000_000}.json"
    with open(os.path.join(HISTDIR, name), "w") as f:
        json.dump({"saved": datetime.now().astimezone().isoformat(timespec="seconds"), "note": note, "doc": doc}, f, ensure_ascii=False)
    for old in sorted(n for n in os.listdir(HISTDIR) if n.endswith(".json"))[:-KEEP]:
        os.remove(os.path.join(HISTDIR, old))

def change(rev, fn):
    """Apply fn(doc) -> note to the current doc and save it, keeping the old version. Raises Conflict on a stale rev."""
    with WLOCK:
        cur = load()
        if rev is not None and rev != cur.get("rev", 0):
            raise Conflict()
        doc = json.loads(json.dumps(cur))
        note = fn(doc)
        doc["rev"] = cur.get("rev", 0) + 1
        _push(cur, note)
        _write(doc)
        return doc, note

def undo(rev):
    with WLOCK:
        cur = load()
        if rev is not None and rev != cur.get("rev", 0):
            raise Conflict()
        hist = history()
        if not hist:
            raise Bad("Nothing to undo")
        path = os.path.join(HISTDIR, hist[0]["name"])
        doc = json.load(open(path))["doc"]
        doc["rev"] = cur.get("rev", 0) + 1
        _write(doc)
        os.remove(path)
        return doc, hist[0]["note"]

def restore(rev, name):
    if not re.fullmatch(r"\d+\.json", name or ""):
        raise Bad("No such version")
    path = os.path.join(HISTDIR, name)
    try:
        h = json.load(open(path))
    except (OSError, ValueError):
        raise Bad("No such version") from None
    when = h.get("saved", "")[:16].replace("T", " ")
    def fn(doc):
        doc.clear(); doc.update(h["doc"])
        return f"Restored the version from {when}"
    return change(rev, fn)

# ---------- checking what the page sends ----------

def clean_url(u):
    u = (u or "").strip()
    if u and "://" not in u:
        u = "https://" + u
    p = urlparse(u)
    try:
        p.port                                            # raises on "javascript:alert(1)" turned into a host
    except ValueError:
        raise Bad("A link needs an http or https address") from None
    if p.scheme not in ("http", "https") or not re.fullmatch(r"[a-z0-9._~%-]+|\[[0-9a-f:.]+\]", (p.hostname or ""), re.I) or len(u) > 2000:
        raise Bad("A link needs an http or https address")
    return u

def save_icon(data_uri, base):
    """A data: URI from the page (upload, paste or a looked-up candidate) → a file in data/icons/. Returns the name."""
    m = re.fullmatch(r"data:([\w/+.-]+)?(;base64)?,(.*)", data_uri or "", re.S)
    if not m or not m.group(2):
        raise Bad("That icon isn't an image")
    try:
        raw = base64.b64decode(m.group(3), validate=False)
    except ValueError:
        raise Bad("That icon isn't an image") from None
    if len(raw) > MAX_ICON:
        raise Bad("Icons can be up to 512 KB")
    ext = sniff(raw)
    if not ext:
        raise Bad("That icon isn't a PNG, SVG, WebP, JPEG, GIF or ICO")
    name = f"{slug(base, 30) or 'icon'}-{hashlib.sha1(raw).hexdigest()[:8]}.{ext}"
    os.makedirs(ICONDIR, exist_ok=True)
    path = os.path.join(ICONDIR, name)
    if not os.path.exists(path):          # icons are never deleted: Undo and old versions may point at them
        with open(path, "wb") as f:
            f.write(raw)
    return name

def sniff(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if raw[:3] == b"\xff\xd8\xff": return "jpg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP": return "webp"
    if raw[:4] in (b"\x00\x00\x01\x00",): return "ico"
    if raw[:4] == b"GIF8": return "gif"
    head = raw[:2000].lstrip().lower()
    if b"<svg" in head and (head.startswith(b"<svg") or head.startswith(b"<?xml") or head.startswith(b"<!--") or head.startswith(b"<!doctype svg")):
        return "svg"
    return ""

def clean_link(src, old=None):
    """The fields Merry keeps, checked. old: the stored link when editing (unsent fields keep their value)."""
    l = dict(old or {"icon": "", "color": DEFAULT_COLOR, "tags": [], "description": "", "private": False, "pinned": False})
    if "url" in src or not old:
        l["url"] = clean_url(src.get("url"))
    if "name" in src or not old:
        l["name"] = (src.get("name") or "").strip()[:80] or urlparse(l["url"]).netloc.removeprefix("www.")
    if "color" in src:
        c = (src.get("color") or "").strip()
        l["color"] = c if COLOR_RE.fullmatch(c) else DEFAULT_COLOR
    if "tags" in src:
        tags = src["tags"] if isinstance(src["tags"], list) else re.split(r"[,\s]+", str(src["tags"]))
        l["tags"] = list(dict.fromkeys(t for t in (slug(str(t), 24) for t in tags) if t))[:10]
    if "description" in src:
        l["description"] = re.sub(r"\s+", " ", str(src.get("description") or "")).strip()[:300]
    if "scale" in src:                          # icon size inside its box: 0.6 to 1.6, 1 = as drawn (2026-11-20)
        try:
            l["scale"] = round(max(.6, min(1.6, float(src["scale"]))), 2)
        except (TypeError, ValueError):
            l["scale"] = 1
        if l["scale"] == 1:
            l.pop("scale")
    for k in ("private", "pinned"):
        if k in src:
            l[k] = bool(src[k])
    if "icon" in src:
        i = src.get("icon") or ""
        l["icon"] = i if ICON_RE.fullmatch(i) and os.path.exists(os.path.join(ICONDIR, i)) else ""
    if src.get("icon_data"):
        l["icon"] = save_icon(src["icon_data"], l["name"])
    return l

def place(doc, lid, places):
    """Where a link shows, page by page. places: {page id: {"on": False}} hides it there (keeping its place);
    {"on": True, "group": "" or a category id, "new_group": "name", "before": link id or ""} shows it there, in that
    category; "before" (when sent) moves it before that link, "" to the end. Pages that aren't named are left alone."""
    if not isinstance(places, dict):
        return
    for pid, spec in places.items():
        pg = page(doc, pid)
        spec = spec if isinstance(spec, dict) else {}
        cur = item(pg, lid)
        if not spec.get("on"):
            if cur:
                cur["hidden"] = True
            elif template_of(pg) == "directory":
                pg["items"].append({"link": lid, "group": "", "hidden": True, "design": {}, "place": {}})
            continue
        where = str(spec.get("group") or "") if "group" in spec else (cur["group"] if cur else "")
        name = str(spec.get("new_group") or "").strip()[:60]
        if name:
            g = next((g for g in pg["groups"] if g["name"].lower() == name.lower()), None)
            if not g:
                g = {"id": unique(slug(name) or "category", {x["id"] for x in pg["groups"]}), "name": name, "design": {}, "place": {}}
                pg["groups"].append(g)
            where = g["id"]
        if where and not any(g["id"] == where for g in pg["groups"]):
            raise Bad("No such category")
        if cur:
            cur.pop("hidden", None)
            if cur["group"] != where:
                cur["group"] = where
                _insert(pg, cur, None)
        else:
            cur = {"link": lid, "group": where, "design": {}, "place": {}}
            _insert(pg, cur, None)
        if "before" in spec and spec["before"] != lid:
            _insert(pg, cur, str(spec["before"] or ""))

def tidy(doc):
    """On every page: drop items whose link or group is gone, and duplicates."""
    ids = {l["id"] for l in doc["library"]}
    for pg in doc["pages"]:
        gids, seen, items = {g["id"] for g in pg["groups"]} | {""}, set(), []
        for it in pg["items"]:
            if it.get("link") in ids and it.get("group") in gids and it["link"] not in seen:
                seen.add(it["link"]); items.append(it)
        pg["items"] = items

# ---------- operations (POST /api/links) ----------

def op_add(doc, a):
    l = clean_link(a.get("link") or {})
    base, n = slug(l["name"]) or "link", 2
    lid = base
    while any(x["id"] == lid for x in doc["library"]):
        lid, n = f"{base}-{n}", n + 1
    l = {"id": lid, **l}
    doc["library"].append(l)
    place(doc, lid, a.get("places"))
    return f"Added {l['name']}"

def op_update(doc, a):
    l = next((x for x in doc["library"] if x["id"] == a.get("id")), None)
    if not l:
        raise Bad("That link is gone (maybe deleted elsewhere)")
    l.update(clean_link(a.get("link") or {}, l))
    place(doc, l["id"], a.get("places"))
    return f"Edited {l['name']}"

def op_delete(doc, a):
    l = next((x for x in doc["library"] if x["id"] == a.get("id")), None)
    if not l:
        raise Bad("That link is gone (maybe deleted elsewhere)")
    doc["library"].remove(l)
    tidy(doc)
    return f"Deleted {l['name']}"

def op_hide(doc, a):
    """Hide or show a link on one page (hiding keeps its place); ids: several at once (Show all, Show selected)."""
    if isinstance(a.get("ids"), list):
        ids = [str(i) for i in a["ids"]][:500]
        if not ids:
            raise Bad("Nothing picked")
        for lid in ids:
            op_hide(doc, {**a, "ids": None, "id": lid})
        pg = page(doc, a.get("page"))
        return f"{'Hid' if a.get('hidden', True) else 'Showed'} {len(ids)} links on {pg['name']}"
    pg, lid = page(doc, a.get("page")), str(a.get("id") or "")
    name, it = link_name(doc, lid), item(pg, lid)
    if a.get("hidden", True):
        if it:
            it["hidden"] = True
        else:
            pg["items"].append({"link": lid, "group": "", "hidden": True, "design": {}, "place": {}})
        return f"Hid {name} on {pg['name']}"
    if it:
        it.pop("hidden", None)
    else:
        _insert(pg, {"link": lid, "group": "", "design": {}, "place": {}}, None)
    return f"Showed {name} on {pg['name']}"

def op_move(doc, a):
    """Arrange: move a link before another (or to the end of a category), or swap two links."""
    pg, lid = page(doc, a.get("page")), str(a.get("id") or "")
    name, it = link_name(doc, lid), item(pg, lid)
    if not it or it.get("hidden"):
        raise Bad(f"{name} isn't showing on {pg['name']}")
    if a.get("swap"):
        other = item(pg, str(a["swap"]))
        if not other or other is it:
            raise Bad("The link to swap with is gone")
        i, j = pg["items"].index(it), pg["items"].index(other)
        pg["items"][i], pg["items"][j] = other, it
        it["group"], other["group"] = other["group"], it["group"]
        return f"Swapped {name} and {link_name(doc, other['link'])}"
    if template_of(pg) == "categories":            # other templates don't show categories, so a move keeps it
        g = str(a.get("group", it["group"]) or "")
        if g:
            group_of(pg, g)
        it["group"] = g
    _insert(pg, it, str(a.get("before") or ""))
    return f"Moved {name}"

def op_group_add(doc, a):
    pg = page(doc, a.get("page"))
    name = str(a.get("name") or "").strip()[:60]
    if not name:
        raise Bad("A category needs a name")
    if any(g["name"].lower() == name.lower() for g in pg["groups"]):
        raise Bad(f"{pg['name']} already has a category called {name}")
    pg["groups"].append({"id": unique(slug(name) or "category", {g["id"] for g in pg["groups"]}), "name": name, "design": {}, "place": {}})
    return f"Added the category {name}"

def op_group_update(doc, a):
    pg = page(doc, a.get("page"))
    g = group_of(pg, a.get("group"))
    if "cols" in a or "size" in a:              # a category's own columns (0 = as many as fit) and link size ("" = the page's)
        des = g.setdefault("design", {})
        if "cols" in a:
            c = int(a["cols"]) if str(a["cols"]).isdigit() else -1
            if not 0 <= c <= 6:
                raise Bad("Columns go from 1 to 6, or Auto")
            des["cols"] = c
            return f"{g['name']}: {c or 'as many'} columns"
        if a["size"] not in SIZES + ("",):
            raise Bad("No such size")
        des["size"] = a["size"]
        return f"{g['name']}: {dict(s='small', m='medium', l='large').get(a['size'], 'page size')} links"
    name = str(a.get("name") or "").strip()[:60]
    if not name:
        raise Bad("A category needs a name")
    old, g["name"] = g["name"], name
    return f"Renamed {old} to {name}"

def op_group_delete(doc, a):
    pg = page(doc, a.get("page"))
    g = group_of(pg, a.get("group"))
    pg["groups"].remove(g)
    for it in pg["items"]:
        if it["group"] == g["id"]:
            it["group"] = ""
    return f"Deleted the category {g['name']} (its links stay on the page, with no category)"

def op_group_move(doc, a):
    pg = page(doc, a.get("page"))
    g = group_of(pg, a.get("group"))
    rest = [x for x in pg["groups"] if x is not g]
    i = next((k for k, x in enumerate(rest) if x["id"] == a.get("before")), len(rest))
    rest.insert(i, g)
    pg["groups"] = rest
    return f"Moved the category {g['name']}"

COLS = 24            # the Categories page's block grid: 24 columns, 12 rows fill a screen, more run on below
SIZES = ("s", "m", "l")
SHAPES = ("fill", "even", "triangle", "custom")
SHADES = ("off", "pool", "vignette", "even", "band")   # darkening behind the page (the owner, 2026-11-21); missing = pool

def clean_place(p):
    """A category's block on the grid, {x, y, w, h} in cells, or None when it isn't one."""
    try:
        x, y, w, h = (int(p[k]) for k in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError):
        return None
    w = max(3, min(COLS, w)); h = max(0, min(60, h))         # rows are squares; h 0 = as tall as its links need
    return {"x": max(0, min(COLS - w, x)), "y": max(0, min(400, y)), "w": w, "h": h}

def op_group_place(doc, a):
    """Move or resize categories on the block grid: places {category id: {x, y, w, h}}; the page sends every block
    it moved (a move can push others down)."""
    pg = page(doc, a.get("page"))
    places = a.get("places") if isinstance(a.get("places"), dict) else {}
    done = []
    for gid, p in places.items():
        g, cp = group_of(pg, gid), clean_place(p)
        if not cp:
            raise Bad("That size or place doesn't fit the grid")
        g["place"] = cp
        done.append(g)
    if not done:
        raise Bad("Nothing to move")
    one = next((g for g in done if g["id"] == a.get("main")), done[0])
    what = a.get("what")
    if what == "tidy":
        return f"Tidied up {pg['name']}"
    if what == "even":
        return f"Arranged {pg['name']} evenly"
    return f"{'Resized' if what == 'resize' else 'Moved'} {one['name']}"

def op_page_move(doc, a):
    pg = page(doc, a.get("page"))
    opts = doc.setdefault("options", {})
    if opts.get("default_page") not in {p["id"] for p in doc["pages"]}:
        opts["default_page"] = doc["pages"][0]["id"]      # the default is the first page only until tabs move
    rest = [x for x in doc["pages"] if x is not pg]
    i = next((k for k, x in enumerate(rest) if x["id"] == a.get("before")), len(rest))
    rest.insert(i, pg)
    doc["pages"] = rest
    return f"Moved the page {pg['name']}"

def op_page_add(doc, a):
    name = str(a.get("name") or "").strip()[:40] or "New page"
    if len(doc["pages"]) >= 12:
        raise Bad("Twelve pages is the most Merry keeps")
    tpl = a.get("template") if a.get("template") in TEMPLATES else "grid"
    pg = new_page(unique(slug(name) or "page", {p["id"] for p in doc["pages"]}), name, tpl)
    pg["design"] = {"tiles": TEMPLATE_LOOK[tpl], "grid": 24, "unit": "sq"}
    start = a.get("start")
    if start == "copy":
        src = page(doc, a.get("from"))
        pg["design"] = {**(src.get("design") or {}), "grid": 24, "unit": "sq"}
        pg["groups"] = json.loads(json.dumps(src["groups"]))
        pg["items"] = json.loads(json.dumps(src["items"]))
    elif start == "all" and tpl != "directory":
        pg["items"] = [{"link": l["id"], "group": "", "design": {}, "place": {}}
                       for l in sorted(doc["library"], key=lambda l: l["name"].lower())]
    doc["pages"].append(pg)
    return f"Made the page {name}"

def op_page_update(doc, a):
    pg = page(doc, a.get("page"))
    if "name" in a:
        name = str(a.get("name") or "").strip()[:40]
        if not name:
            raise Bad("A page needs a name")
        old, pg["name"] = pg["name"], name
        return f"Renamed {old} to {name}"
    if "tiles" in a:
        if a["tiles"] not in LOOKS:
            raise Bad("No such look")
        pg.setdefault("design", {})["tiles"] = a["tiles"]
        return f"Changed the look of {pg['name']}"
    if "template" in a:
        if a["template"] not in TEMPLATES:
            raise Bad("No such template")
        pg["template"] = a["template"]
        return f"Made {pg['name']} a {a['template'].capitalize() if a['template'] != 'start' else 'Start'} page"
    if "shape" in a:                            # rows on a Grid or Start page (the owner, 2026-11-17: "more triangular")
        if a["shape"] not in SHAPES:
            raise Bad("No such row shape")
        des = pg.setdefault("design", {})
        des["shape"] = a["shape"]
        if a["shape"] == "custom":
            rows = a.get("rows")
            if not isinstance(rows, list) or not rows or len(rows) > 30 or not all(isinstance(r, int) and 1 <= r <= 40 for r in rows):
                raise Bad("Rows need 1 to 40 links each")
            des["rows"] = rows
            return f"Rows on {pg['name']}: {', '.join(map(str, rows))}"
        des.pop("rows", None)
        return f"Rows on {pg['name']}: {dict(fill='fill the width', even='even', triangle='a triangle')[a['shape']]}"
    if "size" in a:
        if a["size"] not in SIZES:
            raise Bad("No such size")
        pg.setdefault("design", {})["size"] = a["size"]
        return f"Links on {pg['name']} are now {dict(s='small', m='medium', l='large')[a['size']]}"
    if "shade" in a or "shade_k" in a:          # the scene shade behind this page and its strength
        des = pg.setdefault("design", {})
        if "shade" in a:
            if a["shade"] not in SHADES:
                raise Bad("No such shade")
            des["shade"] = a["shade"]
        if "shade_k" in a:
            try:
                des["shade_k"] = round(min(1.6, max(0.4, float(a["shade_k"]))), 2)
            except (TypeError, ValueError):
                raise Bad("Strength must be a number")
        return f"Shade on {pg['name']}: {des.get('shade', 'pool')}, {round(des.get('shade_k', 1) * 100)}%"
    if a.get("default"):
        doc.setdefault("options", {})["default_page"] = pg["id"]
        return f"/links now opens {pg['name']}"
    return f"Changed {pg['name']}"

def op_page_delete(doc, a):
    pg = page(doc, a.get("page"))
    if len(doc["pages"]) < 2:
        raise Bad("That's the only page. Make another one first.")
    doc["pages"].remove(pg)
    if (doc.get("options") or {}).get("default_page") == pg["id"]:
        doc["options"].pop("default_page")
    return f"Deleted the page {pg['name']} (its links stay in the link list)"

def op_import(doc, a):
    new = a.get("doc")
    if not isinstance(new, dict) or not isinstance(new.get("library", new.get("links")), list):
        raise Bad("That file isn't a Merry links export")
    if new.get("version", 1) < 2:
        new = migrate(new)
    lib, seen = [], set()
    for x in new["library"]:
        try:
            l = clean_link(x)
        except Bad:
            continue
        lid = slug(x.get("id") or l["name"]) or "link"
        base, n = lid, 2
        while lid in seen:
            lid, n = f"{base}-{n}", n + 1
        seen.add(lid)
        lib.append({"id": lid, **l})
    out = empty()
    out["library"] = lib
    out["pages"] = []
    for pg in (new.get("pages") or [new_page()])[:12]:
        if not isinstance(pg, dict):
            continue
        pid = unique(slug(str(pg.get("id") or pg.get("name") or "")) or "page", {p["id"] for p in out["pages"]})
        look = (pg.get("design") or {}).get("tiles")
        out["pages"].append({
            "id": pid, "name": str(pg.get("name") or "")[:40] or "Links", "design": {"tiles": look} if look in LOOKS else {},
            **({"template": pg["template"]} if pg.get("template") in TEMPLATES else {}),
            "groups": [{"id": slug(g.get("id")) or "group", "name": str(g.get("name", ""))[:60] or "Group",
                        "design": g.get("design") or {}, "place": g.get("place") or {}} for g in pg.get("groups", [])],
            "items": [{"link": it.get("link"), "group": it.get("group") or "", **({"hidden": True} if it.get("hidden") else {}),
                       "design": it.get("design") or {}, "place": it.get("place") or {}} for it in pg.get("items", [])]})
    if not out["pages"]:
        out["pages"] = [new_page()]
    tidy(out)
    for p, src in zip(out["pages"], [x for x in (new.get("pages") or []) if isinstance(x, dict)]):
        if (src.get("design") or {}).get("grid") == 24:
            p["design"]["grid"] = 24
            if (src.get("design") or {}).get("unit") in (12, "sq"):
                p["design"]["unit"] = src["design"]["unit"]
        if (src.get("design") or {}).get("size") in SIZES:
            p["design"]["size"] = src["design"]["size"]
    grid24(out)
    dp = (new.get("options") or {}).get("default_page")
    if dp in {p["id"] for p in out["pages"]}:
        out["options"]["default_page"] = dp
    doc.clear(); doc.update(out)
    return f"Imported {len(lib)} links"

SKY_MODES = ("live", "day", "golden", "night")

def op_sky(doc, a):
    """The sky behind every links page (the owner, 2026-11-21): live (follows the sun) or pinned, plus each mode's strength."""
    sky = doc.setdefault("options", {}).setdefault("sky", {})
    if "mode" in a:
        if a["mode"] not in SKY_MODES:
            raise Bad("No such sky")
        sky["mode"] = a["mode"]
    for k in ("golden", "night"):
        if k in a:
            try:
                sky[k] = round(min(1.5, max(0.0, float(a[k]))), 2)
            except (TypeError, ValueError):
                raise Bad("Strength must be a number")
    return f"Sky: {sky.get('mode', 'live')}, golden {round(sky.get('golden', 1) * 100)}%, night {round(sky.get('night', 1) * 100)}%"

OPS = {"add": op_add, "sky": op_sky, "update": op_update, "delete": op_delete, "import": op_import, "hide": op_hide, "move": op_move,
       "group_add": op_group_add, "group_update": op_group_update, "group_delete": op_group_delete, "group_move": op_group_move,
       "group_place": op_group_place,
       "page_add": op_page_add, "page_update": op_page_update, "page_delete": op_page_delete, "page_move": op_page_move}

def apply(a):
    """Run one POST /api/links request. Returns (doc, note)."""
    rev = a.get("rev")
    if a.get("op") == "undo":
        return undo(rev)
    if a.get("op") == "restore":
        return restore(rev, a.get("name"))
    fn = OPS.get(a.get("op"))
    if not fn:
        raise Bad("Unknown action")
    return change(rev, lambda doc: fn(doc, a))

# ---------- quick add: what a pasted address looks like ----------

ICON_LIBS = (("https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/{}.png", "Dashboard Icons"),   # public icon sets for
             ("https://cdn.jsdelivr.net/gh/selfhst/icons/png/{}.png", "selfh.st icons"))                 # self-hosted apps

def _get(url, limit, timeout=6, accept="*/*"):
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("not http")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.geturl(), r.read(limit + 1)

def _icon(url, label):
    try:
        _, raw = _get(url, 300 * 1024, timeout=5, accept="image/*")
    except Exception:  # noqa: BLE001 (a missing icon is normal)
        return None
    ext = sniff(raw) if len(raw) <= 300 * 1024 else ""
    if not ext or len(raw) < 60:
        return None
    mime = {"svg": "image/svg+xml", "jpg": "image/jpeg", "ico": "image/x-icon"}.get(ext, "image/" + ext)
    return {"label": label, "data": f"data:{mime};base64,{base64.b64encode(raw).decode()}"}

def _attr(tag, name):
    m = re.search(name + r"""\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""", tag, re.I)
    return html.unescape(next(g for g in m.groups()[1:] if g is not None)) if m else ""

def guess_name(title, site, host):
    if site:
        return site.strip()[:80]
    t = re.sub(r"\s+", " ", title or "").strip()
    if t:
        parts = [p.strip() for p in re.split(r"\s+[|·•—–-]\s+|\s*:\s+", t) if p.strip()]
        hostword = host.split(".")[0].lower()
        named = [p for p in parts if hostword and hostword in p.lower().replace(" ", "")]
        return (named[0] if named else min(parts, key=len) if len(parts) > 1 and len(parts[-1]) < 30 else parts[0])[:80]
    first = host.removeprefix("www.").split(".")[0]
    return first[:1].upper() + first[1:]

def lookup(url):
    """Name, description and icon candidates (as data: URIs, so the page can preview them and pick a colour)."""
    url = clean_url(url)
    host = urlparse(url).netloc.removeprefix("www.")
    title = site = desc = ""
    page_icons = []
    final = url
    try:
        final, raw = _get(url, 600 * 1024, accept="text/html,*/*")
        text = raw.decode("utf-8", "replace")
        m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
        title = html.unescape(m.group(1)) if m else ""
        for tag in re.findall(r"<meta\b[^>]*>", text, re.I):
            prop = (_attr(tag, "property") or _attr(tag, "name")).lower()
            if prop in ("og:site_name", "application-name", "apple-mobile-web-app-title") and not site:
                site = _attr(tag, "content")
            elif prop in ("description", "og:description") and not desc:
                desc = _attr(tag, "content")
        for tag in re.findall(r"<link\b[^>]*>", text, re.I):
            rel = _attr(tag, "rel").lower()
            if "icon" in rel and _attr(tag, "href"):
                size = max((int(s) for s in re.findall(r"(\d+)x\d+", _attr(tag, "sizes"))), default=0)
                page_icons.append((("apple" in rel) * 200 + size, urljoin(final, _attr(tag, "href"))))
    except Exception:  # noqa: BLE001 (logins, timeouts, LAN-only apps: fall back to the address)
        pass
    name = guess_name(title, site, host)
    keys = list(dict.fromkeys(k for k in (slug(name), slug(name).replace("-", ""), slug(host.split(".")[0])) if k))[:3]
    jobs = [(t.format(k), label) for k in keys for t, label in ICON_LIBS]
    jobs += [(u, "From the site") for _, u in sorted(page_icons, reverse=True)[:3]]
    jobs.append((urljoin(final, "/favicon.ico"), "Favicon"))
    with ThreadPoolExecutor(8) as ex:
        found = list(ex.map(lambda j: _icon(*j), jobs))
    icons, seen = [], set()
    for f in found:
        if f and f["data"] not in seen:
            seen.add(f["data"]); icons.append(f)
    return {"url": url, "name": name, "description": re.sub(r"\s+", " ", desc).strip()[:300], "icons": icons[:6]}
