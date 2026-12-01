#!/usr/bin/env python3
"""Going Merry: the owner's one-page morning screen. Entry point and routes; the app lives in app/.

Stdlib only. Serves on 0.0.0.0:8700 (the dev box preview range, LAN + Tailscale only).
  app/core.py      paths, config, cache, fetch, state, trusted()
  app/page.py      page shell and panel building blocks; static/app.css + app.js hold the CSS and the page script
  app/home.py      the front page; app/panels/ one file per section; app/sources/ the data (weather, markets,
                   feeds, digest, ssh checks); app/extras/ the owner's feed extras; app/brief/ briefing runs (briefing.py)
  config/merry.json, data/ (items.json, briefing.json, state.json), cache/, out/discord.md (the Discord bot's input)
Check every change with tools/snapshot.py. Started from ~/.autostart in tmux window "merry" (restart loop).
"""
import json, os, re, threading
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from app.core import CODE, LOCK, _save, cached, cfg, feature, load_items, load_state, save_items, toggle_item, trusted
from app.page import E, ICONS, KITFONTS, THEME, page
from app.brief.runs import brief_scheduler, run_brief
from app.home import EXPAND, render, render_panel
from app import linkstore
from app.links import ICONDIR, REQ as LINKREQ, edit_data, render_links, render_main, settings as link_settings
from app.panels.feed import feed_links
from app.panels.needs import needs_text
from app.sources.checks import checker_loop, errors_check, readonly_check
from app.sources.feeds import feed_warmer
from app import outpost
from app.sources.markets import quotes
from app.sources.weather import weather

PORT = int(os.environ.get("MERRY_PORT", "8700"))

