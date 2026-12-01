"""Briefing: the Claude-written summary (data/briefing.json), and its full view."""
import os
from datetime import datetime
from app.core import feature, OUT, cfg, load_brief, load_state
from app.page import E, info, panel, xwrap

def x_brief():
    b = load_brief() or {}
    if not b:
        return xwrap("Briefing", "md", '<div class=empty>Nothing written yet.</div>')
    out = [f'<div class=bhead>{E(b.get("headline", ""))}</div>']
    for sec in b.get("sections", []):
        out.append(f'<h3 class=xh>{E(sec.get("title", ""))}</h3>')
        for it in sec.get("items", []):
            acts = (f'<a class="btn sm" href="{E(it["link"])}" target=_blank rel=noopener>Open ⧉</a>' if it.get("link") else "")
            acts += (f'<button class="btn sm" data-add-title="{E(it.get("bold") or sec.get("title", ""))}" data-add-detail="{E(it.get("text", ""))}" '
                     f'data-add-group="{"Decide" if sec.get("title") in ("Inbox", "Calendar") else "Life"}">Add to Needs You</button>')
            out.append(f'<div class=xrow><div><b>{E(it.get("bold", ""))}</b> {E(it.get("text", ""))}</div><div class=acts>{acts}</div></div>')
    evs = b.get("events", [])
    out.append('<h3 class=xh>Calendar, Next 7 Days</h3>' + ("".join(f'<div class=xrow><div><b>{E(e.get("day", ""))} {E(e.get("start") or "all day")}</b> {E(e.get("title", ""))}</div></div>' for e in evs)
                                                           or '<div class=dim>No events.</div>'))
    try:
        disc = open(os.path.join(OUT, "discord.md")).read()
    except OSError:
        disc = ""
    u = b.get("usage") or {}
    out.append(f'<h3 class=xh>How It Was Made</h3><dl class=xdl><dt>Written</dt><dd>{E(b.get("written", "?"))}</dd><dt>Model</dt><dd>{E(b.get("model", "?"))}</dd>'
               f'<dt>Sources</dt><dd>{E(" · ".join(b.get("sources", [])))}</dd><dt>Tokens</dt><dd>{u.get("cache_creation_input_tokens") or "?"} fresh · {u.get("output_tokens") or "?"} out</dd>'
               f'<dt>Schedule</dt><dd>nightly at {E(cfg().get("brief_at") or "off")}; the Discord bot reads it at 03:00</dd></dl>')
    if disc:
        out.append(f'<h3 class=xh>What the Discord bot Gets (out/discord.md)</h3><pre class=xpre>{E(disc)}</pre>')
    return xwrap("Briefing", "md", "".join(out), "written by Claude · read-only")

SWAP_BN = ''  # replaced by edit mode (2026-11-08)

def p_brief():
    b = load_brief()
    run = load_state().get("brief_run", {})
    btn = (f'<button class="btn sm" onclick="brief(this)" {"disabled" if run.get("running") else ""} title="Claude reads your mail, calendar and docs again (about a minute; once per 15 min)">'
           f'{"Writing…" if run.get("running") else "Rewrite"}</button>')
    if not feature("briefing"):   # off: shows whatever briefing.json holds (a sample in demo mode), and no Rewrite
        btn = ""
    if not b:
        return panel("p-brief", "Briefing", '<div class=empty>Nothing yet. Claude writes this at 02:15 from Gmail, Calendar and BookStack.</div>', "", btn + SWAP_BN)
    try:
        w = datetime.fromisoformat(b["written"]).strftime("%a %-I:%M %p")
    except (KeyError, ValueError):
        w = "?"
    srcs = " · ".join(b.get("sources", []))
    out = []
    if b.get("headline"):
        out.append(f'<div class=bhead>{E(b["headline"])}</div>')
    out.append(f'<div class=ai><div class=lbl><span>Written by Claude ({E(b.get("model", ""))}) · {w}</span><span>{E(srcs)}</span></div>')
    # what the run couldn't reach, said out loud (2026-12-01, from the Ops Console review: "never state a check that
    # wasn't done"); briefings written before the prompt asked for "gaps" simply have none
    if b.get("gaps"):
        out.append('<div class=bgaps role=note><b>Not checked:</b> ' + " · ".join(E(str(g)) for g in b["gaps"][:4]) + '</div>')
    for sec in b.get("sections", []):
        if not sec.get("items"):
            continue
        out.append(f'<h3>{E(sec.get("title", ""))}</h3><ul>')
        for it in sec["items"]:
            title = it.get("bold") or sec.get("title", "Item")
            text = (f'<b>{E(it["bold"])}</b> ' if it.get("bold") else "") + E(it.get("text", ""))
            acts = (f'<a class="btn sm" href="{E(it["link"])}" target=_blank rel=noopener>Open ⧉</a>' if it.get("link") else "")
            grp = "Decide" if sec.get("title") in ("Inbox", "Calendar") else "Life"
            acts += (f'<button class="btn sm" data-add-title="{E(title)}" data-add-detail="{E(it.get("text", ""))}" data-add-group="{grp}">'
                     f'Add to Needs You</button>')
            di = info(title, [("Section", E(sec.get("title", ""))), ("From", E(srcs))], E(it.get("text", "")), acts)
            out.append(f'<li data-info="{di}" tabindex=0>{text}</li>')
        out.append("</ul>")
    out.append("</div>")
    if run.get("error"):
        out.append(f'<div class=err>Last rewrite failed: {E(run["error"])}</div>')
    return panel("p-brief", "Briefing", "".join(out), "", btn + SWAP_BN)
