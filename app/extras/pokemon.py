"""Pokemon names -> Showdown sprite ids, for Pokemon posts in the feed (the owner's extra)."""
import json, os, re
from app.core import CACHEDIR, fetch

# Pokémon names -> Showdown sprite ids (only used in the Pokémon sub-mode)
STOP = {"ditto", "golem", "electrode", "mew", "jynx", "glimmet", "snom", "seel", "torch", "minior", "pupitar"}
_DEX = None

def toid(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

def dex():
    global _DEX
    if _DEX is None:
        path = os.path.join(CACHEDIR, "pokedex.json")
        try:
            raw = json.load(open(path))
        except (OSError, ValueError):
            raw = json.loads(fetch("https://play.pokemonshowdown.com/data/pokedex.json"))
            json.dump(raw, open(path, "w"))
        names = {}
        for k, v in raw.items():
            if v.get("num", 0) <= 0:
                continue
            base, forme = v.get("baseSpecies"), v.get("forme", "")
            if not base and v["name"].lower() not in STOP:
                names[v["name"].lower()] = k
            if forme == "Mega":  # plain megas only; Showdown has gen5 sprites for these
                names[f"mega {base.lower()}"] = f"{toid(base)}-mega"
        pat = re.compile(r"(?<![\w-])(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?![\w-])")
        _DEX = (names, pat)
    return _DEX

def mons(title, limit=3):
    names, pat = dex()
    seen = []
    for m in pat.finditer(title.lower()):
        s = names[m.group(1)]
        if s not in seen:
            seen.append(s)
    return seen[:limit]
