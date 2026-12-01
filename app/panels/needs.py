"""Needs you: the action list (data/items.json), its full view and the plain-text export."""
import html, re
from datetime import date
from app.core import load_items
from app.page import E, panel, xwrap

def needs_text(details="next", done=False):
    """Needs you as plain text (the owner, 2026-11-11), in the panel's order: dated items first, then by kind.
    details: "next" (default: next action, effort, due, verify flag), "0" (titles only), "full" (plus the long explanation)."""
    items = load_items()
    today = date.today()
    plain = lambda h: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h or ""))).strip()
    n = sum(not i.get("done") for i in items)
    lines = [f"Needs You · {n} open · {today:%a %b} {today.day}, {today.year}", ""]
    for label, _, its in needs_order(items, today):
        lines.append(f"{label.upper()} ({len(its)})")
        for i in its:
            m = item_meta(i, today)
            tags = [t for t in (m["due"] and f'{m["due"]} ({m["due_on"]})', m["stale"] and "verify first") if t]
            head = f"- {i['title']}" + (f" [{i['group']}]" if label == "Due" else "")
            if details == "0":
                lines.append(head + (f" — {m['due']}" if m["due"] else ""))
                continue
            lines.append(head + (f" — {', '.join(tags)}" if tags else ""))
            if i.get("next"):
                lines.append(f"  Next: {i['next']}" + (f" ({i['effort']})" if i.get("effort") else ""))
            if details == "full" and plain(i.get("detail")):
                lines.append(f"  {plain(i.get('detail'))}")
            ref = " · ".join(x for x in (i.get("ref"), f"checked {m['checked']}", i.get("link")) if x)
            lines.append(f"  ({ref})")
        lines.append("")
    fin = [i for i in items if i.get("done")]
    if done and fin:
        lines.append(f"DONE ({len(fin)})")
        for i in fin:
            lines.append(f"- [x] {i['title']}" + (f" ({i['done_on']})" if i.get("done_on") else ""))
            if i.get("closed_why"):
                lines.append(f"  {i['closed_why']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"

NEEDS_COPY = ('<button class=ib onclick="copyNeeds(this,\'\')" title="Copy the list as text (titles and details)" '
              'aria-label="Copy the list as text">⎘</button>')

def x_needs():
    items = load_items()
    today = date.today()
    out = ['<form class=xadd onsubmit="return addForm(this)"><input name=title placeholder="Add something that needs you…" required maxlength=140>'
           '<select name=group><option>Decide</option><option>Server</option><option selected>Life</option></select><button class="btn sm">Add</button></form>',
           '<div class=xexport><span class=dim>Export as text:</span>'
           '<button class="btn sm" onclick="copyNeeds(this,\'\')">Copy List</button>'
           '<button class="btn sm" onclick="copyNeeds(this,\'details=0\')">Copy Titles Only</button>'
           '<a class="btn sm" href="/needs.txt?dl=1" download>Download .txt</a>'
           '<a class="btn sm" href="/needs.txt?done=1" target=_blank rel=noopener>Open With Done Items</a></div>']
    # the same rows as the panel (the owner, 2026-11-28: "something similar for the expanded page as well"): a summary each,
    # expanding in place; here they get the full width, so two columns of groups on wide screens
    out.append('<div class=xneeds>')
    for label, col, its in needs_order(items, today):
        rows = "".join(need_row(i, item_meta(i, today)) for i in its)
        out.append(f'<div class=kind style="--kc:{col}"><h4><span>{label}</span><em>{len(its)}</em></h4><div class=rows>{rows}</div></div>')
    out.append('</div>')
    done = [i for i in items if i.get("done")]
    if done:
        out.append(f'<h3 class=xh>Done · {len(done)}</h3>' + "".join(f'<div class="xrow done"><div>{E(i["title"])} <span class=dim>· {E(i.get("done_on") or "")}</span>{done_why(i)}</div>'
                                                                   f'<div class=acts><button class="btn sm" onclick="tg(\'{E(i["id"])}\');this.textContent=\'Reopened\'">Reopen</button></div></div>' for i in done))
    return xwrap("Needs You", "lg", "".join(out), f'{sum(not i.get("done") for i in items)} open')

KINDS = [("Decide", "Decide", "var(--k-decide)"), ("Server", "Server", "var(--k-server)"), ("Life", "Life", "var(--k-life)")]

STALE_DAYS = 30   # an item not re-checked for this long shows "verify first" (feedback from the server chat, 2026-11-11)

def item_meta(i, today):
    """Due and freshness for one Needs-you item. Rules from the 2026-11-11 review: dated items first with
    "due in N days"; anything not re-checked in 30+ days is "verify first", not a firm task."""
    m = {"due_days": None, "due": "", "stale": False, "checked": i.get("verified") or i.get("asof")}
    if i.get("due"):
        d = (date.fromisoformat(i["due"]) - today).days
        tilde = "~" if i.get("due_approx") else ""
        m["due_days"] = d
        m["due"] = (f"overdue {-d} d" if d < 0 else "due today" if d == 0 else f"due in {tilde}{d} day{'s' if d != 1 else ''}")
        m["due_on"] = f'{tilde}{date.fromisoformat(i["due"]):%b} {date.fromisoformat(i["due"]).day}'
    try:
        m["stale"] = (today - date.fromisoformat(m["checked"])).days > STALE_DAYS
    except (TypeError, ValueError):
        m["stale"] = True
    return m

def needs_order(items, today):
    """Open items as [(label, colour, [items])]: everything with a date first (soonest first), then by kind."""
    open_ = [i for i in items if not i.get("done")]
    dated = sorted((i for i in open_ if i.get("due")), key=lambda i: i["due"])
    out = [("Due", "var(--warn)", dated)] if dated else []
    for key, label, col in KINDS:
        its = [i for i in open_ if i["group"] == key and not i.get("due")]
        if its:
            out.append((label, col, its))
    return out

def item_chips(i, m):
    kc = dict((k, c) for k, _, c in KINDS).get(i["group"], "var(--dim)")
    out = []
    if m["due"]:
        lvl = "bad" if m["due_days"] <= 7 else "warn" if m["due_days"] <= 30 else "ok"
        out.append(f'<span class="ntag due {lvl}" title="{E(m.get("due_on", ""))}"><i class=kdot style="--kc:{kc}"></i>{E(m["due"])}</span>')
    if m["stale"]:
        out.append(f'<span class="ntag vf" title="Not re-checked since {E(m["checked"] or "?")}: confirm it still applies before acting">verify first</span>')
    return "".join(out)

def done_why(i):
    """Why a closed item was closed (settled by decision, fixed, merged), so nobody re-adds it."""
    return f'<div class=s>{E(i["closed_why"])}</div>' if i.get("closed_why") else ""

def paras(text):
    """A detail as paragraphs: blank lines in the text split them (the text is trusted HTML from merry add)."""
    parts = [x.strip() for x in (text or "").replace("\r", "").split("\n\n") if x.strip()]
    return "".join(f"<p>{x}</p>" for x in parts)

def need_row(i, m):
    """One Needs You item (the owner, 2026-11-28: "smaller summaries with expand buttons that change it in place to longer and
    more separated lines"). Collapsed: the title, then one line of chips, the next step and the effort. Expanded in place:
    the next step, the detail as spaced paragraphs, then where it came from on its own lines, then the actions."""
    iid = E(i["id"])
    nxt = i.get("next") or ""
    eff = f'<span class=eff>{E(i["effort"])}</span>' if i.get("effort") else ""
    more = f'<a class="btn sm" href="{E(i["link"])}" target=_blank rel=noopener>Read More ↗</a>' if i.get("link") else ""
    facts = []
    if m.get("due_on"):
        facts.append(("Due", f'{E(m["due_on"])} ({E(m["due"])})'))
    if i.get("ref"):
        facts.append(("Ref", E(i["ref"])))
    facts.append(("Checked", E(m["checked"] or "?") + (" · verify first" if m["stale"] else "")))
    facts.append(("From", E(i["source"])))
    full = ((f'<div class=nsec><h5>Next Step</h5><p>{E(nxt)} {eff}</p></div>' if nxt else "")
            + (f'<div class="nsec nprose"><h5>Details</h5>{paras(i.get("detail"))}</div>' if (i.get("detail") or "").strip() else "")
            + '<dl class=nfacts>' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts) + '</dl>'
            + f'<div class=acts><button class="btn sm" onclick="tg(\'{iid}\')">Mark Done</button>{more}</div>')
    return (f'<div class=item data-id="{iid}"><button class=chk onclick="tg(\'{iid}\')" aria-label="Mark done"></button><div class=ibody>'
            f'<div class=ihead><div class=t data-nx>{E(i["title"])}</div>'
            f'<button class="ib nexp" data-nx aria-expanded=false aria-controls="nd-{iid}" title="Show more" aria-label="Show more">▸</button></div>'
            f'<div class=s>{item_chips(i, m)}{f"<span class=nx>{E(nxt)}</span>" if nxt else ""}{eff}</div>'
            f'<div class=d id="nd-{iid}">{full}</div></div></div>')

def p_needs(today):
    items = load_items()
    out = []
    for label, col, its in needs_order(items, today):
        rows = [need_row(i, item_meta(i, today)) for i in its]
        out.append(f'<div class=kind style="--kc:{col}"><h4><span>{label}</span><em>{len(its)}</em></h4><div class=rows>{"".join(rows)}</div></div>')
    done = [i for i in items if i.get("done")]
    if done:
        out.append(f'<details style="margin-top:8px"><summary class=dim style="cursor:pointer;font-size:12px">{len(done)} done</summary>' +
                   "".join(f'<div class="item done"><button class=chk onclick="tg(\'{E(i["id"])}\')" aria-label="Mark not done">✓</button><div><div class=t>{E(i["title"])}</div>'
                           f'{done_why(i)}</div></div>' for i in done) + "</details>")
    n = sum(not i.get("done") for i in items)
    return panel("p-needs", "Needs You", "".join(out) or '<div class=empty>Nothing waiting on you.</div>', f"{n} open", NEEDS_COPY)
