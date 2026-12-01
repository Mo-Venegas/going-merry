"""Links (/links): every app as a tile, with search (P2a, 2026-11-16), edit mode to add, edit and remove links from the
page itself (P2b, 2026-11-17), and pages as tabs, each made from a template (Grid, Categories, Start page, Directory)
with its own look; links are Visible or Hidden per page, arranged by dragging, and one page is the default (P2c).

Data: data/links.json, version 2 (app/linkstore.py: the library of links, the pages that show some of them,
history and Undo). Settings: "links_page" in config/merry.json (search, search_name, tiles, new_tab, trim_host).
The page script is static/links.js; edit mode is static/links-edit.js, sent only to the LAN or Tailscale (REQ.trusted),
like the edit data. The look is static/links.css (deck tokens, so it follows the theme).
"""
import json, threading
from urllib.parse import urlparse
from app import linkstore
from app.linkstore import ICONDIR  # noqa: F401 (server.py imports it from here)
from app.core import cfg
from app.page import E, LOGO, page, static

REQ = threading.local()          # REQ.trusted: set per request by server.py (LAN or Tailscale)
STYLES = [("cards", "Cards", "plain cards with the icon, name and description"),
          ("tiles", "Tiles", "each app filled with its colour, like Heimdall"),
          ("ports", "Portholes", "round icons, like a phone's home screen"),
          ("index", "Index", "compact rows, like a newspaper index")]
TEMPLATES = [("grid", "Grid", "One grid of links, no sections. Like Homepage."),
             ("categories", "Categories", "Links in named sections you can add, rename and move."),
             ("start", "Start page", "A big search with your favourites under it. Good as a browser's new-tab page."),
             ("directory", "Directory", "Every link A to Z with descriptions. Nothing to arrange.")]
TNAME = {k: n for k, n, _ in TEMPLATES}

def settings():
    return {"search": "https://www.google.com/search?q=", "search_name": "Google", "tiles": "cards", "new_tab": True,
            "trim_host": "", **(cfg().get("links_page") or {})}

def trusted():
    return getattr(REQ, "trusted", False)

def visible(doc):
    """Library links this viewer may see: private ones only on the LAN or Tailscale."""
    ok = trusted()
    return {l["id"]: l for l in doc.get("library", []) if ok or not l.get("private")}

def look_of(pg, s):
    look = (pg.get("design") or {}).get("tiles")
    return look if look in linkstore.LOOKS else s["tiles"]

def on_page(pg, lib, empty_groups=False):
    """(visible links with no category, [(category, [links])]) in page order. Empty categories are left out unless
    empty_groups (edit mode shows them, so links can be put in)."""
    on = [(it["group"], lib[it["link"]]) for it in pg["items"] if it["link"] in lib and not it.get("hidden")]
    groups = [(g, [l for gid, l in on if gid == g["id"]]) for g in pg["groups"]]
    return [l for gid, l in on if not gid], [(g, items) for g, items in groups if items or empty_groups]

def shown_on(pg, lib):
    """Every link visible on a page, in its order (a Directory: every link not hidden there, A to Z)."""
    if linkstore.template_of(pg) == "directory":
        hid = {it["link"] for it in pg["items"] if it.get("hidden")}
        return sorted((l for l in lib.values() if l["id"] not in hid), key=lambda l: l["name"].lower())
    flat, groups = on_page(pg, lib)
    if linkstore.template_of(pg) == "categories":
        return flat + [l for _, items in groups for l in items]
    return [lib[it["link"]] for it in pg["items"] if it["link"] in lib and not it.get("hidden")]

def default_page(doc):
    dp = (doc.get("options") or {}).get("default_page")
    return dp if any(p["id"] == dp for p in doc["pages"]) else doc["pages"][0]["id"]

def short_host(url, trim):
    h = urlparse(url).netloc.removeprefix("www.")
    return h.removesuffix(trim) if trim and h.endswith(trim) and h != trim.lstrip(".") else h

