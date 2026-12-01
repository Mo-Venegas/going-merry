"""the server's nightly health digest and the weekly capacity history, read from the Local share."""
import glob, os, re, time
from datetime import date, timedelta
from app.core import AUDITS

# ---------- server state (digest, capacity, ssh checks) ----------

def latest_digest():
    files = sorted(glob.glob(f"{AUDITS}/health/digest_*.txt"))
    if not files:
        return None
    path = files[-1]
    txt = open(path, errors="replace").read()
    def grab(pat, default="?"):
        m = re.search(pat, txt)
        return m.group(1).strip() if m else default
    d = {
        "file": os.path.basename(path),
        "age_h": (time.time() - os.path.getmtime(path)) / 3600,
        "overall": grab(r"OVERALL:\s*(\S+)"),
        "pool_state": grab(r"ZFS East-Blue: state=(\S+)"),
        "cap": grab(r"ZFS East-Blue: .*?cap=(\d+%)"),
        "free": grab(r"cap=\d+% \(([^)]+) free\)"),
        "scrub": grab(r"scrub=(\S+)"),
        "smart": grab(r"SMART: (.*)"),
        "temps": grab(r"Drive temps: (.*)"),
        "running": grab(r"Running: (\d+)"),
        "down": grab(r"Down: ([^ ]+(?: [^ ]+)*?)\s+Unhealthy"),
        "unhealthy": grab(r"Unhealthy: (\S+)"),
        "ram": grab(r"RAM: ([^S]+?)\s+Swap"),
        "swap": grab(r"Swap: (\S+ / \S+)"),
        "apt": grab(r"Pending apt updates: (.*)"),
        "logs": grab(r"(kernel_err=.*)"),
        "behind": grab(r"Images older than 180 days: (.*)", ""),
        "uptime": grab(r"Uptime: (.*)"),
        "generated": grab(r"Generated: (.*)"),
    }
    m = re.search(r"system_err=(\d+)", txt)
    d["system_err"] = int(m.group(1)) if m else None
    d["makino_err"] = sum(int(n) for n in re.findall(r"^\s*(\d+)x the dev box:", txt, re.M))
    return d

def capacity():
    pts = []
    try:
        for line in open(f"{AUDITS}/weekly/capacity-history.txt"):
            m = re.match(r"(\d{4}-\d\d-\d\d) cap=\d+% used=([\d.]+)T free=([\d.]+)T", line)
            if m:
                used, free = float(m[2]), float(m[3])
                pts.append((date.fromisoformat(m[1]), 100 * used / (used + free), used + free))
    except OSError:
        return None
    if len(pts) < 3:
        return {"pts": pts, "eta": None}
    # Linear fit over the last 120 days. Growth comes in steps (bulk adds), so this is rough.
    recent = [p for p in pts if (pts[-1][0] - p[0]).days <= 120] or pts
    xs = [(p[0] - recent[0][0]).days for p in recent]
    ys = [p[1] for p in recent]
    n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
    var = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var if var else 0
    eta = None
    if slope > 0:
        days_left = (80 - pts[-1][1]) / slope
        eta = pts[-1][0] + timedelta(days=max(0, days_left))
    return {"pts": pts, "slope_wk": slope * 7, "eta": eta, "window": (recent[0][0], pts[-1][0])}
