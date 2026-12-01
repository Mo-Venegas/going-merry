# Make It Yours

A fresh copy starts on made-up demo data (`python3 tools/demo.py`), so every part shows something. Replace it piece by piece.
Changes are only allowed from the networks in `trusted_networks`; everyone else can look.

## 1. Your place and your news

Edit `config/merry.json` (copy it from `config/merry.example.json`): `location` sets the weather and the sky's sunrise and
sunset; `feed` lists the News and Fun groups and their sources (RSS addresses, subreddits, Hacker News); `tickers` sets the
market tape. Reload the page; nothing needs a restart.

![Today on demo data](../media/demo-today.png)

## 2. Your links

Open **Links** and press **Edit**. Paste an address anywhere on the page to add a link (it finds the site's name and icon),
drag links to reorder, and use **Page Settings** to pick each page's template (Grid, Categories, Start Page, Directory),
look (Cards, Tiles, Portholes, Index), the shade behind it and how its rows fill. **＋ Page** adds a tab.

![Links on demo data](../media/demo-links.png)

![Edit mode with Page Settings open](../media/demo-links-edit.png)

## 3. The sky

In Edit mode, the ☀ button beside the page tabs opens the sky: **Live** follows the sun where you are (golden hour, then
night with stars and the moon at its real phase), or pin Day, Golden Hour or Night. Each has a strength slider, and Preview
scrubs through today without saving. The ◐ button sets the shade behind the current page.

![The sky pop-out, previewing tonight](../media/demo-sky.png)

## 4. Your layout

On Today, every section has **–** to shrink it to its header, and small handles sit on the seams between sections: drag
them to resize (arrow keys work too, double-click resets). Press **Edit** for the bar at the bottom: **Swaps** (trade two
sections' places) and **Resizing**, each with Save, Saved and Reset. Layouts are remembered per device.

![Edit mode on Today: Swaps and Resizing](../media/demo-layout.png)

## 5. Your to-dos

Add from the Needs You full view (⤢), or from a terminal:
`./merry add Life "Renew passport" --next "Book an appointment" --due 2027-01-15 --effort "15 min"`.
Each item expands in place (▸) to its next step, details and dates.

## 6. Start clean

Delete the `data/` folder to drop the demo data; Merry starts empty and creates files as you add things.