BRIEF_COOLDOWN = 900  # seconds between Rewrite presses (each one is a Claude run)

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = urlparse(self.path).path
        LINKREQ.trusted = trusted(self)       # private links show only on the LAN or Tailscale
        try:
            if p == "/":
                THEME.name = parse_qs(urlparse(self.path).query).get("theme", [""])[0]
                self._send(200, render())
            elif p == "/links":
                q = parse_qs(urlparse(self.path).query)
                THEME.name = q.get("theme", [""])[0]
                self._send(200, render_links())
            elif p == "/api/outpost":          # Outpost (watched topics): home or Tailscale only, they're personal
                if not trusted(self) or not feature("crowsnest"):
                    self._json(403, {"error": "home or Tailscale only"})
                else:
                    self._json(200, outpost.state())
            elif p.startswith("/api/links"):
                self._links_get(p)
            elif re.fullmatch(r"/icons/[a-z0-9-]+\.(png|svg|webp|jpg|ico|gif)", p):   # link icons (data/icons; uploads since P2b)
                f = os.path.join(ICONDIR, p.rsplit("/", 1)[1])
                if not os.path.exists(f):
                    self._send(404, "")
                else:
                    data = open(f, "rb").read()
                    ext = f.rsplit(".", 1)[1]
                    ctype = {"svg": "image/svg+xml", "jpg": "image/jpeg", "ico": "image/x-icon"}.get(ext, "image/" + ext)
                    self.send_response(200); self.send_header("Content-Type", ctype)
                    self.send_header("Cache-Control", "max-age=86400"); self.send_header("Content-Length", str(len(data)))
                    self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")   # uploaded SVGs can't run script
                    self.end_headers(); self.wfile.write(data)
            elif p.startswith("/fonts/") and p.endswith(".woff2") and "/" not in p[7:]:
                data = open(os.path.join(KITFONTS, p[7:]), "rb").read()
                self.send_response(200); self.send_header("Content-Type", "font/woff2")
                self.send_header("Cache-Control", "max-age=604800"); self.send_header("Content-Length", str(len(data)))
                self.end_headers(); self.wfile.write(data)
            elif re.fullmatch(r"/appicon/[a-z0-9-]+\.(png|svg)", p):   # Launch menu icons (copies of Heimdall's)
                f = os.path.join(CODE, "icon", "apps", p.rsplit("/", 1)[1])
                if not os.path.exists(f):
                    self._send(404, "")
                else:
                    data = open(f, "rb").read()
                    self.send_response(200); self.send_header("Content-Type", "image/svg+xml" if f.endswith(".svg") else "image/png")
                    self.send_header("Cache-Control", "max-age=604800"); self.send_header("Content-Length", str(len(data)))
                    self.end_headers(); self.wfile.write(data)
            elif p in ICONS:   # the Merry icon: browser tab, home screen, and downloadable copies (icon/)
                data = open(os.path.join(CODE, "icon", ICONS[p][0]), "rb").read()
                self.send_response(200); self.send_header("Content-Type", ICONS[p][1])
                self.send_header("Cache-Control", "max-age=86400"); self.send_header("Content-Length", str(len(data)))
                self.end_headers(); self.wfile.write(data)
            elif p == "/api/panel":
                html_ = render_panel(parse_qs(urlparse(self.path).query).get("name", [""])[0])
                self._send(200 if html_ else 404, html_ or "")
            elif p == "/api/expand":
                fn = EXPAND.get(parse_qs(urlparse(self.path).query).get("name", [""])[0])
                self._send(200 if fn else 404, fn() if fn else "")
            elif p == "/api/feedlinks":
                self._send(200, json.dumps(feed_links()), "application/json")
            elif p == "/needs.txt":
                q = parse_qs(urlparse(self.path).query)
                body = needs_text(details=q.get("details", ["next"])[0], done=q.get("done", ["0"])[0] == "1").encode()
                self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(body)))
                if q.get("dl", ["0"])[0] == "1":
                    self.send_header("Content-Disposition", f'attachment; filename="needs-you-{date.today().isoformat()}.txt"')
                self.end_headers(); self.wfile.write(body)
            elif p == "/api/items":
                self._send(200, json.dumps(load_items()), "application/json")
            elif p == "/api/config":
                self._send(200, json.dumps(cfg(), indent=2), "application/json")
            elif p == "/api/brief":
                self._send(200, json.dumps(load_state().get("brief_run", {})), "application/json")
            else:
                self._send(404, page("Not found", "<main class=page><h1>Not found</h1><a href='/'>Going Merry</a></main>"))
        except Exception as e:  # noqa: BLE001 (show the error rather than a blank page)
            self._send(500, page("Error", f"<main class=page><h1>Merry error</h1><code>{E(repr(e))}</code></main>"))

    def _json(self, code, obj, extra=None):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _links_state(self, doc):
        """What edit mode swaps in after a change: its data and the page's links part."""
        return {"data": edit_data(doc), "html": render_main(doc, link_settings())}

    def _links_get(self, p):
        """Edit mode's reads (P2b). LAN or Tailscale only: they include private links."""
        if not trusted(self):
            self._json(403, {"error": "edit mode only from home or Tailscale"}); return
        q = parse_qs(urlparse(self.path).query)
        if p == "/api/links":
            self._json(200, self._links_state(linkstore.load()))
        elif p == "/api/links/history":
            self._json(200, linkstore.history())
        elif p == "/api/links/export":
            self._json(200, linkstore.load(), {"Content-Disposition": f'attachment; filename="merry-links-{date.today().isoformat()}.json"'})
        elif p == "/api/links/lookup":
            try:
                self._json(200, linkstore.lookup(q.get("url", [""])[0]))
            except linkstore.Bad as e:
                self._json(400, {"error": str(e)})
        else:
            self._json(404, {})

    def _links_post(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 4 * 1024 * 1024:
            self._json(413, {"error": "Too big (4 MB at most)"}); return
        try:
            a = json.loads(self.rfile.read(n) or b"{}")
            doc, note = linkstore.apply(a if isinstance(a, dict) else {})
        except linkstore.Conflict:
            self._json(409, {"error": "Changed in another tab or device, so the page was refreshed. Try again.",
                             **self._links_state(linkstore.load())}); return
        except (linkstore.Bad, ValueError) as e:
            self._json(400, {"error": str(e) or "That didn't work", **self._links_state(linkstore.load())}); return   # fresh state, so the page undoes what it showed
        self._json(200, {"note": note, **self._links_state(doc)})

    def do_HEAD(self):
        """Uptime monitors and `curl -I` use HEAD: answer 200 with headers only."""
        self.send_response(200 if urlparse(self.path).path in ("/", "/links") else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

    def do_POST(self):
        u = urlparse(self.path)
        # Actions (tick, Rewrite, recheck) only from home LAN or Tailscale; the public URL is view-only.
        if not trusted(self):
            self._send(403, '{"error": "actions only from home or Tailscale"}', "application/json")
            return
        LINKREQ.trusted = True
        if u.path == "/api/outpost":
            try:
                a = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0) or 0) or b"{}")
                self._json(200, {**outpost.post(a), "state": outpost.state()})
            except ValueError as e:
                self._json(400, {"error": str(e)})
            return
        if u.path == "/api/links":       # links edit mode (P2b): add, edit, delete, undo, settings, import
            self._links_post(); return
        if u.path == "/api/brief":
            fin = load_state().get("brief_run", {}).get("finished") or load_state().get("brief_run", {}).get("started")
            try:
                if fin and (datetime.now() - datetime.fromisoformat(fin)).total_seconds() < BRIEF_COOLDOWN:
                    self._send(429, '{"error": "rewritten in the last 15 min"}', "application/json")
                    return
            except ValueError:
                pass
        if u.path == "/api/toggle":
            toggle_item(parse_qs(u.query).get("id", [""])[0])
            self._send(200, "{}", "application/json")
        elif u.path == "/api/brief":
            threading.Thread(target=run_brief, daemon=True).start()
            self._send(202, "{}", "application/json")
        elif u.path == "/api/add":
            q = parse_qs(u.query)
            title = (q.get("title", [""])[0] or "").strip()[:140]
            group = q.get("group", ["Life"])[0]
            if not title or group not in ("Decide", "Server", "Life"):
                self._send(400, "{}", "application/json"); return
            with LOCK:
                items = load_items()
                base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:28] or "item"
                iid, n = base, 2
                while any(i["id"] == iid for i in items):
                    iid, n = f"{base}-{n}", n + 1
                items.append({"id": iid, "group": group, "title": title, "detail": E(q.get("detail", [""])[0][:600]),
                              "source": (q.get("source", ["Merry"])[0] or "Merry")[:40], "asof": date.today().isoformat(), "done": False})
                save_items(items)
            self._send(200, json.dumps({"id": iid}), "application/json")
        elif u.path == "/api/recheck":
            threading.Thread(target=errors_check, daemon=True).start()
            threading.Thread(target=readonly_check, daemon=True).start()
            self._send(202, "{}", "application/json")
        else:
            self._send(404, "{}", "application/json")

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    s = load_state().get("brief_run", {})
    if s.get("running"):
        _save("brief_run", {**s, "running": False, "error": "interrupted by a restart"})
    if feature("server"):
        threading.Thread(target=checker_loop, daemon=True).start()
    if feature("briefing"):
        threading.Thread(target=brief_scheduler, daemon=True).start()
    threading.Thread(target=feed_warmer, daemon=True).start()
    if feature("crowsnest"):
        threading.Thread(target=outpost.loop, daemon=True).start()
    for key, fn in (("wx", weather), ("quotes", quotes)):
        threading.Thread(target=lambda k=key, f=fn: cached(k, 1800, f), daemon=True).start()
    print(f"Going Merry on http://0.0.0.0:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
