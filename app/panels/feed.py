"""Feed: News and Fun columns from the cached sources, and its full view."""
import html, itertools, re, time
import email.utils
from datetime import datetime, timezone
from urllib.parse import urlparse
from app.core import CACHE, ago, cfg
from app.page import E, panel, xwrap
from app.extras.pokemon import mons
from app.sources.feeds import src_key

def x_feed():
    conf = cfg()["feed"]
    out = ['<div class=xfeed>']
    seen = set()   # a story shows once, in its first category (The Verge sits in both Tech and AI)
    for mode, groups in conf.items():
        out.append(f'<h2 class=xmode>{mode.capitalize()}</h2>')
        for g in groups:
            items = []
            for s in g["sources"]:
                items += [dict(x, spoil=s.get("spoilers", False)) for x in ((CACHE.get("feed:" + src_key(s)) or {}).get("v") or [])[:25]]
            items = [i for i in items if i["link"] not in seen and not seen.add(i["link"])]
            if not items:
                continue
            if not any(i["src"] == "HN" for i in items):
                items.sort(key=lambda i: -when_ts(i["when"]))
            cards = []
            for i in items[:12]:
                img = f'<img src="{E(i["thumb"])}" alt="" loading=lazy referrerpolicy=no-referrer onerror="this.remove()">' if i.get("thumb") and not i.get("spoil") else ""
                extra = f'{i["points"]} points · {i["comments"]} comments · {E(i.get("domain", ""))}' if i["src"] == "HN" else E(i["src"])
                desc = f'<p>{E(i.get("desc", ""))}</p>' if i.get("desc") and not i.get("spoil") else ""
                cards.append(f'<a class="xc{" spoil" if i.get("spoil") else ""}" href="{E(i["link"])}" target=_blank rel=noopener style="--gc:{g.get("color", "#8fb8cf")}">'
                             f'{img}<div><b>{E(i["title"])}</b>{desc}<small>{extra} · {ago(i["when"])}</small></div></a>')
            out.append(f'<section class=xgroup style="--gc:{g.get("color", "#8fb8cf")}"><h3>{E(g["name"])}</h3><div class=xcards>{"".join(cards)}</div></section>')
    out.append('</div>')
    return xwrap("Feed, the Full Edition", "xl", "".join(out), "every category, more stories, with summaries where the source gives one")

def when_ts(w):
    try:
        dt = datetime.fromisoformat(w) if "T" in w[:20] else email.utils.parsedate_to_datetime(w)
        return dt.timestamp() if dt.tzinfo else dt.replace(tzinfo=timezone.utc).timestamp()
    except (ValueError, TypeError, IndexError):
        return 0

def feed_card(i, mode, g):
    col = g.get("color", "#38b8c7")
    spoil = " spoil" if i.get("spoil") else ""
    if i["src"] == "HN":
        ph = f'<div class="ph pts{" hot" if i["points"] >= 300 else ""}">{i["points"]}<small>points</small></div>'
        meta = f'<span>{E(i["domain"])}</span><span>{i["comments"]} comments</span>'
    else:
        ms = mons(i["title"]) if g.get("sprites") else []
        if ms:
            ph = "<div class='ph spr'>" + "".join(f'<img src="https://play.pokemonshowdown.com/sprites/gen5/{m}.png" alt="{m}" loading=lazy onerror="this.remove()">' for m in ms) + "</div>"
        elif i.get("thumb"):
            ph = f'<div class=ph><img src="{E(i["thumb"])}" alt="" loading=lazy referrerpolicy=no-referrer onerror="this.parentNode.classList.add(\'blank\');this.remove()"></div>'
        else:
            dom = urlparse(i.get("link", "")).netloc
            ico = (f'<img class=fav src="https://www.google.com/s2/favicons?domain={E(dom)}&sz=64" alt="" loading=lazy '
                   f'onerror="this.remove()">') if dom and "reddit.com" not in dom else ""
            ph = f'<div class="ph blank">{ico or "<span>" + E(i["src"].replace("r/", "")[:2]) + "</span>"}</div>'
        meta = f'<span>{E(i["src"])}</span>'
    return (f'<a class="fc{spoil}" data-m="{mode}" data-g="{E(g["name"])}" href="{E(i["link"])}" target=_blank rel=noopener style="--gc:{col}">'
            f'{ph}<div class=tx><div class=tt>{E(i["title"])}</div><div class=mt><span class=gt>{E(g["name"])}</span>{meta}'
            f'<span>{ago(i["when"])}</span>{"<span class=sp>spoilers</span>" if spoil else ""}</div></div></a>')

