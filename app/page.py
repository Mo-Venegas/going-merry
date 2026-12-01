"""The page shell (fonts, house CSS, static/app.css, the theme) and the building blocks every panel uses."""
import html, os, re, threading
from app.core import CODE, cfg

# ---------- rendering (house style: ../design/DIRECTION.md + app-design-kit) ----------

E = html.escape
HOUSE = os.path.join(CODE, "static", "house.css")
KITFONTS = os.path.join(CODE, "static", "fonts")
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght,SOFT,WONK@0,9..144,400..700,0..100,0..1;1,9..144,400..700,0..100,0..1'
         '&family=Instrument+Sans:wght@400..700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">')
ALMANAC = os.path.join(CODE, "almanac.css")  # Merry's own look (identity); swap this file to restyle
STATIC = os.path.join(CODE, "static")   # app.css and app.js: read per request, like the themes

def static(name):
    with open(os.path.join(STATIC, name)) as f:
        return f.read()

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="19" r="9" style="fill:var(--logo-sun,var(--accent))"/>'      # sun on the horizon
        '<rect x="2" y="19" width="28" height="11" style="fill:var(--bg)"/><path d="M3 19.5h26" style="stroke:var(--text)" stroke-width="1.6" stroke-linecap="round"/>'
        '<path d="M6 23.5h20M10 27h12" style="stroke:var(--text)" stroke-opacity=".45" stroke-width="1.4" stroke-linecap="round"/>'
        '<path d="M16.5 6v12.2M17 7.2c3.6 1.3 5.6 4.2 6 10.3H17z" style="stroke:var(--text);fill:var(--text)" stroke-width="1.2" stroke-linejoin="round"/></svg>')

ICONS = {"/favicon.ico": ("favicon.ico", "image/x-icon"), "/icon.svg": ("merry-icon.svg", "image/svg+xml"),
         "/apple-touch-icon.png": ("merry-icon-180.png", "image/png"), "/icon-192.png": ("merry-icon-192.png", "image/png"),
         "/icon-512.png": ("merry-icon-512.png", "image/png"), "/logo.svg": ("merry-logo.svg", "image/svg+xml")}
THEMES = os.path.join(CODE, "themes")
THEME = threading.local()

def page(title, body, css="", head=""):
    """The HTML shell. css: extra styles after the theme; head: a script that must run before paint."""
    try:
        house = open(HOUSE).read()
    except OSError:
        house = ""
    name = getattr(THEME, "name", "") or cfg().get("theme", "")
    path = os.path.join(THEMES, name + ".css") if re.fullmatch(r"[a-z0-9-]+", name or "") else ALMANAC
    try:
        house_extra = open(path if os.path.exists(path) else ALMANAC).read()
    except OSError:
        house_extra = ""
    return (f'<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
            f'<title>{E(title)}</title><link rel=icon href=/icon.svg type="image/svg+xml"><link rel="alternate icon" href=/favicon.ico>'
            f'<link rel=apple-touch-icon href=/apple-touch-icon.png><meta name=theme-color content="#0d1b28">{FONTS}'
            f'<script>try{{var q=new URLSearchParams(location.search).get("rail");if(q&&/^[1-4]$/.test(q))localStorage.setItem("merryRail",q);var r=localStorage.getItem("merryRail");if(r)document.documentElement.dataset.rail=r}}catch(e){{}}</script><style>{house}{static("app.css")}{house_extra}{css}</style>{head}</head><body>{body}<script>if(/[?&]rail=/.test(location.search)){{const names=["Plank","Handrail","Lean","Varnished"];const d=document.createElement("div");d.id="railpick";d.innerHTML="<span>Rail:</span>"+names.map((n,i)=>`<button data-r=${{i+1}}>${{i+1}} ${{n}}</button>`).join("");document.body.append(d);const cur=()=>document.documentElement.dataset.rail||"3";const mark=()=>d.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.r==cur()));d.onclick=e=>{{const b=e.target.closest("button");if(!b)return;document.documentElement.dataset.rail=b.dataset.r;try{{localStorage.setItem("merryRail",b.dataset.r)}}catch(_){{}}mark()}};mark()}}</script></body></html>')

def panel(cls, title, body, meta="", tools=""):
    """A section. Every section gets an expand button (zoom, per Shneiderman's overview -> zoom -> details)."""
    name = cls.split()[0].removeprefix("p-")
    xp = f'<button class="ib xp" onclick="openX(\'{name}\')" title="Open the full view (Esc closes)" aria-label="Open the full view">⤢</button>'
    if name in ("brief", "needs", "wx", "ship"):
        xp = f'<button class="btn sm mv" onclick="mv(this)" title="Swap this section with the next one you pick">⇄ Swap</button>' + xp
    return (f'<section class="panel {cls}" data-panel="{name}"><header><h2>{title}</h2><span class=meta>{meta}</span>'
            f'<span class=tools>{tools}{xp}</span></header><div class=body>{body}</div></section>')

def info(title, rows=(), text="", acts=""):
    """Popover content for details-on-demand: a title, label/value rows, a sentence, optional action buttons.
    Returned already escaped for a data-info attribute."""
    h = f"<h5>{E(title)}</h5>"
    if rows:
        h += "<dl>" + "".join(f"<dt>{E(k)}</dt><dd>{v}</dd>" for k, v in rows) + "</dl>"
    if text:
        h += f"<p>{text}</p>"
    if acts:
        h += f"<div class=acts>{acts}</div>"
    return E(h, quote=True)

def spark(vals, w=60, h=18, color="var(--chart-line)"):
    if not vals or len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i * w / (len(vals) - 1):.1f},{h - 2 - (v - lo) / rng * (h - 4):.1f}" for i, v in enumerate(vals))
    return f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" aria-hidden="true"><polyline points="{pts}" fill="none" style="stroke:{color}" stroke-width="1.5" stroke-linejoin="round"/></svg>'

def kv(label, value, sub="", state="", data_info=""):
    dot = f'<span class="dot {state}"></span>' if state else ""
    sub = f"<small>{sub}</small>" if sub else ""
    di = f' data-info="{data_info}" tabindex=0' if data_info else ""
    return f'<div class=kv{di}><span class=k>{dot}{E(label)}</span><span class=v>{value}{sub}</span></div>'

def gi(label, main, sub="", data_info="", cls=""):
    di = f' data-info="{data_info}" tabindex=0' if data_info else ""
    return f'<div class="gi {cls}"{di}><small>{label}</small><b>{main}</b><span>{sub}</span></div>'

# ---------- expanded views: each section opens as its own pop-up, sized for its content, with more from the source ----------

def xwrap(title, size, body, sub=""):
    return (f'<div class=xm data-size="{size}"><header><h2>{title}</h2><span class=meta>{sub}</span>'
            f'<button class="ib" onclick="closeX()" aria-label="Close">×</button></header><div class=xbody>{body}</div></div>')