def icon_html(l, cls):
    if l.get("icon"):
        sc = f' style="--is:{l["scale"]}"' if l.get("scale") else ""
        return f'<span class={cls}{sc}><img src="/icons/{E(l["icon"])}" alt="" loading=lazy></span>'
    return f'<span class="{cls} letter">{E(l["name"][:1].upper())}</span>'

def tile(l, s, off=False):
    """One link. In edit mode (trusted viewers) it carries a Hide button, or Show in the Hidden tray."""
    tags = " ".join(l.get("tags", []))
    tgt = " target=_blank rel=noopener" if s["new_tab"] else ""
    tip = f' title="{E(l["description"])}"' if l.get("description") else ""
    return (f'<a class=lk href="{E(l["url"])}"{tgt}{tip} style="--c:{E(l.get("color") or "#1d2b38")}" '
            f'data-id="{E(l["id"])}" data-name="{E(l["name"])}" data-tags="{E(tags)}" data-host="{E(urlparse(l["url"]).netloc)}"'
            f'{" data-off" if off else ""}>'
            f'{icon_html(l, "lk-ic")}<span class=lk-tx><b>{E(l["name"])}</b>'
            f'<small{(" data-tag=" + chr(34) + E(l["tags"][0]) + chr(34)) if l.get("tags") else ""}>{E(short_host(l["url"], s["trim_host"]))}</small>'
            + (f'<span class=lk-d>{E(l["description"])}</span>' if l.get("description") else "") + '</span>'
            + (f'<span class=lk-tags>{"".join(f"<i>{E(t)}</i>" for t in l["tags"])}</span>' if l.get("tags") else "")
            + ((f'<span class=lk-act role=button data-show title="Show {E(l["name"])} on this page">Show</span>' if off else
                f'<span class=lk-act role=button data-hide title="Hide {E(l["name"])} on this page">Hide</span>') if trusted() else "")
            + "</a>")

def all_list(doc, lib, s):
    """The "All links" list (the header button): every link this viewer may see, A to Z, Index-style with descriptions."""
    tgt = " target=_blank rel=noopener" if s["new_tab"] else ""
    where = {}
    for pg in doc["pages"]:
        names = {g["id"]: g["name"] for g in pg["groups"]}
        for it in pg["items"]:
            if it.get("hidden"):
                continue
            if it["link"] not in where or not where[it["link"]]:
                where[it["link"]] = names.get(it["group"], "")
    rows = "".join(
        f'<a class=lka href="{E(l["url"])}"{tgt} style="--c:{E(l.get("color") or "#1d2b38")}" data-name="{E(l["name"])}" '
        f'data-q="{E((l["name"] + " " + l.get("description", "") + " " + " ".join(l.get("tags", [])) + " " + urlparse(l["url"]).netloc).lower())}">'
        f'{icon_html(l, "lk-ic")}<span class=lka-tx><b>{E(l["name"])}</b>'
        f'<small>{E(l.get("description") or short_host(l["url"], s["trim_host"]))}</small></span>'
        f'<span class=lka-where>{E(where.get(l["id"], "not on a page"))}</span></a>'
        for l in sorted(lib.values(), key=lambda l: l["name"].lower()))
    return (f'<dialog id=lkall class=lk-dlg aria-labelledby=lkall-h><header><h2 id=lkall-h>All Links</h2><span class=meta>{len(lib)}</span>'
            f'<input type=search class=lk-dlg-q placeholder="Filter" aria-label="Filter all links" autocomplete=off>'
            f'<button class=ib data-close aria-label="Close">×</button></header><div class="lk-dlg-body lka-list">{rows}</div></dialog>')

