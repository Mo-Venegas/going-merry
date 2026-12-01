// Links page (P2a; P2b, pages and P2c 2026-11-17). Typing opens a dropdown under the search box with every matching
// link (on any page, hidden ones too); the page itself doesn't change. Enter opens the top hit, ↑↓ move, Shift+Enter
// or a leading "?" searches the web, Esc clears. Opening anything from the dropdown clears the box. A Start page has
// its own big search box that works the same way. The tabs switch pages (a press on the page you're on does nothing);
// /links opens the default page, the others keep #id in the address. "All links" in the header lists every link.
// The links part (#lkmain) is swapped by edit mode (links-edit.js), so everything here looks it up when used.
(() => {
  const q = document.getElementById('lq'), web = document.getElementById('lkweb'), none = document.querySelector('.lk-none');
  const addurl = document.getElementById('lkaddurl'), main = document.getElementById('lkmain');
  const pages = () => [...main.querySelectorAll('.lk-pg')];
  const defId = () => (main.querySelector('.lk-tabs') || {dataset: {}}).dataset.default || (pages()[0] || {dataset: {}}).dataset.page;
  let pageId = decodeURIComponent(location.hash.slice(1)) || defId(), sel = null, inp = q;   // inp: the box being typed in
  const pg = () => pages().find(p => p.dataset.page === pageId) || pages().find(p => p.dataset.page === defId()) || pages()[0];
  if (matchMedia('(max-width:720px)').matches) q.placeholder = 'Find an app, or ? to search ' + (q.placeholder.match(/searches (.+)$/) || ['', 'the web'])[1];
  const isUrl = s => /^(https?:\/\/)?[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/\S*)?$/i.test(s) && /[./]/.test(s) && !/\s/.test(s);
  const score = (t, s) => {
    const n = t.dataset.name.toLowerCase();
    if (n.startsWith(s)) return 4;
    if (n.split(/[\s.-]+/).some(w => w.startsWith(s))) return 3;
    if (n.includes(s)) return 2;
    return (t.dataset.tags + ' ' + t.dataset.host).toLowerCase().includes(s) ? 1 : 0;
  };
  // the dropdown: built here, holding the hits, then the "no match" line and the web search / add rows
  const drop = document.createElement('div'), list = document.createElement('div');
  drop.id = 'lkdrop'; drop.className = 'lk-drop'; drop.hidden = true; list.className = 'lk-drop-list'; list.setAttribute('role', 'listbox');
  drop.append(list, none, web, ...(addurl ? [addurl] : []));
  document.body.append(drop);
  function place() {
    const box = inp.closest('label') || inp, r = box.getBoundingClientRect(), w = Math.min(Math.max(r.width, 360), innerWidth - 16);
    drop.style.top = Math.round(r.bottom + 6) + 'px';
    drop.style.left = Math.round(Math.max(8, Math.min(r.left, innerWidth - 8 - w))) + 'px';
    drop.style.width = Math.round(w) + 'px';
    drop.style.maxHeight = Math.max(160, Math.min(560, innerHeight - r.bottom - 24)) + 'px';
  }
  const select = el => { if (sel) sel.classList.remove('sel'); sel = el; if (el) { el.classList.add('sel'); el.scrollIntoView({block: 'nearest'}); } };
  const shown = () => [...list.children, ...[web, addurl].filter(x => x && !x.hidden)];
  function hit(t) {
    const a = document.createElement('a');
    a.className = 'lk-hit'; a.href = t.href; a.dataset.id = t.dataset.id; a.setAttribute('role', 'option');
    if (t.target) { a.target = t.target; a.rel = 'noopener'; }
    a.style.setProperty('--c', t.style.getPropertyValue('--c'));
    const ic = t.querySelector('.lk-ic').cloneNode(true), tx = document.createElement('span'), b = document.createElement('b'), sm = document.createElement('small');
    b.textContent = t.dataset.name; sm.textContent = t.querySelector('.lk-tx small').textContent; tx.className = 'lk-hit-tx';
    tx.append(b, sm); a.append(ic, tx);
    return a;
  }
  function apply() {
    const cur = pg();
    if (!cur) return;
    pageId = cur.dataset.page;
    pages().forEach(p => { p.hidden = p !== cur; });
    main.querySelectorAll('.lk-tab[data-page]').forEach(t => t.setAttribute('aria-selected', t.dataset.page === pageId));
    const on = main.querySelector('.lk-tab[aria-selected=true]'), strip = on && on.parentNode;
    if (strip && strip.scrollWidth > strip.clientWidth) strip.scrollLeft = on.offsetLeft - (strip.clientWidth - on.offsetWidth) / 2;   // phones: the tab strip scrolls
    watch(); fit(); shapeRows(); spaceStart();
    if (inp !== q && !cur.contains(inp)) inp = q;
    const raw = inp.value.trim(), force = raw.startsWith('?'), term = force ? raw.slice(1).trim() : raw, s = term.toLowerCase();
    const hits = [], seen = new Set();
    if (s && !force) main.querySelectorAll('.lk').forEach(t => {
      if (seen.has(t.dataset.id)) return; seen.add(t.dataset.id);
      const sc = score(t, s); if (sc) hits.push([sc, t]);
    });
    hits.sort((a, b) => b[0] - a[0] || a[1].dataset.name.localeCompare(b[1].dataset.name));
    list.replaceChildren(...hits.map(h => hit(h[1])));
    web.hidden = !s;
    web.querySelector('b').textContent = term;
    web.href = s ? web.dataset.url + encodeURIComponent(term) : '#';
    if (addurl) { addurl.hidden = force || !isUrl(raw); addurl.querySelector('b').textContent = raw.replace(/^https?:\/\//, '').replace(/\/$/, ''); }
    none.hidden = !(s && !hits.length && !force);
    sel = null;
    drop.hidden = !raw || document.activeElement !== inp;
    if (!drop.hidden) { place(); drop.scrollTop = 0; }
    select(raw ? (force ? (s ? web : null) : list.firstChild || (web.hidden ? null : web)) : null);
  }
  // The Categories page's block grid: 24 columns; a row is as tall as a column is wide, so the cells are squares
  // (the owner, 2026-11-17: 12 px steps felt "too freeform"). You set a block's place, width and height, but never lower
  // than its links need: that floor is worked out here (data-he is the height shown, data-h the one you set). A
  // taller block uses the room: Cards grow taller (up to 1.7×), the other looks sit centred. Each block can set its
  // own columns (data-cols) and link size (data-size); otherwise the page's size and as many columns as fit, rows
  // split evenly. A block that a taller one now reaches is pushed down; nothing moves up on its own.
  function fit() {
    const bl = pg() && pg().querySelector('.lk-blocks');
    if (!bl || matchMedia('(max-width:720px)').matches) return;
    const gap = 12, COLS = +bl.dataset.cols || 24, step = (bl.clientWidth + gap) / COLS, rowh = step - gap;
    bl.style.setProperty('--cw', step + 'px'); bl.style.setProperty('--rh', step + 'px'); bl.style.setProperty('--rowh', rowh + 'px');
    const look = pg().dataset.tiles, SZ = {s: .85, m: 1, l: 1.18};
    const MIN = {cards: 230, tiles: 210, ports: 108}[look], MAX = {cards: 360, tiles: 330, ports: 170}[look], gp = 10;
    const groups = [...bl.querySelectorAll(':scope > .lk-group')].filter(g => getComputedStyle(g).display !== 'none');
    const boxes = [];
    for (const g of groups) {
      const grid = g.querySelector('.lk-grid'), n = g.querySelectorAll('.lk-grid > .lk').length;
      const K = SZ[g.dataset.size] || SZ[pg().dataset.size] || 1, w = +g.dataset.w;
      // width first: the block's pixel width is known from w alone
      const body0 = g.querySelector('.body'), W = (body0 ? body0.clientWidth : w * step - gap) - 24 - 2;   // inside the body's padding
      g.style.removeProperty('--lkh');
      if (MIN && n && grid) {
        let c = +g.dataset.cols > 0 ? Math.min(n, +g.dataset.cols) : Math.max(1, Math.min(n, Math.floor((W + gp) / (MIN * K + gp))));
        if (!(+g.dataset.cols > 0)) c = Math.ceil(n / Math.ceil(n / c));      // even rows: 5 in 4 columns becomes 3 + 2
        let cell = Math.floor(Math.min(MAX * K, (W - (c - 1) * gp) / c)) - 1;   // whole pixels, a pixel spare: no rounding wraps
        const compact = look !== 'ports' && cell < MIN * K * .72;             // too narrow: icon over name
        g.classList.toggle('lk-compact', compact);
        g.style.setProperty('--k', K); g.style.setProperty('--cell', (cell / K).toFixed(1) + 'px');
        grid.style.width = Math.ceil(c * cell + (c - 1) * gp + 1) + 'px';
        g.dataset.c = c;
      } else if (grid) { grid.style.width = ''; g.classList.remove('lk-compact'); }
      const head = g.querySelector(':scope > header'), body = g.querySelector('.body');
      const inner = (grid ? grid.offsetHeight : 0) + [...body.children].filter(x => x !== grid).reduce((a, x) => a + x.offsetHeight, 0);
      const need = head.offsetHeight + 24 + inner + 2;
      const floor = Math.max(2, Math.ceil((need + gap) / step));
      const he = Math.max(floor, +g.dataset.h || 0);
      boxes.push({g, x: +g.dataset.x, y: +g.dataset.y, w, h: he, room: he * step - gap - head.offsetHeight - 24, natural: grid ? grid.offsetHeight : 0, n});
    }
    boxes.sort((a, b) => a.y - b.y || a.x - b.x);
    const done = [];
    for (const b of boxes) {
      let c; while ((c = done.find(o => o.x < b.x + b.w && b.x < o.x + o.w && o.y < b.y + b.h && b.y < o.y + o.h))) b.y = c.y + c.h;
      done.push(b);
      b.g.dataset.y = b.y; b.g.dataset.he = b.h;
      b.g.style.gridRow = `${b.y + 1} / span ${b.h}`; b.g.style.order = b.y * 24 + b.x;
      // extra room: Cards grow taller, up to 1.7 times
      const rows = b.n ? Math.ceil(b.n / (+b.g.dataset.c || 1)) : 0;
      if (look === 'cards' && rows && b.room > b.natural + 4) {
        const one = (b.natural - (rows - 1) * gp) / rows, k = +getComputedStyle(b.g).getPropertyValue('--k') || 1;
        const lkh = Math.min(one * 1.7, (b.room - (rows - 1) * gp) / rows);
        b.g.style.setProperty('--lkh', (lkh / k).toFixed(1) + 'px');
      }
    }
    const rows = Math.max(1, ...done.map(b => b.y + b.h));
    bl.dataset.rows = rows; bl.style.setProperty('--rows', rows);
    bl.classList.add('lk-fitted');
  }
  // Rows on a Grid or Start page (the owner, 2026-11-17: "move one from the second to the third row to make it more
  // triangular"): Fill (as many as fit, the default), Even (rows the same length), Triangle (each row shorter than the
  // one above), or your own counts (data-rows, set with − / + in Page settings). Row breaks are zero-height items.
  function shapeRows() {
    const p = pg(); if (!p) return;
    const grid = p.querySelector(':scope > .lk-flat > .lk-grid, :scope > .lk-start > .lk-flat > .lk-grid');
    p.querySelectorAll('.lk-br').forEach(x => x.remove());
    if (!grid) return;
    grid.classList.remove('lk-shaped');
    const tiles = [...grid.children].filter(t => t.matches('.lk')), n = tiles.length, shape = p.dataset.shape || 'fill';
    window.lkRows = [];
    if (!n || matchMedia('(max-width:720px)').matches) return;
    const cs = getComputedStyle(grid), gapX = parseFloat(cs.columnGap) || 0, tw = tiles[0].getBoundingClientRect().width;
    const fit = Math.max(1, Math.floor((grid.clientWidth + gapX + 1) / (tw + gapX)));
    let rows;
    if (shape === 'custom') {
      rows = (p.dataset.rows || '').split(',').map(Number).filter(x => x > 0);
      let sum = rows.reduce((a, b) => a + b, 0);
      while (sum > n && rows.length) { const k = rows.length - 1, cut = Math.min(rows[k], sum - n); rows[k] -= cut; sum -= cut; if (!rows[k]) rows.pop(); }
      if (sum < n) rows.push(n - sum);                       // links added since: they go in a last row
      const out = []; let carry = 0;                         // never wider than fits (another look, a smaller screen)
      for (const r of rows) { const c = Math.min(fit, r + carry); carry = r + carry - c; out.push(c); }
      while (carry > 0) { const c = Math.min(fit, carry); out.push(c); carry -= c; }
      rows = out;
    } else if (shape === 'even') {
      const r = Math.ceil(n / fit), base = Math.floor(n / r), extra = n % r;
      rows = Array.from({length: r}, (_, i) => base + (i < extra ? 1 : 0));
    } else if (shape === 'triangle') {
      let r = Math.ceil(n / fit);
      for (;; r++) {                                           // top row as wide as fits, then a steady step down
        const top = Math.min(fit, n), step = r > 1 ? (r * top - n) / (r * (r - 1) / 2) : 0;
        rows = Array.from({length: r}, (_, i) => Math.max(1, Math.round(top - i * step)));
        let sum = rows.reduce((a, b) => a + b, 0), i = r - 1;
        while (sum > n) { if (rows[i] > 1) { rows[i]--; sum--; } i = i ? i - 1 : r - 1; }
        while (sum < n) { rows[0] < fit ? rows[0]++ : rows[r - 1]++; sum++; }
        if (r === 1 || rows.every((v, k) => !k || v <= rows[k - 1])) break;
        if (r > n) break;
      }
    } else { window.lkRows = Array.from({length: Math.ceil(n / fit)}, (_, i) => Math.min(fit, n - i * fit)); window.lkFitRow = fit; return; }
    window.lkRows = rows; window.lkFitRow = fit;
    grid.style.setProperty('--rg', (parseFloat(cs.rowGap) || 0) + 'px');
    grid.classList.add('lk-shaped');
    let at = 0;
    for (const c of rows.slice(0, -1)) {
      at += c;
      if (at >= n) break;
      const br = document.createElement('i'); br.className = 'lk-br'; br.setAttribute('aria-hidden', 'true');
      tiles[at - 1].after(br);
    }
  }
  window.lkShapeRows = shapeRows;
  // The Start page: three equal gaps, header → search, search → icons, names → page tabs (the owner, 2026-11-20: match the
  // header-to-search space, then "the bottom of the words for the bottom icons and the top of the page switcher" too).
  // Worked out from the free height each time, not pinned. The middle gap stays 72–170 px; when it hits a limit,
  // the top and bottom gaps share what's left equally. Desktop (≥1100×600, not editing) only.
  function spaceStart() {
    const main = document.getElementById('lkmain'), p = pg(), st = p && p.querySelector(':scope > .lk-start'), top = document.querySelector('.lk-top');
    const off = () => { main && main.classList.remove('lk-sfit'); if (st) st.style.removeProperty('--sgap'); };
    if (!main || !st || !top || document.body.classList.contains('editing') || !matchMedia('(min-width:1100px) and (min-height:600px)').matches) return off();
    const f = st.querySelector('.lk-flat'), sb = st.querySelector('.lk-bigsearch');
    if (!f || !sb) return off();
    const tabs = document.querySelector('.lk-tabs');
    const tr = tabs && tabs.getClientRects().length ? tabs.getBoundingClientRect() : null;   // fixed, so offsetParent is always null
    const floorY = tr && tr.height ? tr.top : innerHeight - 22;
    const ceilY = top.getBoundingClientRect().bottom;
    const ics = f.querySelectorAll('.lk-ic'), names = f.querySelectorAll('.lk-tx b, .lk-tx');
    const icTop = () => { let m = Infinity; ics.forEach(e => { const r = e.getBoundingClientRect(); if (r.height) m = Math.min(m, r.top); }); return m === Infinity ? f.getBoundingClientRect().top : m; };
    const txBot = () => { let m = -Infinity; (names.length ? names : [f]).forEach(e => { const r = e.getBoundingClientRect(); if (r.height) m = Math.max(m, r.bottom); }); return m === -Infinity ? f.getBoundingClientRect().bottom : m; };
    const s0 = sb.getBoundingClientRect();
    const searchH = s0.height, linksH = txBot() - icTop();
    const free = floorY - ceilY - searchH - linksH;
    let mid = Math.max(72, Math.min(170, free / 3));
    const edge = Math.max(16, (free - mid) / 2);
    main.classList.add('lk-sfit');
    st.style.setProperty('--sgap', '96px');
    // the gap property runs container to container; correct it to icon top, then the top spacer to the search
    for (let i = 0; i < 2; i++) {
      const g0 = parseFloat(st.style.getPropertyValue('--sgap')) || 96;
      const between = icTop() - sb.getBoundingClientRect().bottom;
      st.style.setProperty('--sgap', Math.max(0, Math.round(g0 + mid - between)) + 'px');
      const t0 = parseFloat(main.style.getPropertyValue('--stop')) || 0;
      main.style.setProperty('--stop', Math.max(0, Math.round(t0 + ceilY + edge - sb.getBoundingClientRect().top)) + 'px');
    }
  }
  // measure again whenever a block grid changes size for any reason (window, edit bar, fonts arriving), not just on resize
  let fitQ = 0;
  const refit = () => { if (!fitQ) fitQ = requestAnimationFrame(() => { fitQ = 0; fit(); shapeRows(); spaceStart(); }); };
  addEventListener('resize', refit);
  const ro = 'ResizeObserver' in window ? new ResizeObserver(refit) : null;
  function watch() { if (ro) { ro.disconnect(); main.querySelectorAll('.lk-blocks').forEach(b => ro.observe(b)); } }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(refit);
  window.lkFit = fit;
  addEventListener('resize', fit);
  function clear() { q.value = ''; main.querySelectorAll('.lk-bigq').forEach(b => { b.value = ''; }); apply(); }
  const clearSoon = () => setTimeout(clear, 0);   // after the click has used the address
  drop.addEventListener('mousedown', e => e.preventDefault());                 // keep the focus (and the dropdown) in the box
  drop.addEventListener('mousemove', e => { const r = e.target.closest('.lk-hit,.lk-web'); if (r && r !== sel && !r.hidden) select(r); });
  drop.addEventListener('click', e => {
    const r = e.target.closest('.lk-hit,a.lk-web'); if (!r) return;
    if (r.classList.contains('lk-hit') && document.body.classList.contains('editing')) {   // edit mode: open its editor
      e.preventDefault();
      const t = main.querySelector(`.lk[data-id="${CSS.escape(r.dataset.id)}"]`); if (t) t.click();
    }
    clearSoon(); inp.blur();
  });
  addEventListener('resize', () => { if (!drop.hidden) place(); });
  function show(id) {              // switch page; the address keeps it, so a reload or a bookmark comes back to it
    if (id === pageId || !pages().some(p => p.dataset.page === id)) return;
    pageId = id;
    try { history.replaceState(null, '', id === defId() ? location.pathname + location.search : '#' + encodeURIComponent(id)); } catch (_) {}
    apply();
    document.dispatchEvent(new CustomEvent('lkpage', {detail: id}));
  }
  window.lkApply = apply;          // edit mode calls this after swapping #lkmain
  window.lkShow = show;
  window.lkPage = () => pg().dataset.page;
  function keys(e) {
    if (e.key === 'Enter') {
      e.preventDefault();
      const el = e.shiftKey && !web.hidden ? web : sel;
      if (el) el.click();               // the dropdown's click handler clears the box (the owner, 2026-11-17)
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      const all = shown(); if (!all.length) return;
      e.preventDefault();
      const i = all.indexOf(sel), d = e.key === 'ArrowDown' ? 1 : -1;
      select(all[i < 0 ? (d > 0 ? 0 : all.length - 1) : (i + d + all.length) % all.length]);
    } else if (e.key === 'Escape' && inp.value) { e.preventDefault(); e.stopPropagation(); clear(); }
  }
  // the header box and any Start page box (those come and go with edit mode's swaps, so listen on the document)
  const isBox = el => el === q || (el && el.classList && el.classList.contains('lk-bigq'));
  document.addEventListener('input', e => { if (isBox(e.target)) { inp = e.target; apply(); } });
  document.addEventListener('keydown', e => { if (isBox(e.target)) keys(e); });
  document.addEventListener('focusin', e => { if (isBox(e.target)) { inp = e.target; apply(); } });
  document.addEventListener('focusout', e => { if (isBox(e.target)) drop.hidden = true; });
  if (addurl) addurl.addEventListener('click', () => { const u = inp.value.trim(); inp.blur(); clear(); window.lkQuickAdd && window.lkQuickAdd(u); });
  main.addEventListener('click', e => {
    const t = e.target.closest('.lk-tab[data-page]');
    if (!t) return;
    show(t.dataset.page);
  });
  // All links (the header button): every link, A to Z, with a filter.
  function openAll() {
    const d = document.getElementById('lkall'); if (!d) return;
    const f = d.querySelector('.lk-dlg-q');
    f.value = ''; f.oninput = () => { const s = f.value.trim().toLowerCase(); d.querySelectorAll('.lka').forEach(a => a.hidden = !!s && !a.dataset.q.includes(s)); };
    f.oninput(); d.showModal(); f.focus();
  }
  document.getElementById('lkallbtn').addEventListener('click', openAll);
  document.addEventListener('click', e => {      // × buttons and clicks on the backdrop close any dialog
    const d = e.target.closest('dialog');
    if (e.target.closest('[data-close]') && d) { e.preventDefault(); d.close(); }
    else if (e.target.tagName === 'DIALOG') e.target.close();
  });
  document.addEventListener('keydown', e => {   // Esc closes the top dialog (Chrome skips its own Esc for a dialog opened without a click)
    const open = [...document.querySelectorAll('dialog[open]')].pop();
    if (e.key === 'Escape' && open) { e.preventDefault(); open.close(); }
  }, true);
  document.addEventListener('keydown', e => {   // typing anywhere goes to the search box (the Start page's, on a Start page)
    if (isBox(e.target) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('dialog[open]')) return;
    if (e.target.closest && e.target.closest('input,textarea,select,[contenteditable]')) return;
    if (document.body.classList.contains('lk-lifting')) return;     // a link picked up with the keyboard (edit mode)
    const box = pg().querySelector('.lk-bigq') || q;
    if (e.key === '/') { e.preventDefault(); box.focus(); }
    else if ((e.key === 'e' || e.key === 'E') && window.lkToggleEdit) { e.preventDefault(); window.lkToggleEdit(); }
    else if (e.key.length === 1 && /\S/.test(e.key) && !(document.body.classList.contains('editing') && e.target.closest && e.target.closest('.lk'))) box.focus();
  });
  window.addEventListener('pageshow', () => {
    clear();
    if (!document.body.classList.contains('editing')) (pg().querySelector('.lk-bigq') || q).focus();
  });
  apply();
})();
// The scene shade (the owner, 2026-11-21: liked the pool, "if the search bar were included a bit more", then "in the settings
// … for all the pages… adapt them to the different page types"). One fixed layer between the scene and the page; each
// page picks a kind (data-shade: off, pool, vignette, even, band) and a strength (data-shadek, 0.4–1.6). The pool is an
// oval fitted to what's actually on the page: the search box and the links on a Start page, the grid, the blocks.
(function(){
  // the shade sits just above the sky's layers (or first, without them); the moon goes above it so the pool can't grey it
  const d = document.createElement('div'); d.className = 'lk-dim'; const sk = document.querySelector('body > .sky');
  if (sk) { sk.after(d); const mv = sk.querySelector('.sk-moon'); if (mv) d.after(mv); } else document.body.prepend(d);
  const parts = '.lk-bigsearch, .lk-flat, .lk-blocks, .lk-groups > .lk-group:not(.lk-offgroup), .lk-dir, .lk-empty';
  function shade() {
    const p = [...document.querySelectorAll('#lkmain > .lk-pg')].find(e => !e.hidden);
    if (!p) { d.dataset.v = 'off'; return; }
    d.dataset.v = p.dataset.shade || 'pool'; d.style.setProperty('--dk', p.dataset.shadek || 1);
    if (d.dataset.v !== 'pool') return;
    let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
    p.querySelectorAll(parts).forEach(e => { const q = e.getBoundingClientRect(); if (!q.width || !q.height) return;
      l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom); });
    if (l === Infinity) { l = innerWidth * .25; r = innerWidth * .75; t = innerHeight * .3; b = innerHeight * .7; }
    t = Math.max(t, 0); b = Math.min(b, innerHeight);
    // weighted toward the bottom (the owner, 2026-11-21: lighter at the top, "it's too close to the header to really notice"):
    // the oval's centre sits 15% of the content's height below its middle, and it reaches a little further down
    const h = b - t;
    d.style.setProperty('--cx', Math.round((l + r) / 2) + 'px'); d.style.setProperty('--cy', Math.round((t + b) / 2 + h * 0.15) + 'px');
    d.style.setProperty('--rx', Math.round((r - l) / 2 * 1.25 + 90) + 'px'); d.style.setProperty('--ry', Math.round(h / 2 * 1.35 + 90) + 'px');
  }
  window.lkShade = shade;
  let q = 0; const later = () => { if (!q) q = requestAnimationFrame(() => { q = 0; shade(); }); };
  document.addEventListener('lkpage', later); addEventListener('resize', later); addEventListener('load', later);
  const m = document.querySelector('main.lk-page'); if (m) m.addEventListener('scroll', later, {passive: true});
  new MutationObserver(later).observe(document.getElementById('lkmain'), {childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'data-shade', 'data-shadek', 'data-he', 'style']});
  shade(); later();                       // once now, so the first paint already has the right shade
  requestAnimationFrame(() => d.classList.add('lk-dim-on'));   // transitions only after that
})();
