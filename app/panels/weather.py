"""Weather panel and its full view."""
from datetime import date, datetime
from app.core import cached, cfg
from app.page import E, info, panel, xwrap
from app.sources.weather import WMO, nws_alerts, weather

def x_wx():
    c = cfg()["location"]
    w = cached("wx", 1800, weather)["v"]
    if not w:
        return xwrap("Weather", "lg", '<div class=empty>Weather unavailable.</div>')
    hr, dy, cur = w["hourly"], w["daily"], w["current"]
    i0 = next((i for i, t in enumerate(hr["time"]) if t[:13] >= cur["time"][:13]), 0)
    idx = list(range(i0, min(i0 + 48, len(hr["time"]))))
    temps = [hr["temperature_2m"][i] for i in idx]; rain = [hr["precipitation_probability"][i] or 0 for i in idx]
    lo, hi = min(temps), max(temps); W, H = 960, 180
    X = lambda k: 20 + k * (W - 40) / max(1, len(idx) - 1); Y = lambda t: 20 + (hi - t) / ((hi - lo) or 1) * (H - 60)
    path = " ".join(f"{'M' if k == 0 else 'L'}{X(k):.1f},{Y(t):.1f}" for k, t in enumerate(temps))
    bars = "".join(f'<rect x="{X(k) - 7:.1f}" y="{H - 20 - p * .5:.1f}" width="14" height="{p * .5:.1f}" style="fill:var(--sky)" fill-opacity=".4"/>' for k, p in enumerate(rain) if p)
    labels = "".join(f'<text x="{X(k):.1f}" y="{Y(t) - 8:.1f}" text-anchor="middle">{t:.0f}°</text>' for k, t in enumerate(temps) if k % 3 == 0)
    hours = "".join(f'<text x="{X(k):.1f}" y="{H - 4}" text-anchor="middle" class=hx>{datetime.fromisoformat(hr["time"][i]).strftime("%-I%p").lower()}</text>' for k, i in enumerate(idx) if k % 3 == 0)
    days_lines = "".join(f'<line x1="{X(k):.1f}" x2="{X(k):.1f}" y1="10" y2="{H - 18}" stroke="currentColor" stroke-opacity=".18" stroke-dasharray="3 4"/>'
                         f'<text x="{X(k) + 4:.1f}" y="14" class=hx>{datetime.fromisoformat(hr["time"][i]):%a}</text>' for k, i in enumerate(idx) if hr["time"][i].endswith("T00:00"))
    chart = (f'<svg class=xchart viewBox="0 0 {W} {H}" width="100%">{days_lines}{bars}<path d="{path}" fill="none" style="stroke:var(--chart-line)" stroke-width="2.2"/>'
             f'{labels}{hours}</svg>')
    rows = []
    for i in range(len(dy["time"])):
        d = date.fromisoformat(dy["time"][i])
        g = lambda k, dflt=0: (dy.get(k) or [dflt] * 9)[i] if dy.get(k) and dy[k][i] is not None else dflt
        rows.append(f'<tr><th>{"Today" if i == 0 else d.strftime("%a %b %-d")}</th><td>{WMO.get(dy["weather_code"][i], "")}</td><td>{dy["temperature_2m_max"][i]:.0f}° / {dy["temperature_2m_min"][i]:.0f}°</td>'
                    f'<td>{dy["precipitation_probability_max"][i] or 0}%</td><td>{g("precipitation_sum"):.2f} in</td><td>{g("wind_speed_10m_max"):.0f} mph</td><td>{g("uv_index_max"):.0f}</td>'
                    f'<td>{datetime.fromisoformat(dy["sunrise"][i]):%-I:%M} / {datetime.fromisoformat(dy["sunset"][i]):%-I:%M}</td></tr>')
    alerts = cached("nws", 900, nws_alerts)["v"] or []
    al = "".join(f'<div class=xalert><b>{E(a["event"])}</b> {E(a["headline"])}<p>{E(a["desc"])}</p></div>' for a in alerts) or '<div class=dim>No active National Weather Service alerts.</div>'
    links = (f'<a class="btn sm" href="https://forecast.weather.gov/MapClick.php?lat={c["lat"]}&lon={c["lon"]}" target=_blank rel=noopener>NWS Forecast ⧉</a> '
             f'<a class="btn sm" href="https://radar.weather.gov/?settings=v1_" target=_blank rel=noopener>Radar ⧉</a> '
             f'<a class="btn sm" href="https://www.windy.com/{c["lat"]}/{c["lon"]}" target=_blank rel=noopener>Windy ⧉</a>')
    body = (f'<div class=wx><div class=deg>{cur["temperature_2m"]:.0f}°</div><div class=what><b>{WMO.get(cur["weather_code"], "")}</b>'
            f'feels {cur["apparent_temperature"]:.0f}° · {cur["relative_humidity_2m"]}% humid · wind {cur["wind_speed_10m"]:.0f} mph</div><div style="margin-left:auto">{links}</div></div>'
            f'<h3 class=xh>Next 48 Hours</h3>{chart}<h3 class=xh>Alerts</h3>{al}<h3 class=xh>The Week</h3>'
            f'<table class=xt><tr><th></th><th>Sky</th><th>High / low</th><th>Rain</th><th>Total</th><th>Wind</th><th>UV</th><th>Sun</th></tr>{"".join(rows)}</table>')
    return xwrap(f"Weather · {E(c['name'])}", "lg", body, "Open-Meteo + National Weather Service")

