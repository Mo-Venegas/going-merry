"""Briefing runs: briefing.py on a Rewrite press and once a day at merry.json's brief_at."""
import os, subprocess, time
from datetime import datetime
from app.core import CODE, _save, cfg, load_brief, load_state

# ---------- briefing runs (a Claude run with the owner's connectors) ----------

def run_brief():
    st = load_state().get("brief_run", {})
    if st.get("running"):
        return
    _save("brief_run", {"running": True, "started": datetime.now().isoformat(timespec="seconds")})
    try:
        out = subprocess.run(["python3", os.path.join(CODE, "briefing.py")], capture_output=True, text=True, timeout=900)
        err = None if out.returncode == 0 else (out.stderr.strip()[-200:] or f"exit {out.returncode}")
    except Exception as e:  # noqa: BLE001
        err = str(e)[:200]
    _save("brief_run", {"running": False, "finished": datetime.now().isoformat(timespec="seconds"), "error": err})

def brief_scheduler():
    """If merry.json has "brief_at": "HH:MM", write the briefing once a day at that time."""
    last = None
    while True:
        at = cfg().get("brief_at")
        now = datetime.now()
        if at and now.strftime("%H:%M") >= at and last != now.date():
            last = now.date()
            if (load_brief() or {}).get("written", "")[:10] != now.date().isoformat():
                run_brief()
        time.sleep(60)
