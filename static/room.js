// Room: the reusable "shape what you see" layer for a page of sections (the owner, 2026-11-29: drag handles between sections,
// minimizing sections to just their headers, "carry them over as like feature standards… to manipulate what you're seeing
// on the screen but intuitively to emphasize what you like"). The standard, for this app and later ones (DESIGN.md):
//   1. Minimize: every section header has a – button; a minimized section is just its header, and its neighbours take
//      the room. Clicking the header of a minimized section (or +) brings it back.
//   2. Resize: small grab handles sit on the seams between sections; drag them, or focus one and use the arrow keys.
//      Double-click a handle to put that seam back where it started.
//   3. Remembered per device (localStorage), never pushed to other devices; one Reset puts everything back.
//   4. Desktop only for resizing (phones stack the sections); minimize works everywhere.
// Today's page: At a Glance on top; under it a left column (two sections), the feed, and a right column (two sections).
// The columns are real containers here (.gcol), so each side's split is its own.
(function () {
  const grid = document.querySelector('.grid'); if (!grid) return;
  const DESK = matchMedia('(min-width:1100px) and (min-height:600px)');
  const KEY = 'merryRoom', DEF = {rt: 0, fl: 0.25, fr: 0.25, sl: 0.5, sr: 0.5, min: {}};
  let R; try { R = Object.assign({}, DEF, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { R = Object.assign({}, DEF); }
  R.min = R.min || {};
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(R)); } catch (e) {} };
  const cl = (v, a, b) => Math.max(a, Math.min(b, v));
  const P = n => grid.querySelector(`.panel[data-panel="${n}"]`);

  // ---- the two side columns: slots a/b go left, c/d right (the existing ⇄ Swap still picks which section is in which slot)
  let moving = false, mo = null;
  const colL = document.createElement('div'), colR = document.createElement('div');
  colL.className = 'gcol l'; colR.className = 'gcol r'; grid.append(colL, colR);
  grid.classList.add('room');
  function place() {
    const L = (window.roomSlots && window.roomSlots()) || {brief: 'a', needs: 'b', wx: 'c', ship: 'd'};
    const at = s => Object.keys(L).find(k => L[k] === s);
    // move a section only when it's in the wrong column or order: re-appending nodes that are already in place fired the
    // MutationObserver below, which called place() again, forever (found 2026-11-30: ~840 DOM changes a second, which made
    // phones' scroll anchoring jump to the feed and bounce)
    moving = true;
    [['a', 'b', colL], ['c', 'd', colR]].forEach(([s1, s2, col]) => {
      const want = [P(at(s1)), P(at(s2))].filter(Boolean);
      if (want.length !== col.children.length || want.some((p, i) => col.children[i] !== p)) col.append(...want);
    });
    moving = false; if (mo) mo.takeRecords();   // MutationObserver callbacks run later, so drop our own records here
    apply();
  }

  // ---- minimize
  function minBtn(p) {
    let b = p.querySelector(':scope > header .mnb');
    if (!b) {
      b = document.createElement('button'); b.type = 'button'; b.className = 'ib mnb';
      const tools = p.querySelector(':scope > header .tools') || p.querySelector(':scope > header');
      tools.insertBefore(b, tools.querySelector('.xp'));
    }
    const on = !!R.min[p.dataset.panel];
    b.textContent = on ? '+' : '–'; b.title = on ? 'Show this section again' : 'Minimize: show just the header';
    b.setAttribute('aria-label', on ? 'Restore section' : 'Minimize section'); b.setAttribute('aria-expanded', !on);
  }
  function apply() {
    grid.querySelectorAll('.panel[data-panel]').forEach(p => { p.classList.toggle('min', !!R.min[p.dataset.panel]); minBtn(p); });
    const st = grid.style;
    const fm = 1 - R.fl - R.fr;
    st.setProperty('--cl', R.fl * 4 + 'fr'); st.setProperty('--cr', R.fr * 4 + 'fr'); st.setProperty('--cm', fm * 4 + 'fr');
    st.setProperty('--rt', R.rt ? R.rt + 'px' : 'auto');
    [[colL, R.sl], [colR, R.sr]].forEach(([col, s]) => { const [t, b] = col.children; if (t) t.style.setProperty('--g', s); if (b) b.style.setProperty('--g', 1 - s); });
    requestAnimationFrame(() => { fitToday(); handles(); });
  }
  // At a Glance shrinks gracefully: the timeline keeps at least 76 px; below that the glance cells first lose their second
  // line, then go, so you can make the section as short as you like and it still reads (the owner: "scale the contents inside it nicely")
  function fitToday() {
    const t = P('today'); if (!t) return;
    t.classList.remove('g-compact', 'g-chart');
    if (!DESK.matches || !R.rt || t.classList.contains('min')) return;
    const body = t.querySelector(':scope > .body'), gl = body && body.querySelector('.glance'); if (!gl) return;
    const room = () => body.clientHeight - gl.offsetHeight - 12;
    if (room() < 76) { t.classList.add('g-compact'); if (room() < 76) t.classList.add('g-chart'); }
  }
  grid.addEventListener('click', e => {
    const b = e.target.closest('.mnb'), h = !b && e.target.closest('.panel.min > header');
    const p = (b || h) && (b || h).closest('.panel[data-panel]');
    if (!p || (h && e.target.closest('button,a,input,select'))) return;
    const n = p.dataset.panel; if (R.min[n]) delete R.min[n]; else R.min[n] = 1;
    save(); apply();
  });

  // ---- the grab handles on the seams
  const H = {};
  [['top', 'row', 'Drag to resize At a Glance'], ['left', 'col', 'Drag to resize the left column'], ['right', 'col', 'Drag to resize the right column'],
   ['sl', 'row', 'Drag to share the left column'], ['sr', 'row', 'Drag to share the right column']].forEach(([k, ax, label]) => {
    const d = document.createElement('div'); d.className = 'rz ' + ax; d.dataset.k = k; d.tabIndex = 0; d.setAttribute('role', 'separator');
    d.setAttribute('aria-label', label + ' (arrow keys; double-click resets)'); d.title = label + '. Double-click to reset.';
    grid.append(d); H[k] = d;
  });
  function handles() {
    const show = DESK.matches && !document.querySelector('.panel.max');
    Object.values(H).forEach(h => { h.hidden = !show; });
    if (!show) return;
    const g = grid.getBoundingClientRect(), r = el => el && el.getBoundingClientRect();
    const today = P('today'), feed = P('feed'), [lt, lb] = colL.children, [rt, rb] = colR.children;
    const at = (h, x, y) => { h.style.left = (x - g.left) + 'px'; h.style.top = (y - g.top) + 'px'; };
    if (today && feed && !today.classList.contains('min')) { const a = r(today), b = r(feed); at(H.top, b.left + b.width / 2, (a.bottom + b.top) / 2); H.top.hidden = false; } else H.top.hidden = true;
    if (feed) {
      const f = r(feed), L = r(colL), Rr = r(colR), y = f.top + Math.min(f.height, 600) / 2;
      at(H.left, (L.right + f.left) / 2, y); at(H.right, (f.right + Rr.left) / 2, y);
    }
    [[H.sl, colL, lt, lb], [H.sr, colR, rt, rb]].forEach(([h, col, t, b]) => {
      if (!t || !b || t.classList.contains('min') || b.classList.contains('min')) { h.hidden = true; return; }
      const a = r(t), c = r(b); at(h, a.left + a.width / 2, (a.bottom + c.top) / 2);
    });
  }
  function setFrom(k, x, y) {
    const g = grid.getBoundingClientRect();
    if (k === 'top') {
      const today = P('today'), head = today.querySelector(':scope > header').offsetHeight;
      R.rt = Math.round(cl(y - g.top - 7, head + 60, g.height * 0.62));
    } else if (k === 'left') { R.fl = cl((x - g.left) / g.width, 0.14, Math.min(0.42, 0.7 - R.fr)); }
    else if (k === 'right') { R.fr = cl((g.right - x) / g.width, 0.14, Math.min(0.42, 0.7 - R.fl)); }
    else { const col = k === 'sl' ? colL : colR, c = col.getBoundingClientRect(); R[k] = cl((y - c.top) / c.height, 0.15, 0.85); }
    apply();
  }
  let drag = null;
  grid.addEventListener('pointerdown', e => {
    const h = e.target.closest('.rz'); if (!h || e.button !== 0) return;
    e.preventDefault(); h.setPointerCapture(e.pointerId); drag = h.dataset.k; document.body.classList.add('rz-drag', 'rz-' + h.classList[1]);
    if (drag === 'top' && !R.rt) R.rt = P('today').offsetHeight;
  });
  grid.addEventListener('pointermove', e => { if (drag) setFrom(drag, e.clientX, e.clientY); });
  const end = () => { if (!drag) return; drag = null; document.body.classList.remove('rz-drag', 'rz-row', 'rz-col'); save(); };
  grid.addEventListener('pointerup', end); grid.addEventListener('pointercancel', end);
  grid.addEventListener('dblclick', e => {
    const h = e.target.closest('.rz'); if (!h) return;
    const k = h.dataset.k; if (k === 'top') R.rt = 0; else if (k === 'left') R.fl = DEF.fl; else if (k === 'right') R.fr = DEF.fr; else R[k] = DEF[k];
    save(); apply();
  });
  grid.addEventListener('keydown', e => {
    const h = e.target.closest('.rz'); if (!h) return;
    const k = h.dataset.k, d = {ArrowUp: -1, ArrowLeft: -1, ArrowDown: 1, ArrowRight: 1}[e.key]; if (!d) return;
    e.preventDefault();
    if (k === 'top') { if (!R.rt) R.rt = P('today').offsetHeight; R.rt = Math.max(80, R.rt + d * 16); }
    else if (k === 'left') R.fl = cl(R.fl + d * 0.02, 0.14, 0.42); else if (k === 'right') R.fr = cl(R.fr - d * 0.02, 0.14, 0.42);
    else R[k] = cl(R[k] + d * 0.04, 0.15, 0.85);
    save(); apply(); h.focus();
  });

  // ---- Save / Saved / Reset in the Edit bar, for Resizing and for Swaps alike (the owner, 2026-11-29): Save names the current
  // arrangement (the same name overwrites), Saved lists them to bring one back or delete, Reset puts just that kind back.
  // Saved arrangements live on this device.
  window.roomReset = () => { R = Object.assign({}, DEF, {min: {}}); save(); apply(); };
  const KIND = {
    room: {key: 'merryRoomSaves', title: 'Saved Sizes', what: 'these sizes', get: () => JSON.parse(JSON.stringify(R)),
           set: o => { R = Object.assign({}, DEF, o, {min: Object.assign({}, o.min || {})}); save(); apply(); }, reset: () => window.roomReset()},
    swap: {key: 'merrySwapSaves', title: 'Saved Swaps', what: 'where each section sits', get: () => Object.assign({}, window.roomSlots ? window.roomSlots() : {}),
           set: o => window.setSlots && window.setSlots(o), reset: () => window.resetLayout && window.resetLayout()},
  };
  const saves = k => { try { return JSON.parse(localStorage.getItem(KIND[k].key) || '{}'); } catch (e) { return {}; } };
  const putSaves = (k, o) => { try { localStorage.setItem(KIND[k].key, JSON.stringify(o)); } catch (e) {} };
  const escH = x => String(x).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  let pop = null, popKind = 'room';
  function closePop() { if (pop) { pop.remove(); pop = null; } document.querySelectorAll('[data-room][aria-expanded=true]').forEach(b => b.setAttribute('aria-expanded', false)); }
  function openPop(btn, html) {
    closePop(); pop = document.createElement('div'); pop.className = 'eb-pop'; pop.innerHTML = html; document.body.append(pop);
    const r = btn.getBoundingClientRect(); pop.style.left = Math.min(innerWidth - pop.offsetWidth - 8, Math.max(8, r.left + r.width / 2 - pop.offsetWidth / 2)) + 'px';
    pop.style.bottom = (innerHeight - r.top + 8) + 'px'; btn.setAttribute('aria-expanded', true);
  }
  function savedList(k) {
    const o = saves(k), names = Object.keys(o).sort((a, b) => (o[b].at || '').localeCompare(o[a].at || ''));
    return `<div class=eb-head>${KIND[k].title}</div>` + (names.length ? '<ul class=eb-saves>' + names.map(n => `<li><button type=button data-ebload="${escH(n)}">${escH(n)}</button><button type=button class=eb-del data-ebdel="${escH(n)}" aria-label="Delete ${escH(n)}" title="Delete">×</button></li>`).join('') + '</ul>'
      : `<p class=eb-none>Nothing saved yet. Arrange ${KIND[k].what}, then Save.</p>`);
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-room]');
    if (b) {
      const op = b.dataset.room, k = b.dataset.kind || 'room';
      if (b.getAttribute('aria-expanded') === 'true') return closePop();
      popKind = k;
      if (op === 'reset') { closePop(); KIND[k].reset(); }
      if (op === 'save') {
        openPop(b, `<form class=eb-saveform><label for=ebname>Name ${KIND[k].what}</label><div><input id=ebname maxlength=40 required autocomplete=off placeholder="e.g. ${k === 'swap' ? 'Needs first' : 'Reading'}" list=ebnames>`
          + '<datalist id=ebnames>' + Object.keys(saves(k)).map(n => `<option value="${escH(n)}">`).join('') + '</datalist><button class="btn sm gold">Save</button></div>'
          + '<small>A name you already used is overwritten.</small></form>');
        pop.querySelector('input').focus();
      }
      if (op === 'saved') openPop(b, savedList(k));
      return;
    }
    if (pop && !e.target.closest('.eb-pop')) return closePop();
    const ld = e.target.closest('[data-ebload]'), dl = e.target.closest('[data-ebdel]');
    if (ld) { const o = saves(popKind)[ld.dataset.ebload]; if (o) KIND[popKind].set(o.v || o.room); closePop(); }
    if (dl) { const o = saves(popKind); delete o[dl.dataset.ebdel]; putSaves(popKind, o); pop.innerHTML = savedList(popKind); }
  });
  document.addEventListener('submit', e => {
    const f = e.target.closest('.eb-saveform'); if (!f) return; e.preventDefault();
    const n = f.querySelector('input').value.trim().slice(0, 40); if (!n) return;
    const o = saves(popKind); o[n] = {v: KIND[popKind].get(), at: new Date().toISOString()}; putSaves(popKind, o);
    pop.innerHTML = `<p class=eb-done>Saved “${escH(n)}”.</p>`; setTimeout(closePop, 1100);
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && pop) { e.stopPropagation(); closePop(); } }, true);
  new MutationObserver(() => { if (pop && !document.getElementById('editbar')) closePop(); }).observe(document.body, {childList: true});

  // sections are swapped in place by live updates (outerHTML), and ⇄ Swap changes slots: re-place and re-apply after either
  if (typeof window.applyLayout === 'function') { const base = window.applyLayout; window.applyLayout = function () { base(); place(); }; }
  let q = 0; const later = () => { if (!q) q = requestAnimationFrame(() => { q = 0; place(); }); };
  // only a section replaced from outside (live updates swap a panel's outerHTML) needs re-placing; our own moves don't
  mo = new MutationObserver(m => { if (!moving && m.some(x => [...x.addedNodes].some(n => n.classList && n.classList.contains('panel')))) later(); });
  mo.observe(grid, {childList: true, subtree: true});
  new ResizeObserver(() => requestAnimationFrame(handles)).observe(grid);
  addEventListener('resize', () => requestAnimationFrame(handles));
  DESK.addEventListener('change', apply);
  place();
})();