def blocks(pg, counts):
    """Where each category sits on the Categories page's block grid: {id: {x, y, w, h}} in cells of a 24-column
    grid (12 rows fill a screen). Saved places are kept; a page with none gets bands that fill the width (2 or 3 a
    row, wider for more links, 12 rows in all); a new category goes in the first free spot, 8 wide and 4 high."""
    out = {}
    for g in pg["groups"]:
        p = linkstore.clean_place(g.get("place") or {})
        if p:
            out[g["id"]] = p
    rest = [g for g in pg["groups"] if g["id"] not in out]
    if rest and not out:
        n = len(rest)
        per = 1 if n == 1 else 2 if n in (2, 4) else 3
        bands = [rest[i:i + per] for i in range(0, n, per)]
        h = 0                                    # 0: as tall as the links need (the page works it out)
        for bi, band in enumerate(bands):
            weights = [max(2, counts.get(g["id"], 0)) for g in band]
            ws = [max(6, round(24 * w / sum(weights))) for w in weights]
            ws[-1] = 24 - sum(ws[:-1])
            x = 0
            for g, w in zip(band, ws):
                out[g["id"]] = {"x": x, "y": bi * h, "w": w, "h": h}
                x += w
        return out
    for g in rest:
        w, h = 8, 3
        y = 0
        while g["id"] not in out:
            for x in range(0, 25 - w):
                box = {"x": x, "y": y, "w": w, "h": h}
                if not any(b["x"] < x + w and x < b["x"] + b["w"] and b["y"] < y + h and y < b["y"] + b["h"] for b in out.values()):
                    out[g["id"]] = box
                    break
            y += 1
    return out

def grid(links, s):
    return f'<div class=lk-flat><div class=lk-grid>{"".join(tile(l, s) for l in links)}</div></div>' if links else ""

