"""Paths, config, the in-memory cache, web fetches, state and the trusted-network check. Everything imports this."""
import ipaddress, json, os, threading, time
import email.utils
import urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timezone

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # merry/: code, static/, themes/, icon/
HOME = os.environ.get("MERRY_HOME", CODE)      # config/, data/, cache/, out/ (tools/snapshot.py points it at fixtures)
ITEMS = os.path.join(HOME, "data", "items.json")
STATE = os.path.join(HOME, "data", "state.json")
CONFIG = os.path.join(HOME, "config", "merry.json")
CACHEDIR = os.path.join(HOME, "cache")
OUT = os.path.join(HOME, "out")   # out/discord.md: the server's notify-discord.sh reads it here, so it stays
BRIEF = os.path.join(HOME, "data", "briefing.json")
AUDITS = os.environ.get("MERRY_AUDITS", "")
UA = "going-merry/1.0 (personal dashboard; contact via the server)"
LOCK = threading.Lock()
os.environ.setdefault("TZ", "America/New_York"); time.tzset()

def cfg():
    """config/merry.json; on a first run without one, the example beside it (so a fresh copy starts)."""
    for p in (CONFIG, CONFIG.replace("merry.json", "merry.example.json")):
        try:
            with open(p) as f:
                return json.load(f)
        except FileNotFoundError:
            continue
    return {}

def load_items():
    """The Needs You list; a first run with no data/ folder yet is simply an empty list."""
    try:
        with open(ITEMS) as f:
            return json.load(f)
    except FileNotFoundError:
        return []

def save_items(items):
    os.makedirs(os.path.dirname(ITEMS), exist_ok=True)
    tmp = ITEMS + ".tmp"
    with open(tmp, "w") as f:
        json.dump(items, f, indent=2, ensure_ascii=False)
    os.replace(tmp, ITEMS)

def toggle_item(item_id):
    with LOCK:
        items = load_items()
        for it in items:
            if it["id"] == item_id:
                it["done"] = not it.get("done")
                it["done_on"] = date.today().isoformat() if it["done"] else None
        save_items(items)

def load_brief():
    try:
        return json.load(open(BRIEF))
    except (OSError, ValueError):
        return None

# ---------- open data, fetched by Merry itself (cached in memory) ----------

CACHE = {}

# Be gentle with other people's servers (2026-12-01, from the Ops Console review: honour Retry-After, back off, stop after
# repeated busy answers). When a host answers 429 or 503, every fetch to that host waits out a cool-down instead of asking
# again: its Retry-After if it sent one, otherwise 2, 4, 8 … minutes, at most 2 hours. A good answer clears it.
COOL = {}                       # host -> {"until": epoch seconds, "n": busy answers in a row}
COOL_LOCK = threading.Lock()

class Busy(Exception):
    """A host asked us to slow down; nothing was sent."""

def fetch(url, timeout=12):
    host = urllib.parse.urlparse(url).netloc
    with COOL_LOCK:
        c = COOL.get(host)
        if c and c["until"] > time.time():
            raise Busy(f"{host} asked us to slow down; waiting {int(c['until'] - time.time()) // 60 + 1} more min")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if e.code in (429, 503):
            with COOL_LOCK:
                n = COOL.get(host, {}).get("n", 0) + 1
                try:
                    wait = float(e.headers.get("Retry-After") or 0)
                except ValueError:
                    wait = 0
                COOL[host] = {"n": n, "until": time.time() + min(7200, max(wait, 60 * 2 ** n))}
        raise
    with COOL_LOCK:
        COOL.pop(host, None)
    return data

def cached(key, ttl, fn):
    """Return the cached value; refresh in the background once it's older than ttl seconds."""
    ent = CACHE.get(key)
    now = time.time()
    if ent is None:
        try:
            CACHE[key] = {"t": now, "v": fn(), "err": None}
        except Exception as e:  # noqa: BLE001 (any source can fail; show it, don't crash)
            CACHE[key] = {"t": now, "v": None, "err": str(e)[:160]}
        return CACHE[key]
    if now - ent["t"] > ttl and not ent.get("busy"):
        ent["busy"] = True
        def work():
            try:
                v = fn(); CACHE[key] = {"t": time.time(), "v": v, "err": None}
            except Exception as e:  # noqa: BLE001
                ent.update(busy=False, err=str(e)[:160], t=time.time() - ttl + 300)  # retry in 5 min, keep old value
        threading.Thread(target=work, daemon=True).start()
    return ent

def ago(when):
    if not when:
        return ""
    try:
        dt = datetime.fromisoformat(when) if "T" in when[:20] else email.utils.parsedate_to_datetime(when)
    except (ValueError, TypeError):
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    s = (datetime.now(timezone.utc) - dt).total_seconds()
    if s < 3600: return f"{max(1, int(s // 60))}m"
    if s < 86400: return f"{int(s // 3600)}h"
    return f"{int(s // 86400)}d"

def load_state():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}

def _save(key, val):
    with LOCK:
        s = load_state(); s[key] = val
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        tmp = STATE + ".tmp"
        json.dump(s, open(tmp, "w"), indent=2)
        os.replace(tmp, STATE)
# Who may change things (tick, add, edit links…). Defaults are this install's networks; config/merry.json can set
# "trusted_networks" and "proxy_network" (the reverse proxy whose X-Real-IP header is believed) instead.
TRUSTED_DEFAULT = ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "::1/128")
PROXY_DEFAULT = ""   # nginx_network: requests through merry.example.com

def _nets():
    c = cfg()
    try:
        tr = [ipaddress.ip_network(n) for n in c.get("trusted_networks", TRUSTED_DEFAULT)]
        px = ipaddress.ip_network(c["proxy_network"]) if c.get("proxy_network", PROXY_DEFAULT) else None
    except (ValueError, KeyError):
        tr, px = [ipaddress.ip_network(n) for n in TRUSTED_DEFAULT], ipaddress.ip_network(PROXY_DEFAULT)
    return tr, px

def feature(name, default=True):
    """Optional parts of the page, switched in config/merry.json "features" (all on unless set): server (the server
    health panel, header stats and checks), briefing (the AI briefing), crowsnest (watched topics)."""
    return bool((cfg().get("features") or {}).get(name, default))

def client_ip(handler):
    """The real client. Behind NPM, trust its X-Real-IP (NPM sets it from the connection, so it can't be spoofed
    through the proxy). Anything else uses the socket address."""
    peer = ipaddress.ip_address(handler.client_address[0])
    px = _nets()[1]
    if px and peer in px:
        real = handler.headers.get("X-Real-IP", "")
        try:
            return ipaddress.ip_address(real)
        except ValueError:
            return peer
    return peer

def trusted(handler):
    ip = client_ip(handler)
    return any(ip in n for n in _nets()[0])
