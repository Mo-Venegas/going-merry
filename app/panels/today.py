"""Today: the at-a-glance strip and the day ribbon, and its full view."""
from datetime import date, datetime, timedelta
from app.core import cached, cfg, feature, load_brief, load_items, load_state
from app.page import E, gi, info, panel, spark, xwrap
from app.sources.digest import capacity, latest_digest
from app.sources.markets import quotes
from app.sources.weather import WMO, nws_alerts, weather

def mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)

def pct(m):
    return f"{m / 1440 * 100:.2f}%"

DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}

def runs_today(spec, wd):
    if spec == "daily":
        return True
    if "-" in spec:
        a, b = spec.split("-")
        return DAYS[a] <= wd <= DAYS[b]
    return wd in [DAYS[s] for s in spec.split(",")]

def hour_label(h):
    return "12a" if h == 0 else f"{h}a" if h < 12 else "12p" if h == 12 else f"{h - 12}p"

def moon(d):
    """Moon phase from the synodic month (good to about a day; no network needed)."""
    age = ((datetime(d.year, d.month, d.day, 12) - datetime(2000, 1, 6, 18, 14)).total_seconds() / 86400) % 29.530588853
    names = [(1.85, "New moon", "🌑"), (5.54, "Waxing crescent", "🌒"), (9.23, "First quarter", "🌓"), (12.92, "Waxing gibbous", "🌔"),
             (16.61, "Full moon", "🌕"), (20.30, "Waning gibbous", "🌖"), (23.99, "Last quarter", "🌗"), (27.68, "Waning crescent", "🌘"), (30, "New moon", "🌑")]
    for lim, n, g in names:
        if age < lim:
            return n, g, age

