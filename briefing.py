#!/usr/bin/env python3
"""Write data/briefing.json: one headless Claude run with read-only connector tools.

Run by Going Merry (the Refresh button, or daily at config/merry.json "brief_at"), or by hand:
    python3 briefing.py
Tools are limited to reads; anything else is refused in -p mode.
"""
import glob, json, os, shutil, subprocess, sys, time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("TZ", "America/New_York"); time.tzset()
TOOLS = ",".join([
    "Read",
    "mcp__claude_ai_Gmail__search_threads", "mcp__claude_ai_Gmail__get_thread",
    "mcp__claude_ai_Google_Calendar__list_events", "mcp__claude_ai_Google_Calendar__list_calendars",
    "mcp__bookstack__get_recent_changes", "mcp__bookstack__get_page", "mcp__bookstack__search_pages",
])

# Housekeeping (2026-11-08, the owner: "rotate stuff for a good amount of versions"). Runs before every briefing,
# so it happens nightly even if the Claude call fails.
KEEP_TRANSCRIPTS = 30          # each headless run leaves a ~0.5 MB transcript in ~/.claude/projects
LOG_MAX, LOG_KEEP = 1 << 20, 3 # merry.log: at 1 MB, copy to merry.log.1 (.2, .3) and empty it
MARKER = b"Going Merry, his one-page dashboard"   # first line of briefing-prompt.md; marks our transcripts

def housekeeping():
    proj = os.path.expanduser("~/.claude/projects/" + HERE.replace("/", "-"))
    ours = []
    for f in glob.glob(os.path.join(proj, "*.jsonl")):
        try:
            with open(f, "rb") as fh:
                if MARKER in fh.read(8192):   # the prompt is near the top; interactive chats aren't touched
                    ours.append(f)
        except OSError:
            pass
    for f in sorted(ours, key=os.path.getmtime, reverse=True)[KEEP_TRANSCRIPTS:]:
        try:
            os.remove(f)
            shutil.rmtree(f[:-6], ignore_errors=True)   # a run's side folder, if Claude made one
        except OSError:
            pass
    log = os.path.join(HERE, "merry.log")
    try:
        if os.path.getsize(log) > LOG_MAX:
            for i in range(LOG_KEEP - 1, 0, -1):
                if os.path.exists(f"{log}.{i}"):
                    os.replace(f"{log}.{i}", f"{log}.{i + 1}")
            shutil.copy2(log, log + ".1")
            os.truncate(log, 0)   # server.py appends (>>), so emptying in place is safe
    except OSError:
        pass

def main():
    if not os.environ.get("BRIEF_OUT"):
        housekeeping()
    now = datetime.now().astimezone()
    prompt = open(os.path.join(HERE, "briefing-prompt.md")).read()
    prompt = (prompt.replace("{today}", now.strftime("%A %B %d, %Y")).replace("{now}", now.strftime("%-I:%M %p"))
                    .replace("{now_iso}", now.isoformat(timespec="minutes")))
    conf = json.load(open(os.path.join(HERE, "config", "merry.json")))
    # Trial runs (2026-11-16): BRIEF_MODEL / BRIEF_EFFORT override the config, and BRIEF_OUT writes the result to
    # that file instead of briefing.json, leaving the live briefing and out/discord.md (the Discord bot's input) untouched.
    model = os.environ.get("BRIEF_MODEL") or conf.get("brief_model")
    effort = os.environ.get("BRIEF_EFFORT") or conf.get("brief_effort")
    trial = os.environ.get("BRIEF_OUT")
    cmd = (["claude", "-p", prompt, "--allowedTools", TOOLS, "--output-format", "json"]
           + (["--model", model] if model else []) + (["--effort", effort] if effort else []))
    t0 = time.time()
    out = subprocess.run(cmd,
                         capture_output=True, text=True, timeout=840, cwd=HERE)
    res = None
    try:
        res = json.loads(out.stdout)
        text, usage = res.get("result", ""), res.get("usage", {})
    except ValueError:
        text, usage = out.stdout.strip(), {}
    a, b = text.find("{"), text.rfind("}")
    if out.returncode != 0 or a < 0:
        sys.exit(f"claude failed (exit {out.returncode}): {(out.stderr or text)[-300:]}")
    data = json.loads(text[a:b + 1])
    data["written"] = now.isoformat(timespec="minutes")
    data["usage"] = {k: usage.get(k) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    data["model"] = model or "default"
    if effort:
        data["effort"] = effort
    data["seconds"] = round(time.time() - t0)
    data["cost_usd"] = res.get("total_cost_usd") if isinstance(res, dict) else None
    data["turns"] = res.get("num_turns") if isinstance(res, dict) else None
    if trial:
        with open(trial, "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print("trial written:", trial, "|", data.get("headline", ""))
        return
    tmp = os.path.join(HERE, "data", "briefing.json.tmp")
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, os.path.join(HERE, "data", "briefing.json"))
    write_discord(data)
    print("briefing.json written:", data.get("headline", ""))

def write_discord(data):
    """out/discord.md: the same briefing as plain Discord markdown. the server's notify-discord.sh (daily mode
    only) adds it to the digest as a PERSONAL section, so Groq rewrites it in the Discord bot's voice and does see these
    one-line summaries. It's skipped if the file is over 6 h old (see HOST-STEPS.md A)."""
    lines = ["**From the dev box** · " + (data.get("headline") or "")]
    for sec in data.get("sections", []):
        if not sec.get("items"):
            continue
        lines.append(f"__{sec.get('title', '')}__")
        for it in sec["items"]:
            t = (f"**{it['bold']}** " if it.get("bold") else "") + it.get("text", "")
            lines.append(f"- {t}" + (f" ([open](<{it['link']}>))" if it.get("link") else ""))  # Discord masked link, no embed
    text = "\n".join(lines)[:1500]
    tmp = os.path.join(HERE, "out", "discord.md.tmp")
    with open(tmp, "w") as f:
        f.write(text + "\n")
    os.replace(tmp, os.path.join(HERE, "out", "discord.md"))

if __name__ == "__main__":
    main()