def render_page(pg, lib, s, shown):
    """One page, by its template. Grid: one open grid. Categories: links with no category as an open grid, then the
    categories as sections (empty ones only in edit mode, with "＋ Category" after them). Start page: a big search
    with the links under it. Directory: every link not hidden there, A to Z, under letters. Every page ends with the
    Hidden tray: the links hidden on it, shown in edit mode with Show buttons. Search finds them there too."""
    tpl, ed = linkstore.template_of(pg), trusted()
    vis = shown_on(pg, lib)
    if tpl == "categories":
        flat, groups = on_page(pg, lib, empty_groups=ed)
        out = grid(flat, s)
        tools = ('<span class=lk-gtools><button type=button class=ib data-gmove=-1 title="Move earlier" aria-label="Move earlier">‹</button>'
                 '<button type=button class=ib data-gmove=1 title="Move later" aria-label="Move later">›</button>'
                 '<button type=button class=ib data-gopts title="Columns and link size for this category" aria-label="Category options">⚙</button>'
                 '<button type=button class=ib data-gdel title="Delete this category (its links stay on the page)" aria-label="Delete category">×</button></span>') if ed else ""
        place = blocks(pg, {g["id"]: len(items) for g, items in on_page(pg, lib, empty_groups=True)[1]})
        shown_ids = {g["id"] for g, _ in groups}
        rows = max([1] + [p["y"] + p["h"] for gid, p in place.items() if gid in shown_ids])
        cells = "".join(
            f'<section class="panel lk-group{"" if items else " is-empty"}" data-group="{E(g["id"])}" '
            f'data-x={place[g["id"]]["x"]} data-y={place[g["id"]]["y"]} data-w={place[g["id"]]["w"]} data-h={place[g["id"]]["h"]} '
            f'data-cols={(g.get("design") or {}).get("cols") or 0} data-size="{E((g.get("design") or {}).get("size") or "")}" '
            f'style="grid-column:{place[g["id"]]["x"] + 1} / span {place[g["id"]]["w"]};grid-row:{place[g["id"]]["y"] + 1} / span {place[g["id"]]["h"]};'
            f'order:{place[g["id"]]["y"] * 24 + place[g["id"]]["x"]}"><header>'
            f'<h2>{E(g["name"])}</h2><span class=meta>{len(items)} link{"" if len(items) == 1 else "s"}</span>{tools}</header>'
            f'<div class=body><div class=lk-grid>{"".join(tile(l, s) for l in items)}</div>'
            + ('' if items else '<p class=lk-gempty>Empty. Drag links here, or pick this category in a link\'s editor.</p>') + '</div>'
            + ('<span class=lk-rs data-ax=e title="Drag to make it wider or narrower" aria-hidden=true></span>'
               '<span class=lk-rs data-ax=s title="Drag to make it taller or shorter (never below what its links need)" aria-hidden=true></span>'
               '<span class=lk-rs data-ax=se title="Drag to resize" aria-hidden=true></span>' if ed else '') + '</section>'
            for g, items in groups)
        out += f'<div class=lk-blocks data-rows={rows} data-cols=24 style="--rows:{rows}">{cells}</div>' if cells else ""
        sections = '<button type=button class=lk-addcat data-addcat>＋ Category</button>' if ed else ""
    elif tpl == "directory":
        letters = {}
        for l in vis:
            k = l["name"][:1].upper()
            letters.setdefault(k if k.isalpha() else "#", []).append(l)
        out = '<div class=lk-dir>' + "".join(
            f'<section class=lk-letter><h3>{E(k)}</h3><div class=lk-grid>{"".join(tile(l, s) for l in ls)}</div></section>'
            for k, ls in letters.items()) + '</div>' if vis else ""
        sections = ""
    elif tpl == "start":
        out = (f'<div class=lk-start><label class=lk-bigsearch><span aria-hidden=true>⌕</span><input class=lk-bigq type=search autocomplete=off '
               f'spellcheck=false placeholder="Search your links, or ? for {E(s["search_name"])}" aria-label="Find an app or search the web"></label>'
               f'{grid(vis, s)}</div>')
        sections = ""
    else:
        out, sections = grid(vis, s), ""
    ids = {l["id"] for l in vis}
    off = sorted((l for l in lib.values() if l["id"] not in ids), key=lambda l: l["name"].lower())
    if off:
        tray = ('<span class=lk-trayact><button type=button class="btn sm" data-pick>Select…</button>'
                '<button type=button class="btn sm" data-showall>Show All</button>'
                '<button type=button class="btn sm primary" data-showpicked hidden>Show Selected</button>'
                '<button type=button class="btn sm" data-pickcancel hidden>Cancel</button></span>') if ed else ""
        sections += (f'<section class="panel lk-group lk-offgroup" data-group=""><header><h2>Hidden on This Page</h2>'
                     f'<span class=meta>{len(off)} link{"" if len(off) == 1 else "s"}</span>{tray}</header><div class=body><div class=lk-grid>{"".join(tile(l, s, off=True) for l in off)}</div></div></section>')
    if sections:
        out += f'<div class=lk-groups>{sections}</div>'
    if not vis and tpl != "start":
        out = ('<p class=lk-empty>Nothing showing on this page yet.'
               + ('<span class=lk-noedit> Press Edit, then show links from the Hidden list, or paste a link to add one.</span>'
                  '<span class=lk-ined> Show links from the Hidden list below (Show All, or Select… to pick some), or paste a link to add one.</span>' if ed else "") + "</p>") + out
    size = (pg.get("design") or {}).get("size")
    shape = (pg.get("design") or {}).get("shape") or "fill"
    rows = ",".join(str(r) for r in (pg.get("design") or {}).get("rows") or [])
    shade, shk = shade_of(pg)
    return (f'<div class=lk-pg data-shade={shade} data-shadek={shk} id="pg-{E(pg["id"])}" role=tabpanel data-page="{E(pg["id"])}" data-tpl={tpl} data-tiles="{look_of(pg, s)}" '
            f'data-size={size if size in linkstore.SIZES else "m"} data-shape={shape if shape in linkstore.SHAPES else "fill"} data-rows="{rows}"'
            f'{"" if shown else " hidden"}>{out}</div>')

