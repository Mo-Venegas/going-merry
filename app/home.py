"""The front page: header, the panels in order, and the page script (static/app.js); single panels for live swaps."""
import html
from datetime import date, datetime, timedelta
from urllib.parse import urlparse
from app import linkstore
from app.core import cached, feature, load_brief, load_state
from app.page import E, LOGO, page, static
from app.sources.weather import WMO, weather
from app.panels.brief import p_brief, x_brief
from app.panels.feed import p_feed, x_feed
from app.panels.links import launch_menu, planner_btn
from app.panels.needs import p_needs, x_needs
from app.panels.server import p_ship, p_stat, x_ship
from app.panels.today import p_today, x_today
from app.panels.weather import p_weather, x_wx
from app.sources.digest import capacity, latest_digest

EXPAND = {"brief": x_brief, "needs": x_needs, "feed": x_feed, "wx": x_wx, "ship": x_ship, "today": x_today}

def render_panel(name):
    """One section on its own, for in-place updates. Live: today, wx, ship, stat. On request only: needs, brief, feed."""
    now = datetime.now()
    if name == "today": return p_today(now)
    if name == "wx": return p_weather()
    if name == "ship": return p_ship(latest_digest(), capacity(), load_state()) if feature("server") else ""
    if name == "stat": return p_stat(latest_digest(), load_state()) if feature("server") else ""
    if name == "needs": return p_needs(now.date())
    if name == "brief": return p_brief()
    if name == "feed": return p_feed(now)
    return None

def render():
    d = latest_digest()
    cap = capacity()
    st = load_state()
    now = datetime.now()
    today = now.date()
    links = launch_menu()
    # the header matches /links piece for piece (the owner, 2026-11-20): brand, the page's word in the same-width slot, the
    # search box in the same place, then the stats, and the time as a button where Links has "All links"
    top = (f'<div class=topbar><a class=brand href="/" title="Going Merry">{LOGO}<span>Going Merry</span></a>'
           f'<div class=hd-title>Today</div>'
           f'<label class=hd-search><span aria-hidden=true>⌕</span><input id=tq type=search autocomplete=off spellcheck=false '
           f'placeholder="Type to find an app · Enter opens it · ? searches Google" aria-label="Find an app or search the web"></label>'
           f'{p_stat(d, st) if feature("server") else ""}<div class=spacer></div>'
           f'<button class="btn hd-time" id=clockbtn data-info="{clock_pop(now)}" title="Today and the next week" aria-label="Time, today and upcoming">'
           f'<span id=clock>{now:%-I:%M}</span></button>'
           f'{planner_btn()}'
           f'<button class=btn id=editbtn onclick="editToggle()" title="Rearrange sections (E)">Edit</button>'
           f'<div class="menu split" id=launch><a class=btn href="/links" title="All your links (L)">Launch</a><button class="btn caret" onclick="tm(event)" title="Quick launch: pinned apps" aria-label="Quick launch menu">▾</button><div class="list launch">{links}</div></div></div>')
    grid = p_today(now) + p_brief() + p_needs(today) + p_feed(now) + p_weather() + (p_ship(d, cap, st) if feature("server") else "")
    js = '<div id=scrim hidden onclick="closeX()"></div><div id=xbox hidden></div><div id=pop hidden role=dialog aria-live=polite></div><script>' + static("app.js") + "</script><script>" + static("room.js") + "</script><script>" + static("outpost.js") + "</script>"
    js = f'<script type=application/json id=tqdata>{search_data()}</script>' + js   # before app.js, which reads it
    from app.links import sky_block   # the same sky as /links (the owner, 2026-11-21: "consistent between the two pages")
    return page("Going Merry", sky_block() + f'{top}<main class=page><div class=grid>{grid}</div></main>{js}', css=static("sky.css"))


def search_data():
    """Every link this viewer may see, for the header search (the same rule as /links: private ones only at home)."""
    try:
        from app.links import settings, visible
        doc, st = linkstore.load(), settings()
        rows = [{"n": l["name"], "u": l["url"], "c": l.get("color") or "#1d2b38", "i": l.get("icon") or "", "s": l.get("scale") or "",
                 "t": " ".join(l.get("tags", [])), "h": urlparse(l["url"]).netloc} for l in visible(doc).values()]
        out = {"links": rows, "search": st["search"], "name": st["search_name"], "tab": bool(st["new_tab"])}
    except Exception:
        out = {"links": [], "search": "https://www.google.com/search?q=", "name": "Google", "tab": True}
    import json
    return json.dumps(out).replace("</", "<\\/")

def clock_pop(now):
    """The time button's pop-up: the time, date and weather on top, then today's and the next week's events.
    Events come from last night's briefing for now (a direct calendar feed is the planned next step)."""
    h = f'<div class=tp-now><b id=popclock>{now:%-I:%M}</b><span>{now:%A, %B} {now.day}</span>'
    wx = cached("wx", 1800, weather)["v"]
    if wx:
        cur, dl = wx["current"], wx["daily"]
        h += (f'<span>{cur["temperature_2m"]:.0f}° {E(WMO.get(cur["weather_code"], ""))} · H {dl["temperature_2m_max"][0]:.0f}° '
              f'L {dl["temperature_2m_min"][0]:.0f}° · rain {dl["precipitation_probability_max"][0] or 0}%</span>')
    h += '</div>'
    today = now.date()
    evs = sorted((e for e in (load_brief() or {}).get("events", []) if today.isoformat() <= e.get("day", "") <= (today + timedelta(days=7)).isoformat()),
                 key=lambda e: (e["day"], e.get("start") or "00:00"))
    def row(e):
        t = f'{e["start"]}{"–" + e["end"] if e.get("end") else ""}' if e.get("start") else "all day"
        return f'<li><span>{E(t)}</span>{E(e.get("title", "Event"))}</li>'
    tod = [e for e in evs if e["day"] == today.isoformat()]
    h += '<h6>Today</h6>' + (f'<ul class=tp-ev>{"".join(row(e) for e in tod)}</ul>' if tod else '<p class=tp-none>Nothing on the calendar.</p>')
    h += '<h6>Next 7 Days</h6>'
    later = [e for e in evs if e["day"] != today.isoformat()]
    if later:
        h += '<ul class=tp-ev>'
        last = None
        for e in later:
            dd = date.fromisoformat(e["day"])
            if dd != last:
                h += f'<li class=tp-day>{"Tomorrow" if (dd - today).days == 1 else f"{dd:%a %b} {dd.day}"}</li>'; last = dd
            h += row(e)
        h += '</ul>'
    else:
        h += '<p class=tp-none>Nothing in the next week.</p>'
    h += ('<p class=tp-src>From your Google Calendar, via last night\'s briefing.</p>'
          '<div class=acts><a class=btn href="https://calendar.google.com/calendar/r" target=_blank rel=noopener>Open Google Calendar ↗</a></div>')
    return html.escape(f'<div class=tp>{h}</div>', quote=True)
