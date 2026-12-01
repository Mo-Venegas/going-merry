# AI Briefing

Optional. `briefing.py` runs Claude Code headless (`claude -p`) with read-only tools you've connected (mail, calendar) and the
prompt in `briefing-prompt.md`, and writes `data/briefing.json`. Turn on `features.briefing` and set `brief_at`. The prompt
asks Claude to list what it couldn't reach under "gaps", and the page shows them, so a failed tool never looks like a quiet day.
Without it, the page works the same; the Briefing section shows whatever `data/briefing.json` holds.