def render_main(doc, s):
    """The part of the page that changes when links change: the page tabs, every page (one shown at a time; links.js
    switches; the default page first), and the All list. Edit mode swaps it in place."""
    lib = visible(doc)
    pages, dp = doc["pages"], default_page(doc)
    tabs = "".join(
        f'<button class=lk-tab role=tab data-page="{E(pg["id"])}" aria-controls="pg-{E(pg["id"])}" aria-selected={"true" if pg["id"] == dp else "false"}'
        f'{" data-default" if pg["id"] == dp else ""}>{E(pg["name"])}</button>' for pg in pages)
    if trusted():
        tabs += '<button class="lk-tab lk-newpage" data-newpage title="Make a new page" aria-haspopup=true>＋ Page</button>'
    return (f'<div class=lk-tabs role=tablist aria-label="Pages" data-n={len(pages)} data-default="{E(dp)}">{tabs}</div>'
            + "".join(render_page(pg, lib, s, pg["id"] == dp) for pg in pages) + all_list(doc, lib, s))

def edit_data(doc):
    """What edit mode needs (LAN or Tailscale only): the library, each page's template, look, categories and items."""
    s = settings()
    dp = default_page(doc)
    return {"rev": doc.get("rev", 0), "library": doc.get("library", []), "sky": sky_of(doc),
            "pages": [{"id": pg["id"], "name": pg["name"], "tiles": look_of(pg, s), "template": linkstore.template_of(pg),
                       "size": (pg.get("design") or {}).get("size") or "m",
                       "shape": (pg.get("design") or {}).get("shape") or "fill",
                       "shade": shade_of(pg)[0], "shade_k": shade_of(pg)[1],
                       "default": pg["id"] == dp,
                       "groups": [{"id": g["id"], "name": g["name"]} for g in pg["groups"]],
                       "items": [{"link": it["link"], "group": it["group"], **({"hidden": True} if it.get("hidden") else {})}
                                 for it in pg["items"]]} for pg in doc["pages"]],
            "looks": [[k, n, d] for k, n, d in STYLES], "templates": [[k, n, d] for k, n, d in TEMPLATES],
            "undo": len(linkstore.history())}