def p_today(now):
    """At a glance (Google's At a Glance + glanceability research): the date and weather always, then only what's
    time-sensitive: rain soon, NWS alerts, the next event, the top to-do, server state, the market, the next job.
    Every entry opens details; the slim timeline below shows the day's shape."""
    c = cfg()
    wx = cached("wx", 1800, weather)["v"]
    q = cached("quotes", 900, quotes)["v"] or []
    alerts = cached("nws", 900, nws_alerts)["v"] or []
    d = latest_digest() if feature("server") else None
    st = load_state()
    tape = []
    for t in q:
        up = t["chg"] >= 0
        cl = t["closes"]
        px = f'{t["price"]:,.0f}' if t["price"] > 5000 else f'{t["price"]:,.2f}'
        when = datetime.fromtimestamp(t["time"]).strftime("%a %-I:%M %p") if t.get("time") else "?"
        di = info(f'{t["label"]} ({t["symbol"]})', [
            ("Price", px), ("Change", f'{"+" if up else ""}{t["chg"]:.2f}% vs previous close'),
            ("1 month", f'{min(cl):,.2f} – {max(cl):,.2f}' if cl else "?"), ("As of", when)],
            (E(t["why"]).capitalize() + ". " if t.get("why") else "") + "Delayed quote from Yahoo's chart data; refreshes every 15 min.")
        tape.append(f'<span data-info="{di}" tabindex=0>{E(t["symbol"].replace("-USD", ""))} '
                    f'{spark(cl, 46, 16, "var(--good)" if cl and cl[-1] >= cl[0] else "var(--bad)")}'
                    f'<b class="{"up" if up else "dn"}">{"+" if up else ""}{t["chg"]:.2f}%</b></span>')
    idx = []
    # 1. the date, moon and daylight
    mname, mglyph, mage = moon(now.date())
    if wx:
        dy = wx["daily"]
        rise, sset = datetime.fromisoformat(dy["sunrise"][0]), datetime.fromisoformat(dy["sunset"][0])
        dl = sset - rise
        daylight = f"{dl.seconds // 3600}h {dl.seconds % 3600 // 60}m of daylight"
        sun = f"↑ {rise:%-I:%M} · ↓ {sset:%-I:%M}"
    else:
        daylight, sun = "", ""
    idx.append(gi(f"{now:%A}", f"{now:%B} {now.day}", f"{mglyph} {mname} · {daylight}",
                  info(f"{now:%A, %B} {now.day}", [("Sun", sun), ("Daylight", daylight), ("Moon", f"{mname} (day {mage:.0f} of 29.5)")],
                       "Sunrise and sunset from Open-Meteo for " + E(c["location"]["name"]) + "; moon phase calculated."), "gdate"))
    # 2. weather now + the rain outlook (the time-sensitive part)
    if wx:
        cur, hr = wx["current"], wx["hourly"]
        now_i = next((i for i, t in enumerate(hr["time"]) if t[:13] >= cur["time"][:13]), 0)
        nxt = list(range(now_i, min(now_i + 12, len(hr["time"]))))
        wet = next((i for i in nxt if (hr["precipitation_probability"][i] or 0) >= 40), None)
        if wet is not None:
            outlook = f'Rain likely ~{datetime.fromisoformat(hr["time"][wet]):%-I %p} ({hr["precipitation_probability"][wet]}%)'
        else:
            outlook = f'Dry next 12 h (max {max((hr["precipitation_probability"][i] or 0) for i in nxt)}%)'
        idx.append(gi("Weather", f'{cur["temperature_2m"]:.0f}° {WMO.get(cur["weather_code"], "")}',
                      f'H {wx["daily"]["temperature_2m_max"][0]:.0f}° · L {wx["daily"]["temperature_2m_min"][0]:.0f}° · {outlook}',
                      info("Weather Now", [("Feels Like", f'{cur["apparent_temperature"]:.0f}°F'), ("Humidity", f'{cur["relative_humidity_2m"]}%'),
                                           ("Wind", f'{cur["wind_speed_10m"]:.0f} mph'), ("Next 12 h", outlook)],
                           "Expand Weather (⤢) for the 48-hour chart and the full week.")))
    # 3. NWS alerts, only when there are any
    for a in alerts[:2]:
        idx.append(gi("Weather Alert", E(a["event"]), E((a["headline"] or "")[:90]),
                      info(a["event"], [("Severity", E(a["severity"])), ("Until", E(a["ends"][:16].replace("T", " ")))], E(a["desc"]).replace("\n", "<br>")), "alert"))
    # 4. the next calendar event
    evs = sorted((e for e in (load_brief() or {}).get("events", []) if e.get("day", "") >= now.date().isoformat()),
                 key=lambda e: (e["day"], e.get("start") or "00:00"))
    evs = [e for e in evs if not (e["day"] == now.date().isoformat() and e.get("start") and e["start"] < now.strftime("%H:%M"))]
    if evs:
        e = evs[0]
        dd = date.fromisoformat(e["day"])
        when = ("Today" if dd == now.date() else "Tomorrow" if (dd - now.date()).days == 1 else f"{dd:%a %b} {dd.day}") + (f' {e["start"]}' if e.get("start") else "")
        idx.append(gi("Next Up", E(e.get("title", "Event")), when, info(e.get("title", "Event"), [("When", when), ("Ends", e.get("end") or "?")], "From your Google Calendar, via last night's briefing.")))
    else:
        idx.append(gi("Next Up", "Calendar clear", "nothing in the next 7 days", info("Calendar", [], "Last night's briefing found no events in the next 7 days.")))
    # 5. the top to-do
    open_items = [i for i in load_items() if not i.get("done")]
    order = {"Decide": 0, "Server": 1, "Life": 2}
    if open_items:
        top = sorted(open_items, key=lambda i: order.get(i["group"], 9))[0]
        idx.append(gi("Needs You", E(top["title"]), f'{E(top["group"])} · {len(open_items) - 1} more',
                      info(top["title"], [("Kind", E(top["group"])), ("From", E(top["source"]))], top.get("detail", ""),
                           f'<button class="btn sm" onclick="tg(\'{E(top["id"])}\');hidePop()">Mark Done</button>')))
    # 6. the ship
    if d:
        er, ro = st.get("errors", {}), st.get("readonly", {})
        cap = capacity()
        pool = f'pool {cap["pts"][-1][1]:.0f}%' if cap and cap.get("pts") else ""
        idx.append(gi("Server", f'{E(d["overall"])}', f'{pool} · {er.get("count", "?")} errors · {E(d["running"])} up',
                      info("Server", [("Digest", E(d["overall"])), ("Errors, 24 h", str(er.get("count", "?"))), ("Containers", f'{E(d["running"])} up'),
                                         ("Claude can write", str(ro.get("writable", "?")))], "Expand Server (⤢) for the full digest."),
                      "" if d["overall"] == "OK" else "alert"))
    # 7. the market
    mh = c.get("market_hours") or {"open": "09:30", "close": "16:00", "days": "mon-fri"}
    hm = now.strftime("%H:%M")
    if runs_today(mh["days"], now.weekday()) and mh["open"] <= hm < mh["close"]:
        mk, msub = "Open", f'closes {mh["close"]}'
    else:
        k = 1 if hm >= mh["close"] or not runs_today(mh["days"], now.weekday()) else 0
        nd = now.date() + timedelta(days=k)
        while not runs_today(mh["days"], nd.weekday()):
            nd += timedelta(days=1)
        mk, msub = "Closed", f'opens {"today" if nd == now.date() else nd.strftime("%a")} {mh["open"]}'
    spy = next((t for t in q if t["symbol"] == "SPY"), None)
    idx.append(gi("Market", mk, msub + (f' · SPY {"+" if spy["chg"] >= 0 else ""}{spy["chg"]:.2f}%' if spy else ""),
                  info("US Market", [("Status", mk), ("Hours", f'{mh["open"]}–{mh["close"]} Mon–Fri')], "Holidays aren't accounted for.")))
    # 8. the next server job
    jobs = sorted(((mins(j["at"]), j) for j in c.get("schedule", [])), key=lambda x: x[0])  # two jobs can share a time
    nowm = now.hour * 60 + now.minute
    upcoming = [(m, j, 0) for m, j in jobs if m > nowm and runs_today(j["days"], now.weekday())] + \
               [(m, j, 1) for m, j in jobs if runs_today(j["days"], (now.weekday() + 1) % 7)]
    if upcoming:
        m, j, tom = upcoming[0]
        idx.append(gi("Next Job", E(j["label"]), f'{"tomorrow " if tom else ""}{j["at"]}',
                      info(j["label"].capitalize(), [("At", j["at"] + (" tomorrow" if tom else "")), ("What", E(j.get("note", "")))], "From the crontabs (merry.json → schedule).")))
    # slim timeline
    parts = [f'<div class=glance>{"".join(idx)}</div>', '<div class="rb slim"><div class=sky>']
    # the chart stretches with the section (the owner, 2026-11-29: resizing should "scale the contents inside it nicely"): the
    # svg is the strip's height minus 50 px, and labels and the lane are placed as fractions of it in CSS calc()
    if wx:
        dy, hr = wx["daily"], wx["hourly"]
        r, s = rise.hour * 60 + rise.minute, sset.hour * 60 + sset.minute
        parts.append(f'<div class=day style="left:{pct(r)};width:{pct(s - r)}"></div>')
        temps = hr["temperature_2m"][:24]; rain = hr["precipitation_probability"][:24]; codes = hr["weather_code"][:24]
        lo, hi = min(temps), max(temps)
        Y = lambda t: 70 - (t - lo) / ((hi - lo) or 1) * 56
        X = lambda i: i * 60 + 30
        path = " ".join(f"{'M' if i == 0 else 'L'}{X(i)},{Y(t):.1f}" for i, t in enumerate(temps))
        bars = "".join(f'<rect x="{X(i) - 18}" y="{100 - p * .3:.1f}" width="36" height="{p * .3:.1f}" style="fill:var(--sky)" fill-opacity=".35"/>' for i, p in enumerate(rain) if p)
        parts.append(f'<svg viewBox="0 0 1440 100" preserveAspectRatio="none" aria-hidden="true">{bars}'
                     f'<path d="{path} L1440,{Y(temps[-1]):.1f} L1440,100 L0,100 L0,{Y(temps[0]):.1f} Z" style="fill:var(--accent)" fill-opacity=".07"/>'
                     f'<path d="{path}" fill="none" style="stroke:var(--chart-line)" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>')
        ih, il = temps.index(hi), temps.index(lo)
        for i in range(1, 24, 3):
            if abs(i - ih) > 1 and abs(i - il) > 1:
                parts.append(f'<span class=tl style="left:{pct(X(i))};top:calc((100% - 50px) * {Y(temps[i]) / 100:.3f} - 6px)">{temps[i]:.0f}°</span>')
        parts.append(f'<span class="tl hi" style="left:{pct(X(ih))};top:calc((100% - 50px) * {Y(hi) / 100:.3f} - 8px)">{hi:.0f}°</span>')
        parts.append(f'<span class="tl lo" style="left:{pct(X(il))};top:calc((100% - 50px) * {Y(lo) / 100:.3f} - 6px)">{lo:.0f}°</span>')
        for i in range(24):
            di = info(f"{hour_label(i)} – {hour_label((i + 1) % 24)}", [("Temperature", f"{temps[i]:.0f}°F"), ("Sky", WMO.get(codes[i], "?")),
                                                                         ("Chance of Rain", f"{rain[i] or 0}%"), ("Light", "daylight" if r <= i * 60 + 30 <= s else "dark")])
            parts.append(f'<span class=hh style="left:{pct(i * 60)}" data-info="{di}" tabindex=-1></span>')
    parts.append('</div>')
    lane = []
    if runs_today(mh["days"], now.weekday()):
        a, b = mins(mh["open"]), mins(mh["close"])
        lane.append(f'<span class=mkt style="left:{pct(a)};width:{pct(b - a)}" data-info="{info("US Market Hours", [("Open", mh["open"]), ("Close", mh["close"])])}" tabindex=0>market</span>')
    groups = []
    for m0, j in [(m, j) for m, j in jobs if runs_today(j["days"], now.weekday())]:
        if groups and m0 - groups[-1][-1][0] <= 75:
            groups[-1].append((m0, j))
        else:
            groups.append([(m0, j)])
    for g in groups:
        label = g[0][1]["label"] if len(g) == 1 else f'{len(g)} jobs'
        di = info("Scheduled on Server", [(j["at"], E(j.get("note", j["label"]))) for _, j in g])
        lane.append(f'<span class=job style="left:{pct(g[0][0])}" data-info="{di}" tabindex=0>{E(label)}</span>')
    for ev in (load_brief() or {}).get("events", []):
        if ev.get("day") == now.date().isoformat() and ev.get("start"):
            a = mins(ev["start"]); b = mins(ev["end"]) if ev.get("end") else a + 60
            lane.append(f'<span class=ev style="left:{pct(a)};width:{pct(max(b - a, 45))}" data-info="{info(ev.get("title", "Event"), [("Starts", ev["start"])])}" tabindex=0>{E(ev.get("title", ""))}</span>')
    parts.append(f'<div class=lane>{"".join(lane)}</div>')
    parts.append('<div class=axis>' + "".join(f'<span style="left:{pct(h * 60)}">{hour_label(h)}</span>' for h in range(0, 24, 3)) + '</div>')
    parts.append(f'<div class=now id=now style="left:{pct(now.hour * 60 + now.minute)}"><i></i></div></div>')
    legend = ('<span class=legend title="How to read the strip"><span><i class=lg-temp></i>temp</span><span><i class=lg-rain></i>rain</span>'
              '<span><i class=lg-day></i>daylight</span><span><i class=lg-mkt></i>market</span><span><i class=lg-job></i>jobs</span><span><i class=lg-now></i>now</span></span>')
    return panel("p-today", "At a Glance", "".join(parts), legend, f'<div class=tape>{"".join(tape)}</div>')

