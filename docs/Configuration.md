# Configuration

Everything lives in `config/merry.json` (start from `config/merry.example.json`). All keys are optional.

- **location:** name, lat, lon. Used for the weather and for the sky's sunrise and sunset.
- **features:** `server`, `briefing`, `crowsnest`, each true or false.
- **trusted_networks:** who may change things. Everyone else can only look, which makes it safe to put behind a public URL.
- **proxy_network:** if a reverse proxy (nginx, Caddy, NPM) sits in front, its network; its `X-Real-IP` header is then believed.
- **tickers:** symbols for the market tape (Yahoo Finance symbols).
- **feed:** `news` and `fun`, each a list of groups with a name, a colour and sources: `rss` (url), `reddit` (subs) or `hn`.
- **links_page:** the web search the links page uses, and whether links open in a new tab.
- **brief_at:** the time the AI briefing runs (needs `features.briefing`), or null.
