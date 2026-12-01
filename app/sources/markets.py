"""Market quotes from Yahoo's chart endpoint (unofficial, no key)."""
import json
from app.core import cfg, fetch

def quotes():
    out = []
    for t in cfg()["tickers"]:
        d = json.loads(fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{t['symbol']}?range=1mo&interval=1d"))
        r = d["chart"]["result"][0]
        closes = [c for c in r["indicators"]["quote"][0]["close"] if c is not None]
        meta = r["meta"]
        price = meta.get("regularMarketPrice") or closes[-1]
        prev = closes[-2] if len(closes) > 1 else meta.get("chartPreviousClose") or price
        out.append({**t, "price": price, "chg": (price - prev) / prev * 100 if prev else 0, "closes": closes[-22:],
                    "time": meta.get("regularMarketTime")})
    return out