def x_today():
    now = datetime.now()
    w = cached("wx", 1800, weather)["v"]; q = cached("quotes", 900, quotes)["v"] or []
    out = []
    if w:
        hr = w["hourly"]
        cells = "".join(f'<div class=hc{" now" if i == now.hour else ""}><small>{hour_label(i)}</small><b>{hr["temperature_2m"][i]:.0f}°</b>'
                        f'<span>{hr["precipitation_probability"][i] or 0}%</span><em>{WMO.get(hr["weather_code"][i], "")}</em></div>' for i in range(24))
        out.append(f'<h3 class=xh>Today, Hour by Hour</h3><div class=hours24>{cells}</div>')
    if q:
        rows = []
        for t in q:
            cl = t["closes"]; up = t["chg"] >= 0
            rows.append(f'<div class=xmk><div><b>{E(t["label"])}</b> <span class=dim>{E(t["symbol"])}{" · " + E(t["why"]) if t.get("why") else ""}</span></div>'
                        f'{spark(cl, 260, 54, "var(--good)" if cl and cl[-1] >= cl[0] else "var(--bad)")}'
                        f'<div class=mono><b>{t["price"]:,.2f}</b> <span class="{"up" if up else "dn"}">{"+" if up else ""}{t["chg"]:.2f}%</span>'
                        f'<small class=dim> 1-mo {min(cl):,.2f}–{max(cl):,.2f}</small></div></div>')
        out.append('<h3 class=xh>Markets, Last Month</h3>' + "".join(rows))
    sched = "".join(f'<div class=xrow><div><b>{E(j["at"])}</b> {E(j["label"])} <span class=dim>· {E(j.get("note", ""))} · {E(j["days"])}</span></div></div>' for j in sorted(cfg().get("schedule", []), key=lambda j: j["at"]))
    out.append('<h3 class=xh>Server Schedule</h3>' + sched)
    return xwrap("At a Glance, in Full", "xl", "".join(out), f"{now:%A, %B} {now.day}")