def json_script(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")

EDITOR = """<dialog id=lked class="lk-dlg lk-ed" aria-labelledby=lked-h><form method=dialog>
<header><h2 id=lked-h>Add a Link</h2><span class=meta></span><button type=button class=ib data-close aria-label="Close">×</button></header>
<div class=lk-dlg-body>
 <div class=ed-addr>
  <label class=ed-url><span>Address</span><input name=url type=text inputmode=url autocomplete=off spellcheck=false placeholder="Paste a link: https://…" required></label>
  <p class=ed-status aria-live=polite></p>
 </div>
 <div class=ed-cols>
  <section class=ed-sec><h3>Details</h3>
   <label><span>Name</span><input name=name autocomplete=off maxlength=80 required></label>
   <div><span class=ed-lab><label for=lkdesc>Description</label> <small>optional; shown in All Links and on hover</small><button type=button class=ed-use hidden>Use the Site's</button></span><textarea id=lkdesc name=description rows=3 maxlength=300></textarea></div>
   <label><span>Tags <small>extra words search can find, comma-separated</small></span><input name=tags autocomplete=off list=lktags></label><datalist id=lktags></datalist>
  </section>
  <section class=ed-sec><h3>Look</h3>
   <div class=ed-prev aria-hidden=true><span class=lk-ic></span><span class=lk-tx><b></b><small></small></span></div>
   <fieldset class=ed-icons><legend>Icon <small>pick one, or paste or drop an image</small></legend><div class=ed-cands></div>
    <label class="ed-cand ed-up"><span class=ed-ci>＋</span><small>Upload</small><input type=file accept="image/*" hidden></label></fieldset>
   <div class=ed-row>
    <label class=ed-color><span>Colour</span><input name=color type=color value="#1d2b38"></label>
    <div class=ed-swatches aria-label="Suggested colours"></div>
   </div>
   <label class=ed-scale><span>Icon Size</span><input type=range name=scale min=0.6 max=1.6 step=0.05 value=1><output>100%</output></label>

  </section>
 </div>
 <section class=ed-sec><h3>Where It Shows <small>tick a page to make it Visible there; untick to Hide it</small></h3>
  <div class=ed-places role=group aria-label="Pages"></div>
  <div class=ed-checks>
   <label><input type=checkbox name=pinned> Pinned <small>in the Launch ▾ menu on Today</small></label>
   <label><input type=checkbox name=private> Private <small>only at home or on Tailscale</small></label>
  </div>
 </section>
</div>
<footer><button type=button class="btn ed-del">Delete</button><span class=spacer></span><button type=button class=btn data-close>Cancel</button><button class="btn primary" value=save>Save</button></footer>
</form></dialog>"""

LIBRARY = """<dialog id=lklib class="lk-dlg lk-lib" aria-labelledby=lklib-h>
<header><h2 id=lklib-h>Link List</h2><span class=meta></span><button class="btn sm primary" data-add>＋ Add Link</button><button class=ib data-close aria-label="Close">×</button></header>
<div class=lib-tools><input type=search class=lk-dlg-q placeholder="Filter by name, address or tag" aria-label="Filter links" autocomplete=off>
<div class=lib-chips role=group aria-label="Show"><button class=on data-f="">Every Link</button><button data-f=on>Visible Somewhere</button><button data-f=off>Hidden Everywhere</button><button data-f=private>Private</button><button data-f=pinned>Pinned</button></div></div>
<div class=lk-dlg-body><table class=lib-t><thead></thead><tbody></tbody></table></div>
</dialog>"""

# Page settings: a dropdown under its button in the edit bar (the owner, 2026-11-17: "a dropdown instead of a popup over the
# whole page"; then "that section should work as a settings for the page… the list of categories with edit buttons").
# links-edit.js fills it for the page on screen.
MENU = """<div id=lkmenu class=lk-menu hidden>
<section><h3>This Page</h3>
 <label class=mn-row><span>Name</span><input name=pagename maxlength=40 autocomplete=off></label>
 <div class=mn-row><span>Template</span><div class="mn-looks mn-tpls" role=group aria-label="Template of this page"></div></div>
 <div class=mn-row><span>Look</span><div class="mn-looks mn-lks" role=group aria-label="Look of this page"></div></div>
 <div class="mn-row mn-sizes-row"><span>Size</span><div class="mn-looks mn-sizes" role=group aria-label="Size of the links in categories"></div></div>
 <div class=mn-row><span>Shade</span><div class="mn-looks mn-shades" role=group aria-label="Darkening behind this page"></div></div>
 <label class="mn-row mn-shadek-row"><span>Strength</span><input type=range name=shadek min=40 max=160 step=5><output class=mn-shadev></output></label>
 <div class="mn-row mn-shape-row"><span>Rows</span><div class="mn-looks mn-shapes" role=group aria-label="How the links fill the rows"></div></div>
 <ol class=mn-rowlist></ol>
 <label class=mn-check><input type=checkbox name=isdefault> Open this page at /links <small>★ on its tab</small></label>
</section>
<section class=mn-sky><h3>Sky <small>every page</small></h3>
 <div class=mn-row><span>Time</span><div class="mn-looks mn-skymodes" role=group aria-label="Sky"></div></div>
 <label class="mn-row mn-range"><span>Golden</span><input type=range name=skygolden min=0 max=150 step=5><output></output></label>
 <label class="mn-row mn-range"><span>Night</span><input type=range name=skynight min=0 max=150 step=5><output></output></label>
 <label class="mn-row mn-range mn-skyprev"><span>Preview</span><input type=range name=skyprev min=0 max=1439 step=5><output></output></label>
 <small class=mn-skynote>Live follows the sun where you are. Preview scrubs through today without saving.</small>
</section>
<section class=mn-cats><h3>Categories <small>also editable on the page: click a name to rename it</small></h3>
 <div class=opt-row><button type=button class="btn sm" data-tidy=up title="Move every category up as far as it goes, closing the gaps">Tidy Up</button><button type=button class="btn sm" data-tidy=even title="Rows that fill the width, each category as wide as its share of the links">Arrange Evenly</button></div>
 <ol class=mn-catlist></ol>
 <form class=mn-addcat><input name=newcat maxlength=60 autocomplete=off placeholder="New category" aria-label="New category name"><button class="btn sm">Add</button></form>
</section>
<section><h3>Page</h3>
 <div class=opt-row><button type=button class="btn sm" data-pmove=-1>‹ Move Tab Left</button><button type=button class="btn sm" data-pmove=1>Move Tab Right ›</button></div>
 <button type=button class="btn sm mn-del">Delete This Page</button>
</section>
<section><h3>Every Link and Page</h3>
 <div class=opt-row><a class="btn sm" href="/api/links/export" download>Export</a><label class="btn sm">Import…<input type=file accept=".json,application/json" hidden></label></div>
 <small>Import replaces every link and page. Undo brings them back.</small>
</section>
</div>"""

# "＋ Page": name, template, what it starts with. Opens above the tab strip.
NEWPAGE = """<div id=lknew class="lk-menu lk-newmenu" hidden role=dialog aria-labelledby=lknew-h>
<h3 id=lknew-h>New Page</h3>
<label class=mn-row><span>Name</span><input name=npname maxlength=40 autocomplete=off placeholder="New page"></label>
<div class=np-tpls role=radiogroup aria-label=Template></div>
<label class="mn-row np-start"><span>Start With</span><select name=npstart><option value=all>Every link</option><option value=empty>Nothing yet</option><option value=copy>A copy of the page on screen</option></select></label>
<div class=np-foot><button type=button class=btn data-npcancel>Cancel</button><button type=button class="btn primary" data-npmake>Make Page</button></div>
</div>"""

def render_links():
    s = settings()
    doc = linkstore.load()
    ok = trusted()
    from app.panels.links import planner_btn      # here, not at the top: app/panels/links.py imports this module
    edit_btn = '<button class=btn id=lkedit aria-pressed=false title="Add, edit and remove links (E)">Edit</button>' if ok else ""
    top = (f'<div class="topbar lk-top"><a class=brand href="/" title="Back to Today">{LOGO}<span>Going Merry</span></a>'
           f'<div class="lk-title hd-title">Links</div>'
           f'<label class="lk-search hd-search"><span aria-hidden=true>⌕</span><input id=lq type=search autocomplete=off spellcheck=false autofocus '
           f'placeholder="Type to find an app · Enter opens it · ? searches {E(s["search_name"])}" aria-label="Find an app or search the web"></label>'
           f'{header_stat()}<div class=spacer></div><button class=btn id=lkallbtn title="Every link, A to Z, with descriptions">All<span> Links</span></button>'
           f'{planner_btn()}{edit_btn}<a class="btn lk-today" href="/" title="Back to Today">Today</a></div>')
    bar = ('<div class=lk-bar id=lkbar hidden><b>Editing</b><span class=hint>Drag links to arrange them (on touch: press and hold). '
           'Click one to edit it. Paste a link to add it.</span>'
           '<span class=spacer></span><button class="btn primary" data-add>＋ Add Link</button><button class=btn data-lib>Link List</button>'
           '<button class=btn data-undo title="Undo the last change (Ctrl+Z)">Undo</button>'
           f'<span class=lk-menuwrap><button class=btn data-opts aria-expanded=false aria-controls=lkmenu>Page Settings ▾</button>{MENU}</span>'
           '<button class=btn data-done>Done</button></div>') if ok else ""
    web = (f'<a id=lkweb class=lk-web hidden data-url="{E(s["search"])}"'
           f'{" target=_blank rel=noopener" if s["new_tab"] else ""}>Search {E(s["search_name"])} for “<b></b>”<span class=kbd>Shift ↵</span></a>')
    addurl = '<button id=lkaddurl class=lk-web hidden>＋ Add <b></b> to your links</button>' if ok else ""
    empty = '<p class=lk-none hidden>No app matches. Enter searches the web.</p>'
    edit = (f'{EDITOR}{LIBRARY}{NEWPAGE}<div id=lklive class=sr-only aria-live=assertive></div><script type=application/json id=lkdoc>{json_script(edit_data(doc))}</script>'
            f'<script>{static("links-edit.js")}</script>') if ok else ""
    body = (f'{top}{bar}<main class="page lk-page"><div class=lk-finds>{web}{addurl}</div>{empty}'
            f'<div id=lkmain>{render_main(doc, s)}</div></main><script>{static("links.js")}</script>{edit}')
    return page("Links · Going Merry", sky_block(doc) + body, css=static("links.css") + static("sky.css"))

def pinned():
    """Groups of pinned links for the Launch ▾ menu, or None when there are no links yet. Each pinned link goes under
    the first group it sits in on any page; pinned links in no group come last, under "More"."""
    doc = linkstore.load()
    if not doc.get("library"):
        return None
    lib = {k: l for k, l in visible(doc).items() if l.get("pinned")}
    out, placed = [], set()
    for pg in doc["pages"]:          # categories (on_page skips links hidden there)
        for g, items in on_page(pg, lib)[1]:
            items = [l for l in items if l["id"] not in placed]
            placed |= {l["id"] for l in items}
            if items:
                out.append((g["name"], items))
    rest = sorted((l for l in lib.values() if l["id"] not in placed), key=lambda l: l["name"].lower())
    return out + ([("More", rest)] if rest else [])


def header_stat():
    """The same server stats as Today's header (the owner, 2026-11-20: on both pages, after the search)."""
    try:
        from app.core import feature, load_state
        if not feature("server"):
            return ""
        from app.panels.server import p_stat
        from app.sources.digest import latest_digest
        return p_stat(latest_digest(), load_state())
    except Exception:
        return ""


def shade_of(pg):
    """The scene shade behind a page: (kind, strength). Missing means pool at 100% (the owner, 2026-11-21: "I do like A")."""
    d = pg.get("design") or {}
    k = d.get("shade") if d.get("shade") in linkstore.SHADES else "pool"
    try:
        st = round(min(1.6, max(0.4, float(d.get("shade_k", 1)))), 2)
    except (TypeError, ValueError):
        st = 1.0
    return k, st


def sky_of(doc):
    """The saved sky: mode (live, day, golden, night) and the strengths of golden hour and night (0 to 1.5)."""
    sk = (doc.get("options") or {}).get("sky") or {}
    return {"mode": sk.get("mode") if sk.get("mode") in linkstore.SKY_MODES else "live",
            "golden": float(sk.get("golden", 1)), "night": float(sk.get("night", 1))}

def sky_cfg(doc):
    """What links-sky.js needs: the saved sky plus where the sun is computed for (rounded; the city is public on Today)."""
    loc = (cfg().get("location") or {})
    return {**sky_of(doc), "lat": round(float(loc.get("lat", 26.27)), 2), "lon": round(float(loc.get("lon", -80.27)), 2)}


def sky_block(doc=None):
    """The sky's config and script, placed first in <body> so the layers exist before anything paints (no flash of the
    day look on refresh). Today uses it too, so both pages show the same sky."""
    try:
        doc = doc or linkstore.load()
    except Exception:
        doc = {}
    return f'<script type=application/json id=lksky>{json_script(sky_cfg(doc))}</script><script>{static("links-sky.js")}</script>'