def p_weather():
    c = cfg()["location"]
    ent = cached("wx", 1800, weather)
    w = ent["v"]
    if not w:
        return panel("p-wx", "Weather", f'<div class=empty>Weather unavailable: {E(ent.get("err") or "")}</div>', E(c["name"]))
    cur, dy = w["current"], w["daily"]
    lo_all, hi_all = min(dy["temperature_2m_min"]), max(dy["temperature_2m_max"])
    g = lambda k, i, d="?": (dy.get(k) or [d] * 9)[i] if dy.get(k) and dy[k][i] is not None else d
    days = []
    for i in range(min(6, len(dy["time"]))):
        d = date.fromisoformat(dy["time"][i])
        lo, hi = dy["temperature_2m_min"][i], dy["temperature_2m_max"][i]
        left = (lo - lo_all) / ((hi_all - lo_all) or 1) * 100
        width = max(6, (hi - lo) / ((hi_all - lo_all) or 1) * 100)
        sr = datetime.fromisoformat(dy["sunrise"][i]).strftime("%-I:%M %p"); ss = datetime.fromisoformat(dy["sunset"][i]).strftime("%-I:%M %p")
        di = info(("Today, " if i == 0 else "") + d.strftime("%A %b %-d"), [
            ("Sky", WMO.get(dy["weather_code"][i], "?")), ("High / Low", f"{hi:.0f}° / {lo:.0f}°F"),
            ("Chance of Rain", f'{dy["precipitation_probability_max"][i] or 0}%'),
            ("Rain Total", f'{g("precipitation_sum", i, 0):.2f} in'), ("Wind, Max", f'{g("wind_speed_10m_max", i, 0):.0f} mph'),
            ("UV index, max", f'{g("uv_index_max", i, 0):.0f}'), ("Sunrise / Sunset", f"{sr} / {ss}")],
            "Daily forecast from Open-Meteo for " + E(c["name"]) + ".")
        days.append(f'<div class=day5 data-info="{di}" tabindex=0><b>{"Today" if i == 0 else d.strftime("%a")}</b><span class=c>{WMO.get(dy["weather_code"][i], "")}</span>'
                    f'<span class=p>{dy["precipitation_probability_max"][i] or 0}%</span><span class=lo>{lo:.0f}°</span>'
                    f'<span class=rng><i style="left:{left:.0f}%;width:{width:.0f}%"></i></span><span class=hi>{hi:.0f}°</span></div>')
    di = info("Right Now", [("Temperature", f'{cur["temperature_2m"]:.0f}°F'), ("Feels Like", f'{cur["apparent_temperature"]:.0f}°F'),
                            ("Humidity", f'{cur["relative_humidity_2m"]}%'), ("Wind", f'{cur["wind_speed_10m"]:.0f} mph'),
                            ("Sky", WMO.get(cur["weather_code"], "?"))], "Current conditions, refreshed every 30 min.")
    body = (f'<div class=wx data-info="{di}" tabindex=0><div class=deg>{cur["temperature_2m"]:.0f}°</div><div class=what><b>{WMO.get(cur["weather_code"], "")}</b>'
            f'feels {cur["apparent_temperature"]:.0f}° · {cur["relative_humidity_2m"]}% humid · wind {cur["wind_speed_10m"]:.0f} mph</div></div>'
            f'<div style="margin-top:8px">{"".join(days)}</div>')
    return panel("p-wx", "Weather", body, E(c["name"]))
