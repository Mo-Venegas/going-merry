"""Server: the server panel, the header status line, and its full view."""
import glob
from app.core import AUDITS, load_items, load_state
from app.page import E, info, kv, panel, spark, xwrap
from app.sources.digest import capacity, latest_digest

def x_ship():
    d = latest_digest(); cap = capacity(); st = load_state()
    try:
        files = sorted(glob.glob(f"{AUDITS}/health/digest_*.txt"))
        text = open(files[-1], errors="replace").read() if files else ""
    except OSError:
        text = ""
    big = ""
    if cap and cap.get("pts"):
        p = cap["pts"]; W, H = 960, 170
        lo, hi = 40, 90
        X = lambda k: 40 + k * (W - 60) / max(1, len(p) - 1); Y = lambda v: 10 + (hi - v) / (hi - lo) * (H - 30)
        line = " ".join(f"{'M' if k == 0 else 'L'}{X(k):.1f},{Y(v[1]):.1f}" for k, v in enumerate(p))
        grid = "".join(f'<line x1="40" x2="{W - 20}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="currentColor" stroke-opacity="{.5 if v == 80 else .12}" {"stroke-dasharray=\"5 4\"" if v == 80 else ""}/><text x="34" y="{Y(v) + 4:.1f}" text-anchor="end" class=hx>{v}%</text>' for v in (50, 60, 70, 80, 90))
        ticks = "".join(f'<text x="{X(k):.1f}" y="{H - 2}" text-anchor="middle" class=hx>{v[0]:%b %-d}</text>' for k, v in enumerate(p) if k % max(1, len(p) // 6) == 0)
        big = (f'<h3 class=xh>Pool East-Blue, Weekly</h3><svg class=xchart viewBox="0 0 {W} {H}" width="100%">{grid}<path d="{line}" fill="none" style="stroke:var(--accent)" stroke-width="2.4"/>{ticks}</svg>'
               f'<div class=dim style="font-size:12px">About {cap["slope_wk"]:.1f} points a week; 80% around {cap["eta"]:%B %Y} if it keeps that pace.</div>' if cap.get("eta") else "")
    er, ro = st.get("errors", {}), st.get("readonly", {})
    checks = (f'<dl class=xdl><dt>Errors, 24 h</dt><dd>{er.get("count", "?")} (checked {E(er.get("checked", "?"))}, hourly)</dd>'
              f'<dt>Claude can write</dt><dd>{ro.get("writable", "?")} (checked {E(ro.get("checked", "?"))}, every 12 h)</dd></dl>'
              '<div class=acts style="margin-top:8px"><button class="btn sm" data-act=recheck>Recheck Now</button></div>')
    links = "".join(f'<a class="btn sm" href="{u}" target=_blank rel=noopener>{n} ⧉</a> ' for n, u in [
        ("Netdata", "https://app.example.com"), ("Uptime Kuma", "https://app.example.com"),
        ("Dozzle Logs", "https://app.example.com"), ("Homarr", "https://app.example.com"),
        ("Server Docs", "https://app.example.com/books/the server-configuration-reference")])
    body = (f'<div class=acts style="margin-bottom:10px">{links}</div>{big}<h3 class=xh>Claude\'s Checks</h3>{checks}'
            f'<h3 class=xh>Last Night\'s Digest{" (" + E(d["generated"]) + ")" if d else ""}</h3><pre class=xpre>{E(text)}</pre>')
    return xwrap("Server", "lg", body, "the full digest, not the summary")

def p_ship(d, cap, st):
    ro, er = st.get("readonly", {}), st.get("errors", {})
    rows = []
    recheck = '<button class="btn sm" data-act=recheck>Recheck Now</button>'
    if cap and cap.get("pts") and cap.get("eta"):
        p = cap["pts"]
        di = info("Pool East-Blue", [("Full", f'{p[-1][1]:.1f}%'), ("Size", f'{p[-1][2]:.1f} TB'), ("Growth", f'about {cap["slope_wk"]:.1f} points a week'),
                                    ("Reaches 80%", f'{cap["eta"]:%B %Y} (rough)'), ("Samples", f'{len(p)} weekly, {p[0][0]:%b %d} – {p[-1][0]:%b %d}')],
                  "Past 80% full, ZFS starts slowing down. Growth comes in steps (big ROM or media adds), so the date is a guide, not a promise.")
        rows.append(f'<div class=shipcap data-info="{di}" tabindex=0><div><b>{p[-1][1]:.0f}%</b><small>pool · 80% ≈ {cap["eta"]:%b %Y}</small></div>'
                    f'{spark([x[1] for x in p], 130, 34)}</div>')
    if d:
        rows.append(kv("Digest", E(d["overall"]), f'{d["age_h"]:.0f} h old', "good" if d["overall"] == "OK" and d["age_h"] < 26 else "warn",
                       info("Nightly Health Digest", [("Verdict", E(d["overall"])), ("Written", E(d["generated"])), ("Uptime", E(d["uptime"])),
                                                     ("Falling behind", E(d.get("behind") or "nothing"))],
                            "Root's cron runs health-digest.sh at 02:45; the Discord bot posts it to Discord at 03:00. OK means nothing tripped a threshold.")))
        rows.append(kv("Disks", "PASSED" if "FAILED" not in d["smart"] else "CHECK", "", "good" if "FAILED" not in d["smart"] else "bad",
                       info("Disks", [("SMART", E(d["smart"])), ("Temperatures", E(d["temps"]))],
                            "SMART is each drive's own health self-check. Temperatures under about 45°C are comfortable; the digest flags 55°C.")))
        rows.append(kv("Containers", f'{E(d["running"])} up', "", "good" if d["down"] == "none" else "warn",
                       info("Docker Containers", [("Running", E(d["running"])), ("Down", E(d["down"])), ("Unhealthy", E(d["unhealthy"]))],
                            "Containers stopped on purpose (Plex, Pi-hole, Hermes, Odysseus) aren't counted as down.")))
    if er.get("count") is not None:
        rows.append(kv("Errors, 24 h", str(er["count"]), "", "good" if er["count"] == 0 else "warn",
                       info("System Log Errors", [("Count", str(er["count"])), ("Checked", E(er.get("checked", "")))],
                            "Error-level lines in the server's journal over the last 24 h, leaving out the dev box's own SSH login noise. Rechecked every hour.", recheck)))
    if ro.get("writable") is not None:
        rows.append(kv("Claude can write", str(ro["writable"]), "", "good" if ro["writable"] == 0 else "bad",
                       info("Read-only Check", [("Writable items", str(ro["writable"])), ("Checked", E(ro.get("checked", "")))],
                            "How many files under your home and Docker folders the read-only claude account could change. Should be 0; "
                            "if it isn't, the details are in Needs You. Scanned every 12 h (takes a few minutes).", recheck)))
    if d:
        rows.append(kv("Updates", E(d["apt"].split(" (")[0]), "", "",
                       info("Pending Updates", [("Ubuntu packages", E(d["apt"]))], "Security updates would flip the digest to ATTENTION. Run them when convenient: sudo apt upgrade.")))
    return panel("p-ship", "Server", "".join(rows), f'{E(d["uptime"].split(",")[0])} up' if d else "")

def p_stat(d, st):
    er, ro = st.get("errors", {}), st.get("readonly", {})
    n_open = sum(not i.get("done") for i in load_items())
    stat = []
    if d:
        stat.append(f'<span class="{"" if d["overall"] == "OK" else "bad"}">the server <b>{E(d["overall"])}</b></span>')
    if er.get("count") is not None:
        stat.append(f'<span class="{"" if er["count"] == 0 else "bad"}">errors <b>{er["count"]}</b></span>')
    # the storage pool's fill (replaced "writable", the owner 2026-11-20: "I don't care how much is writeable at this point");
    # red from 80%, the line the capacity panel plans to
    try:
        from app.sources.digest import capacity
        cap = capacity()
        if cap and cap.get("pts"):
            pct = cap["pts"][-1][1]
            stat.append(f'<span class="{"bad" if pct >= 80 else ""}" title="Pool East-Blue, from the weekly capacity check">pool <b>{pct:.0f}%</b></span>')
    except Exception:
        pass
    stat.append(f'<span>need you <b>{n_open}</b></span>')
    return f'<div class=stat data-panel=stat>{"".join(stat)}</div>'