def p_feed(now):
    """Two columns, News and Fun, each with its own category chips. The header switches News / Both / Fun,
    and in Both a ⇄ button swaps the sides. Nothing here changes on its own (see live() in the page script)."""
    conf = cfg()["feed"]
    cols, oldest, errs = [], time.time(), []
    for mode, groups in conf.items():
        per = []
        for g in groups:
            lists = []
            for s in g["sources"]:
                ent = CACHE.get("feed:" + src_key(s)) or {}
                if ent.get("t"):
                    oldest = min(oldest, ent["t"])
                if ent.get("err") and not ent.get("v"):
                    errs.append(f'{g["name"]}: {s.get("name") or "+".join(s.get("subs", []))} ({ent["err"]})')
                got = [dict(x, spoil=s.get("spoilers", False)) for x in (ent.get("v") or [])[:14]]
                if s["type"] != "hn":
                    got.sort(key=lambda i: -when_ts(i["when"]))
                lists.append(got)
            # alternate between a group's sources so a fast-posting one can't crowd out the others
            items = [x for row in itertools.zip_longest(*lists) for x in row if x] if lists else []
            per.append((g, items[:14]))
        # the same story often sits in two groups (The Verge in Tech and AI): show it once, in the first group
        seen = set()
        for gi, (g, it) in enumerate(per):
            keep = []
            for i in it:
                if i["link"] not in seen:
                    seen.add(i["link"]); keep.append(i)
            per[gi] = (g, keep)
        # round-robin across groups so "All" is a mix; each group keeps its own order when filtered
        out, k = [], 0
        while any(k < len(it) for _, it in per):
            for g, it in per:
                if k < len(it):
                    out.append(feed_card(it[k], mode, g))
            k += 1
        cards = "".join(out) or (f'<div class="fc fempty" data-m="{mode}" data-g="*" style="--gc:var(--accent)"><div class="ph blank"><span>…</span></div>'
                                 '<div class=tx><div class=tt>Filling in</div><div class=mt><span>These sources are fetched one at a time, a few '
                                 'minutes apart (Reddit throttles bursts). Check back shortly.</span></div></div></div>')
        chips = (f'<button class=chip data-m="{mode}" data-g="*" onclick="fsub(this)">All</button>' +
                 "".join(f'<button class=chip data-m="{mode}" data-g="{E(g["name"])}" style="--gc:{g.get("color", "#38b8c7")}" onclick="fsub(this)">{E(g["name"])}'
                         f'<em>{len(it)}</em></button>' for g, it in per))
        cols.append(f'<div class=fcol data-m="{mode}"><div class=fhead><b>{mode.capitalize()}</b></div><div class=chips>{chips}</div>'
                    f'<div class=fgrid>{cards}</div></div>')
    age = int((time.time() - oldest) / 60) if oldest < time.time() else 0
    # Crow's Nest (was Outpost): watched topics (app/outpost.py, static/outpost.js); hidden until /api/outpost answers (home or Tailscale only)
    tools = ('<button class="btn sm op-btn" id=opbtn hidden onclick="outpost()" title="Watched topics">'
             '<svg viewBox="0 0 24 24" width=14 height=14 aria-hidden=true><path d="M12 2v20M7 7h10l-1.5 5h-7z" fill=none stroke=currentColor stroke-width=2 stroke-linejoin=round stroke-linecap=round /></svg>'
             '<span class=op-lab>Crow\'s Nest</span><b></b></button>'
             '<button class="btn sm" id=fnew hidden onclick="refeed()" title="Load the new stories (the feed never changes on its own)">New Stories</button>'
             '<button class=ib id=fswap onclick="fswap()" title="Swap the sides" aria-label="Swap News and Fun">⇄</button>'
             '<div class=seg role=tablist aria-label="Feed layout"><button class=sm data-mode=news onclick="fmode(\'news\')">News</button>'
             '<button class=sm data-mode=both onclick="fmode(\'both\')" title="News and Fun side by side">Both</button>'
             '<button class=sm data-mode=fun onclick="fmode(\'fun\')">Fun</button></div>')
    body = (f'<div class=fsplit>{"".join(cols)}</div>'
            + (f'<details class=err style="margin-top:8px"><summary>{len(errs)} source(s) not loaded yet</summary>{"<br>".join(E(e) for e in errs)}</details>' if errs else ""))
    return panel("p-feed", f'Feed <span class=dim style="font-weight:500;font-size:12px">updated {age} min ago</span>', body, "", tools)

def feed_links():
    """The story links the feed would show right now (same selection as p_feed), so the page's
    "N new stories" count only counts stories it would actually add."""
    return [html.unescape(h) for h in re.findall(r'<a class="fc[^"]*" data-m="[^"]*" data-g="[^"]*" href="([^"]+)"', p_feed(datetime.now()))]
