# Going Merry

*A working title (the names here are placeholders).* A one-page morning screen for your own server: what's on today, what
needs you, a news and fun feed, the weather and markets, and a links page that can replace a homepage dashboard. One small
Python program, no frameworks, no database, no build step.

![Today, on a real install (personal details blurred)](media/today.png)

![Links, the start page, with the sky behind it](media/links.png)

*Screenshots from a real install, with personal details blurred. A fresh copy starts from demo data instead; see [Make It Yours](docs/Make%20It%20Yours.md).*

## What it does

- **Today:** At a Glance (date, weather, next event, top to-do, markets, a 24-hour timeline), Needs You (a to-do list with
  due dates and one next step each), a News and Fun feed from RSS, Reddit and Hacker News, and the week's weather.
- **Links:** pages of your apps and sites, as a grid, categories you can drag and resize, or a start page with a big search
  box. A sky behind it follows the real sun: golden hour and night with stars and the moon.
- **Crow's Nest:** watch for news that hasn't happened yet. Give it a few words (a car or a game you're waiting on); it checks Google News,
  Hacker News and subreddits every few hours, and pins a real announcement to the top of the feed.
- **Shape what you see:** minimize any section to its header, drag the seams between sections, save layouts.
- **Optional:** an AI briefing written each night by Claude Code, and a server-health panel.

## Run it

```sh
git clone https://github.com/Mo-Venegas/going-merry.git && cd going-merry
python3 tools/demo.py            # made-up demo data (skip it to start empty)
cp config/merry.example.json config/merry.json
python3 server.py                # then open http://localhost:8700
```

Python 3.10 or newer, nothing to install. Weather comes from Open-Meteo and quotes from Yahoo Finance, both without a key.
Changes (ticking a to-do, editing links) are only allowed from the networks in `trusted_networks`; anyone else can view.

## Make it yours

A fresh copy runs on made-up demo data, so you can see every part before adding your own. Then: your city and feeds in
`config/merry.json`, your links from the Links page's Edit mode, your to-dos from Needs You, and the layout by dragging.
The walkthrough, with pictures: [Make It Yours](docs/Make%20It%20Yours.md).

![A fresh copy on demo data](media/demo-today.png)

## Docs

[Make It Yours](docs/Make%20It%20Yours.md) · [Configuration](docs/Configuration.md) · [Features](docs/Features.md) · [Links Page](docs/Links%20Page.md) ·
[Crow's Nest](docs/Crows%20Nest.md) · [AI Briefing](docs/AI%20Briefing.md) · [Server Panel](docs/Server%20Panel.md) ·
[How This Was Built](docs/How%20This%20Was%20Built.md)

## How this was built

Directed by its owner and written with Claude (Anthropic) in Claude Code, over many short rounds of "here's a screenshot,
here's what feels wrong". The owner set the direction, judged every change on real screens and caught the mistakes; Claude
wrote the code, the tests and these docs. See [How This Was Built](docs/How%20This%20Was%20Built.md).

## Licence

MIT (see LICENSE). The Atkinson Hyperlegible fonts in `static/fonts` are under the SIL Open Font License (files beside them).
