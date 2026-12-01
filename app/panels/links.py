"""Header links: Planner and the Launch menu."""
from app.core import cfg
from app.page import E
from app.links import pinned

def planner_btn():
    """Planner: the owner's Project Map artifact on claude.ai (2026-11-14). Linked, not copied: other chats keep it up to date,
    and claude.ai pages can't be framed inside another site."""
    pl = cfg().get("planner") or {}
    if not pl.get("url"):
        return ""
    return (f'<a class=btn id=plannerbtn href="{E(pl["url"])}" target=_blank rel=noopener '
            f'title="Project Map: everything in flight, with briefs and kickoffs. Opens on claude.ai (P)">{E(pl.get("name", "Planner"))} ↗</a>')

def launch_menu():
    """Launch ▾ (the owner, 2026-11-11: the plain list was "really basic and boring and doesn't really fit with Server"):
    Homepage (Heimdall) first, then his apps in groups with Heimdall's own icons and tile colours."""
    lc = cfg().get("launch")
    if not lc:
        return "".join(f'<a href="{E(l["url"])}" target=_blank rel=noopener>{E(l["name"])}</a>' for l in cfg().get("links", []))
    chip = lambda a, cls="li": (f'<span class={cls} style="--ic:{E(a.get("color", "#1d2b38"))}">'
                                f'<img src="{E(a.get("icon_url") or "/appicon/" + a["icon"])}" alt="" loading=lazy></span>')
    h = lc.get("home")   # removed 2026-11-20: the owner is phasing Heimdall out now that /links is his homepage
    out = [] if not h else [f'<a class=lhome href="{E(h["url"])}" target=_blank rel=noopener>{chip(h)}<span><b>{E(h["name"])}</b>'
           f'<small>{E(h.get("sub", ""))}</small></span><span class=arr aria-hidden=true>↗</span></a>']
    pins = pinned()      # since P2a (2026-11-16): the links pinned in data/links.json; the config's groups are the fallback
    groups = ([(g, [{**a, "icon_url": "/icons/" + a["icon"] if a.get("icon") else ""} for a in items]) for g, items in pins]
              if pins is not None else [(g["name"], g["apps"]) for g in lc["groups"]])
    for name, items in groups:
        apps = "".join(f'<a class=lapp href="{E(a["url"])}" target=_blank rel=noopener title="{E(a["url"])}">{chip(a)}<span>{E(a["name"])}</span></a>'
                       for a in items)
        out.append(f'<div class=lgroup><h6>{E(name)}</h6><div class=lgrid>{apps}</div></div>')
    return "".join(out)
