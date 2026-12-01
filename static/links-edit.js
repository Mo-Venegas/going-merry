// Links edit mode (P2b and P2c, 2026-11-17). Sent only to the LAN or Tailscale. Edit button or E; Done or E again leaves.
// In edit mode: a click on a link edits it; drag links to arrange them (touch: press and hold), or focus one and press
// Space, move it with the arrow keys and press Space again; Hide on a link hides it on this page (the Hidden tray at
// the bottom shows them again); categories are renamed, moved, added and deleted on the page or in Page settings ▾;
// "＋ Page" makes a page from a template. Paste a link anywhere (or drop one from another tab) to add it. Every change
// saves at once, says what it did and can be undone (Undo, Ctrl+Z, the toast). The server re-renders #lkmain after
// each change and sends it back; when a change fails, it sends what is saved, so the page undoes what it showed.
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const main = $('#lkmain'), bar = $('#lkbar'), editBtn = $('#lkedit'), q = $('#lq');
  const ed = $('#lked'), lib = $('#lklib'), menu = $('#lkmenu'), newp = $('#lknew'), live = $('#lklive'), F = ed.querySelector('form');
  let D = JSON.parse($('#lkdoc').textContent);
  const editing = () => document.body.classList.contains('editing');
  const isUrl = s => /^(https?:\/\/)?[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/\S*)?$/i.test((s || '').trim());
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const host = u => { try { return new URL(/^https?:/.test(u) ? u : 'https://' + u).host.replace(/^www\./, ''); } catch (_) { return u; } };
  const curPage = () => D.pages.find(p => p.id === window.lkPage()) || D.pages[0];
  const pageEl = () => $(`.lk-pg[data-page="${CSS.escape(curPage().id)}"]`, main);
  const linkName = id => (D.library.find(l => l.id === id) || {name: 'that link'}).name;
  const TNAME = Object.fromEntries(D.templates.map(([k, n]) => [k, n]));
  const say = m => { live.textContent = ''; setTimeout(() => { live.textContent = m; }, 30); };
  // where a link is on a page: '-' Hidden, '' Visible with no category, or a category id
  const whereOn = (p, id) => {
    const it = p.items.find(it => it.link === id);
    if (p.template === 'directory') return it && it.hidden ? '-' : '';
    return it && !it.hidden ? it.group || '' : '-';
  };
  const onAny = id => D.pages.some(p => whereOn(p, id) !== '-');
  const whereOpts = (p, v) => `<option value="-"${v === '-' ? ' selected' : ''}>Hidden</option>`
    + `<option value=""${v === '' ? ' selected' : ''}>${p.template === 'categories' && p.groups.length ? 'Visible, no category' : 'Visible'}</option>`
    + (p.template === 'categories' ? p.groups.map(g => `<option value="${esc(g.id)}"${g.id === v ? ' selected' : ''}>Visible in ${esc(g.name)}</option>`).join('') : '');
  const spec = (p, v) => v === '-' ? {on: false} : p.template === 'categories' ? {on: true, group: v} : {on: true};

  // ---------- saving ----------
  let tt;
  function toast(msg, undoable) {
    let t = $('#lktoast');
    if (!t) { t = document.createElement('div'); t.id = 'lktoast'; t.setAttribute('role', 'status'); document.body.append(t); }
    t.innerHTML = esc(msg) + (undoable ? ' <button class="btn sm">Undo</button>' : '');
    if (undoable) t.querySelector('button').onclick = () => { t.classList.remove('on'); undo(); };
    t.classList.add('on'); clearTimeout(tt); tt = setTimeout(() => t.classList.remove('on'), undoable ? 7000 : 3500);
  }
  function swap(j) {
    D = j.data; main.innerHTML = j.html; window.lkApply && window.lkApply();
    marks();
    if (lib.open) drawLib();
    if (!menu.hidden) drawMenu();
  }
  function marks() {
    const u = bar.querySelector('[data-undo]'); u.disabled = !D.undo; u.title = D.undo ? 'Undo the last change (Ctrl+Z)' : 'Nothing to undo';
  }
  async function post(body) {
    let r, j = {};
    try {
      r = await fetch('/api/links', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({...body, rev: D.rev})});
      j = await r.json();
    } catch (_) { toast("Couldn't reach Merry. Nothing was saved."); throw new Error('network'); }
    if (j.data) swap(j);
    if (!r.ok) { toast(j.error || `That didn't work (${r.status})`); throw new Error(j.error); }
    return j;
  }
  // quiet: no toast; for the sky and shade controls, where the change is visible right away (the owner, 2026-11-21: "I'd rather there
  // be no popup you can see the change happen"). The note still goes to screen readers, and Undo still works.
  const act = (body, quiet) => post(body).then(j => { if (!quiet) toast(j.note, true); say(j.note); return j; }, () => null);
  async function undo() {
    if (!D.undo) { toast('Nothing to undo'); return; }
    const j = await post({op: 'undo'}).catch(() => null);
    if (j) { toast('Undid: ' + j.note); say('Undid: ' + j.note); }
  }

  // ---------- edit mode ----------
  function setEdit(on) {
    if (!on) { lower(true); setMenu(false); setNew(false); }
    document.body.classList.toggle('editing', on);
    bar.hidden = !on;
    window.lkFit && window.lkFit();
    editBtn.setAttribute('aria-pressed', on);   // the label stays "Edit" so the header buttons never move
    try { on ? sessionStorage.setItem('merryLinksEdit', '1') : sessionStorage.removeItem('merryLinksEdit'); } catch (_) {}
  }
  window.lkToggleEdit = () => setEdit(!editing());
  editBtn.addEventListener('click', window.lkToggleEdit);
  try { if (sessionStorage.getItem('merryLinksEdit') || /[?&]edit=1/.test(location.search)) setEdit(true); } catch (_) {}
  marks();

  // clicks on the page in edit mode: Hide/Show, category tools, ＋ Category, renaming, and a link opens its editor
  let justDragged = 0;
  main.addEventListener('click', e => {
    if (!editing()) return;
    if (Date.now() - justDragged < 350) { e.preventDefault(); e.stopPropagation(); return; }   // the click that ends a drag
    const p = curPage(), t = e.target;
    const hs = t.closest('[data-hide],[data-show]');
    if (hs) {
      e.preventDefault(); e.stopPropagation();
      act({op: 'hide', page: p.id, id: hs.closest('.lk').dataset.id, hidden: hs.hasAttribute('data-hide')});
      return;
    }
    const tray = t.closest('.lk-offgroup');
    if (tray && t.closest('[data-showall]')) {
      act({op: 'hide', page: p.id, hidden: false, ids: $$('.lk', tray).map(x => x.dataset.id)}); return;
    }
    if (tray && t.closest('[data-pick]')) { setPicking(tray, true); return; }
    if (tray && t.closest('[data-pickcancel]')) { setPicking(tray, false); return; }
    if (tray && t.closest('[data-showpicked]')) {
      const ids = $$('.lk.picked', tray).map(x => x.dataset.id);
      if (ids.length) act({op: 'hide', page: p.id, hidden: false, ids});
      return;
    }
    if (tray && tray.classList.contains('picking') && t.closest('.lk')) {    // picking: a click selects instead
      e.preventDefault(); e.stopPropagation();
      const k = t.closest('.lk'); k.classList.toggle('picked'); k.setAttribute('aria-pressed', k.classList.contains('picked'));
      pickCount(tray); return;
    }
    const g = t.closest('.lk-group:not(.lk-offgroup)');
    if (t.closest('[data-gdel]') && g) { act({op: 'group_delete', page: p.id, group: g.dataset.group}); return; }
    if (t.closest('[data-gopts]') && g) { catMenu(g, t.closest('[data-gopts]')); return; }
    if (t.closest('[data-gmove]') && g) { moveGroup(g.dataset.group, +t.closest('[data-gmove]').dataset.gmove); return; }
    if (t.closest('[data-addcat]')) { addCatInline(t.closest('[data-addcat]')); return; }
    if (g && t.closest('h2') && !t.closest('input')) { renameInline(g, t.closest('h2')); return; }
    const k = t.closest('.lk');
    if (k) { e.preventDefault(); e.stopPropagation(); openEditor(k.dataset.id); }
  }, true);
  // ⚙ on a category: its columns (Auto, or 1 to 6) and its link size (the page's, or Small, Medium, Large)
  let cm = null;
  function catMenu(g, btn) {
    if (cm) { cm.remove(); if (cm._g === g.dataset.group) { cm = null; return; } }
    cm = document.createElement('div'); cm.className = 'lk-menu lk-catmenu'; cm._g = g.dataset.group;
    const cols = +g.dataset.cols || 0, size = g.dataset.size || '';
    cm.innerHTML = `<section><h3>${esc($('h2', g).textContent)}</h3>
      <div class=mn-row><span>Columns</span><div class=mn-looks>${[0, 1, 2, 3, 4, 5, 6].map(c => `<button type=button data-ccols=${c} aria-pressed=${c === cols}>${c || 'Auto'}</button>`).join('')}</div></div>
      <div class=mn-row><span>Size</span><div class=mn-looks>${[['', 'Page'], ['s', 'S'], ['m', 'M'], ['l', 'L']].map(([k, n]) => `<button type=button data-csize="${k}" aria-pressed=${k === size}>${n}</button>`).join('')}</div></div>
      <small>Height: drag the bottom edge. It never goes below what the links need.</small></section>`;
    document.body.append(cm);
    const r = btn.getBoundingClientRect();
    cm.style.position = 'fixed'; cm.style.top = Math.round(r.bottom + 6) + 'px'; cm.style.left = Math.round(Math.min(innerWidth - 336, Math.max(8, r.right - 320))) + 'px'; cm.style.width = '320px';
    cm.addEventListener('click', e => {
      const c = e.target.closest('[data-ccols]'), z = e.target.closest('[data-csize]'); if (!c && !z) return;
      const body = {op: 'group_update', page: curPage().id, group: cm._g};
      if (c) body.cols = +c.dataset.ccols; else body.size = z.dataset.csize;
      cm.remove(); cm = null; act(body);
    });
  }
  document.addEventListener('click', e => { if (cm && !e.composedPath().includes(cm) && !e.target.closest('[data-gopts]')) { cm.remove(); cm = null; } });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && cm) { cm.remove(); cm = null; } });
  function setPicking(tray, on) {
    tray.classList.toggle('picking', on);
    $$('.lk', tray).forEach(k => { k.classList.remove('picked'); if (on) k.setAttribute('aria-pressed', 'false'); else k.removeAttribute('aria-pressed'); });
    $('[data-pick]', tray).hidden = on; $('[data-showall]', tray).hidden = on;
    $('[data-showpicked]', tray).hidden = !on; $('[data-pickcancel]', tray).hidden = !on;
    pickCount(tray);
    if (on) say('Click links to select them, then Show selected');
  }
  function pickCount(tray) {
    const n = $$('.lk.picked', tray).length, b = $('[data-showpicked]', tray);
    b.textContent = n ? `Show ${n} selected` : 'Show selected'; b.disabled = !n;
  }
  function moveGroup(gid, d) {
    if (placeGroup(gid, {swap: d})) return;
    const p = curPage(), i = p.groups.findIndex(g => g.id === gid), j = i + d;
    if (i < 0 || j < 0 || j >= p.groups.length) return;
    act({op: 'group_move', page: p.id, group: gid, before: d < 0 ? p.groups[j].id : (p.groups[j + 1] || {}).id || ''});
  }
  function inlineInput(el, value, placeholder, done) {
    const inp = document.createElement('input');
    inp.className = 'lk-inline'; inp.value = value; inp.maxLength = 60; inp.placeholder = placeholder; inp.setAttribute('aria-label', placeholder);
    const back = el.cloneNode(true); el.replaceWith(inp); inp.focus(); inp.select();
    let over = false;
    const end = ok => { if (over) return; over = true; const v = inp.value.trim(); inp.replaceWith(back); if (ok && v && v !== value) done(v); };
    inp.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); end(true); } else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); end(false); } });
    inp.addEventListener('blur', () => end(true));
  }
  function renameInline(g, h2) { inlineInput(h2, h2.textContent, 'Category name', v => act({op: 'group_update', page: curPage().id, group: g.dataset.group, name: v})); }
  function addCatInline(btn) { inlineInput(btn, '', 'New category name', v => act({op: 'group_add', page: curPage().id, name: v})); }

  document.addEventListener('click', e => {
    const b = e.target.closest('[data-add],[data-lib],[data-undo],[data-opts],[data-done],[data-newpage]');
    const path = e.composedPath();                 // (the clicked button may have been redrawn away by now)
    if (!menu.hidden && !path.includes(menu.parentNode)) setMenu(false);      // a click anywhere else closes Page settings
    if (!newp.hidden && !path.includes(newp) && !e.target.closest('[data-newpage]')) setNew(false);
    if (!b) return;
    if (b.hasAttribute('data-add')) { if (lib.open) { lib._reopen = true; lib.close(); } openEditor(null); }
    else if (b.hasAttribute('data-lib')) openLib();
    else if (b.hasAttribute('data-undo')) undo();
    else if (b.hasAttribute('data-opts')) setMenu(menu.hidden);
    else if (b.hasAttribute('data-newpage')) { if (Date.now() - justDragged > 350) setNew(newp.hidden); }
    else setEdit(false);
  });
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z' && editing() && !document.querySelector('dialog[open]')
        && !(e.target.closest && e.target.closest('input,textarea'))) { e.preventDefault(); undo(); }
  });

  // ---------- quick add: paste anywhere in edit mode, or drop a link from another tab or app ----------
  window.lkQuickAdd = url => { setEdit(true); openEditor(null, url); };
  document.addEventListener('paste', e => {
    if (!editing() || document.querySelector('dialog[open]') || (e.target.closest && e.target.closest('input,textarea'))) return;
    const t = (e.clipboardData.getData('text') || '').trim();
    if (isUrl(t)) { e.preventDefault(); window.lkQuickAdd(t); }
  });
  const dropUrl = dt => {
    const u = (dt.getData('text/uri-list') || '').split(/\r?\n/).find(l => l && !l.startsWith('#')) || dt.getData('text/plain');
    return isUrl(u) ? u.trim() : '';
  };
  // A native drag that starts on this page (a tile, a search hit) is not a new link (the owner, 2026-11-17: dropping one used
  // to open "Add link" with the same address). In edit mode links don't drag natively at all: arranging uses pointer
  // events below. Outside edit mode they still drag out to the bookmarks bar or another tab.
  let innerDrag = false;
  document.addEventListener('dragstart', e => {
    if (editing() && e.target.closest && e.target.closest('.lk,.lk-hit,.lk-tab,.lk-group')) { e.preventDefault(); return; }
    innerDrag = true;
  });
  document.addEventListener('dragend', () => { innerDrag = false; document.body.classList.remove('lk-dropping'); });
  document.addEventListener('dragover', e => {
    if (innerDrag || document.querySelector('dialog[open]')) return;
    const ty = [...e.dataTransfer.types];
    if (ty.includes('text/uri-list') || ty.includes('text/plain')) { e.preventDefault(); document.body.classList.add('lk-dropping'); }
  });
  document.addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('lk-dropping'); });
  document.addEventListener('drop', e => {
    document.body.classList.remove('lk-dropping');
    if (innerDrag || document.querySelector('dialog[open]')) return;
    const u = dropUrl(e.dataTransfer);
    if (u) { e.preventDefault(); window.lkQuickAdd(u); }
  });

  // ---------- arranging: drag with the mouse or a finger (pointer events), or lift with the keyboard ----------
  // Links: while dragging, the others shift to make room (they slide, so you can follow them); holding over the middle
  // of another link marks it and dropping there swaps the two. Categories drag by their header, tabs by themselves.
  // Native HTML drag and drop isn't used: most phone browsers don't run it. Touch needs a press and hold (400 ms),
  // so a plain swipe still scrolls. Esc cancels. One save per drop.
  let drag = null;
  const tilesOf = pe => $$('.lk', pe).filter(t => !t.closest('.lk-offgroup'));
  const arrangeable = pe => pe && pe.dataset.tpl !== 'directory';
  function flip(scope, fn, sel = '.lk,.lk-group,.lk-tab') {   // move things in the DOM, then slide them from where they were
    const els = $$(sel, scope), before = new Map(els.map(x => [x, x.getBoundingClientRect()]));
    fn();
    for (const x of els) {
      if (x.classList.contains('lk-placeholder') || x.classList.contains('lk-moving')) continue;
      const a = before.get(x), b = x.getBoundingClientRect();
      if (!a || (Math.abs(a.left - b.left) < 1 && Math.abs(a.top - b.top) < 1)) continue;
      x.style.transition = 'none'; x.style.transform = `translate(${a.left - b.left}px,${a.top - b.top}px)`;
      requestAnimationFrame(() => { x.style.transition = 'transform .16s ease'; x.style.transform = ''; });
    }
  }
  main.addEventListener('pointerdown', e => {
    if (!editing() || e.button > 0 || drag || lifted) return;
    const t = e.target;
    if (t.closest('.lk-act,input,select,textarea,.lk-gtools,.lk-addcat,.lk-newpage')) return;
    let kind = null, el = null;
    const pe = t.closest('.lk-pg'), wide = !matchMedia('(max-width:720px)').matches;
    if (t.closest('.lk-rs') && wide) { el = t.closest('.lk-group'); kind = 'resize'; }
    else if ((el = t.closest('.lk')) && pe && arrangeable(pe) && !el.closest('.lk-offgroup')) kind = 'link';
    else if ((el = t.closest('.lk-blocks > .lk-group')) && t.closest('.lk-group > header') && wide) kind = 'block';
    else if ((el = t.closest('.lk-group:not(.lk-offgroup)')) && t.closest('.lk-group > header') && pe && pe.dataset.tpl === 'categories') kind = 'group';
    else if ((el = t.closest('.lk-tab[data-page]'))) kind = 'tab';
    if (!kind) return;
    drag = {kind, el, pe, id: e.pointerId, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, touch: e.pointerType !== 'mouse', live: false};
    if (kind === 'resize') { drag.ax = t.closest('.lk-rs').dataset.ax || 'se'; e.preventDefault(); begin(); return; }       // the corner handle: no hold needed, even on touch
    if (drag.touch) drag.timer = setTimeout(() => { if (drag && !drag.live) begin(); }, 400);
  });
  document.addEventListener('pointermove', e => {
    if (!drag || e.pointerId !== drag.id) return;
    drag.x = e.clientX; drag.y = e.clientY;
    if (!drag.live) {
      const far = Math.hypot(drag.x - drag.x0, drag.y - drag.y0);
      if (drag.touch) { if (far > 10) { clearTimeout(drag.timer); drag = null; } return; }   // a swipe: let it scroll
      if (far < 6) return;
      begin();
    }
    e.preventDefault();
    follow();
  });
  document.addEventListener('pointerup', e => { if (drag && e.pointerId === drag.id) { if (drag.live) finish(); else { clearTimeout(drag.timer); drag = null; } } });
  document.addEventListener('pointercancel', e => { if (drag && e.pointerId === drag.id) { if (drag.live) cancel(); else { clearTimeout(drag.timer); drag = null; } } });
  document.addEventListener('touchmove', e => { if (drag && drag.live) e.preventDefault(); }, {passive: false});
  document.addEventListener('contextmenu', e => { if (drag) e.preventDefault(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && drag && drag.live) { e.preventDefault(); e.stopPropagation(); cancel(); } }, true);
  function begin() {
    const d = drag, r = d.el.getBoundingClientRect();
    clearTimeout(d.timer);
    if (d.kind === 'block' || d.kind === 'resize') return beginBlock(d, r);
    d.live = true; d.origin = [d.el.parentNode, d.el.nextSibling]; d.dx = d.x0 - r.left; d.dy = d.y0 - r.top;
    const g = d.kind === 'group' ? document.createElement('div') : d.el.cloneNode(true);
    if (d.kind === 'group') { g.className = 'lk-gghost'; g.textContent = $('h2', d.el).textContent; d.dx = 20; d.dy = 18; }
    else {                                       // a link in a block is zoomed (--k); the ghost scales instead
      const z = parseFloat(getComputedStyle(d.el).zoom) || 1;
      g.style.width = r.width / z + 'px'; g.style.height = r.height / z + 'px';
      if (z !== 1) { g.style.zoom = 1; g.style.transformOrigin = '0 0'; g.style.scale = z; }
    }
    g.classList.add('lk-ghost'); g.removeAttribute('id');
    (d.kind === 'link' ? d.pe : document.body).append(g);
    d.ghost = g;
    d.el.classList.add('lk-placeholder');
    document.body.classList.add('lk-dragging');
    if (d.touch && navigator.vibrate) try { navigator.vibrate(12); } catch (_) {}
    say(d.kind === 'link' ? `Moving ${d.el.dataset.name}` : d.kind === 'group' ? `Moving the category ${$('h2', d.el).textContent}` : `Moving the tab ${d.el.textContent}`);
    follow();
    tick();
  }
  function tick() {                                // scroll while the pointer is near the top or bottom edge
    if (!drag || !drag.live) return;
    const sc = getComputedStyle(main.parentNode).overflowY === 'auto' ? main.parentNode : document.scrollingElement;
    const r = sc === document.scrollingElement ? {top: 0, bottom: innerHeight} : sc.getBoundingClientRect();
    const v = drag.y < r.top + 70 ? -Math.ceil((r.top + 70 - drag.y) / 6) : drag.y > r.bottom - 90 ? Math.ceil((drag.y - r.bottom + 90) / 6) : 0;
    if (v) { sc.scrollTop += v; follow(); }
    requestAnimationFrame(tick);
  }
  function setSwap(t) {
    const d = drag;
    if (d.swap === t) return;
    if (d.swap) d.swap.classList.remove('lk-swap');
    d.swap = t;
    if (t) {
      t.classList.add('lk-swap');
      flip(d.pe, () => d.origin[0].insertBefore(d.el, d.origin[1] && d.origin[1].parentNode === d.origin[0] ? d.origin[1] : null));
    }
  }
  function follow() {
    const d = drag;
    if (d.kind === 'block' || d.kind === 'resize') return followBlock(d);
    d.ghost.style.left = (d.x - d.dx) + 'px'; d.ghost.style.top = (d.y - d.dy) + 'px';
    const under = document.elementFromPoint(d.x, d.y);
    if (!under) return;
    if (d.kind === 'link') {
      const t = under.closest('.lk');
      if (t && t !== d.el && d.pe.contains(t) && !t.closest('.lk-offgroup')) {
        const r = t.getBoundingClientRect(), cx = (d.x - r.left) / r.width, cy = (d.y - r.top) / r.height;
        if (cx > .28 && cx < .72 && cy > .22 && cy < .78) { setSwap(t); return; }
        setSwap(null);
        const col = getComputedStyle(t.parentNode).display === 'grid' && getComputedStyle(t.parentNode).gridTemplateColumns.split(' ').length === 1;
        const after = col ? cy > .5 : cx > .5;
        if ((after ? t.nextElementSibling : t.previousElementSibling) === d.el) return;
        flip(d.pe, () => t.parentNode.insertBefore(d.el, after ? t.nextSibling : t));
        return;
      }
      if (t === d.el || (d.swap && t === d.swap)) return;
      setSwap(null);
      const g = under.closest('.lk-group:not(.lk-offgroup)');      // the empty part of a category: to its end
      if (g && d.pe.contains(g)) {
        const grid = $('.lk-grid', g);
        if (grid && d.el.parentNode !== grid) flip(d.pe, () => grid.append(d.el));
      }
    } else if (d.kind === 'group') {
      const g = under.closest('.lk-group:not(.lk-offgroup)');
      if (!g || g === d.el || !d.pe.contains(g)) return;
      const r = g.getBoundingClientRect(), after = (d.x - r.left) / r.width > .5;
      if ((after ? g.nextElementSibling : g.previousElementSibling) === d.el) return;
      flip(d.pe, () => g.parentNode.insertBefore(d.el, after ? g.nextSibling : g));
    } else {
      const t = under.closest('.lk-tab[data-page]');
      if (!t || t === d.el) return;
      const r = t.getBoundingClientRect(), after = (d.x - r.left) / r.width > .5;
      if ((after ? t.nextElementSibling : t.previousElementSibling) === d.el) return;
      flip(t.parentNode, () => t.parentNode.insertBefore(d.el, after ? t.nextSibling : t));
    }
  }
  function cleanup() {
    const d = drag; drag = null;
    if (!d) return d;
    d.ghost && d.ghost.remove();
    d.el.classList.remove('lk-placeholder', 'lk-moving');
    d.tag && d.tag.remove();
    if (d.swap) d.swap.classList.remove('lk-swap');
    document.body.classList.remove('lk-dragging');
    justDragged = Date.now();
    return d;
  }
  function putBack(d) { d.origin[0].insertBefore(d.el, d.origin[1] && d.origin[1].parentNode === d.origin[0] ? d.origin[1] : null); }
  function cancel() {
    const d = cleanup(); if (!d) return;
    if (d.snap) { setBlocks(d.bl, d.snap); say('Move cancelled'); return; }
    putBack(d); say('Move cancelled');
  }
  const moved = d => d.el.parentNode !== d.origin[0] || d.el.nextSibling !== d.origin[1];
  function finish() {
    const d = cleanup(); if (!d) return;
    if (d.kind === 'link') return dropLink(d);
    if (d.snap) return dropBlock(d);
    if (!moved(d)) return;
    if (d.kind === 'group') {
      let n = d.el.nextElementSibling; while (n && !(n.matches('.lk-group') && !n.matches('.lk-offgroup'))) n = n.nextElementSibling;
      saveMove(d, {op: 'group_move', page: curPage().id, group: d.el.dataset.group, before: n ? n.dataset.group : ''});
    } else {
      let n = d.el.nextElementSibling; while (n && !n.matches('.lk-tab[data-page]')) n = n.nextElementSibling;
      saveMove(d, {op: 'page_move', page: d.el.dataset.page, before: n ? n.dataset.page : ''});
    }
  }
  function dropLink(d) {
    const p = curPage(), id = d.el.dataset.id;
    if (d.swap) return saveMove(d, {op: 'move', page: p.id, id, swap: d.swap.dataset.id});
    if (!moved(d)) return;
    let n = d.el.nextElementSibling; while (n && !n.matches('.lk')) n = n.nextElementSibling;   // (row breaks are skipped)
    const g = d.el.closest('.lk-group');
    saveMove(d, {op: 'move', page: p.id, id, group: g ? g.dataset.group : '', before: n ? n.dataset.id : ''});
  }
  function saveMove(d, body) {
    post(body).then(j => { toast(j.note, true); say(j.note); }, err => { if (err && err.message === 'network') putBack(d); });
  }

  // ---------- the Categories page's block grid: move a category by its header, resize it by its corner ----------
  // 24 columns, 12 rows a screen. A block that lands on others pushes them down (the others keep
  // their places otherwise); a block can't be narrower than 2 columns or lower than 1 row. Phones stack the blocks.
  const COLS = 24;
  // h: the height shown (never under what the links need); uh: the height you set, which is what's saved
  const boxOf = g => ({id: g.dataset.group, x: +g.dataset.x, y: +g.dataset.y, w: +g.dataset.w, h: +g.dataset.he || +g.dataset.h, uh: +g.dataset.h});
  const hits = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  // The block being moved or resized goes exactly where it's put (free placement: empty space can stay empty, the owner,
  // 2026-11-17: "it won't go to the bottom left"). Only blocks it lands on move: down, just far enough to clear it,
  // and whatever they in turn land on. Nothing floats up on its own.
  function arrange(boxes, fixed) {
    const out = [fixed], rest = boxes.filter(b => b.id !== fixed.id).map(b => ({...b})).sort((a, b) => a.y - b.y || a.x - b.x);
    for (const b of rest) {
      let c; while ((c = out.find(o => hits(o, b)))) b.y = c.y + c.h;
      out.push(b);
    }
    return out;
  }
  function setBlocks(bl, boxes) {
    flip(bl, () => {                             // (only the blocks slide; the links inside just re-lay out)
      for (const b of boxes) {
        const g = bl.querySelector(`.lk-group[data-group="${CSS.escape(b.id)}"]`); if (!g) continue;
        Object.assign(g.dataset, {x: b.x, y: b.y, w: b.w, h: b.uh ?? b.h, he: b.h});
        g.style.gridColumn = `${b.x + 1} / span ${b.w}`; g.style.gridRow = `${b.y + 1} / span ${b.h}`; g.style.order = b.y * 24 + b.x;
      }
      window.lkFit && window.lkFit();             // heights follow the links, and overlaps are pushed down
    }, ':scope > .lk-group');
  }
  function cell(bl) {                            // one step across and down (the cells are squares)
    const r = bl.getBoundingClientRect(), gap = parseFloat(getComputedStyle(bl).columnGap) || 12, s = (r.width + gap) / COLS;
    return {r, cw: s, rh: s};
  }
  function beginBlock(d, r) {
    d.live = true; d.bl = d.el.parentNode;
    d.snap = [...d.bl.querySelectorAll(':scope > .lk-group')].map(boxOf);
    d.me = boxOf(d.el); d.grab = {x: d.x0 - r.left, y: d.y0 - r.top};
    d.el.classList.add('lk-moving'); document.body.classList.add('lk-dragging');
    if (d.kind === 'resize') { d.tag = document.createElement('span'); d.tag.className = 'lk-sizetag'; d.el.append(d.tag); d.tag.textContent = `${d.me.w} × ${d.me.h}`; }
    say(d.kind === 'resize' ? `Resizing ${$('h2', d.el).textContent}` : `Moving the category ${$('h2', d.el).textContent}`);
    tick();
  }
  function followBlock(d) {
    const {r, cw, rh} = cell(d.bl), m = {...d.me};
    let swapWith = null;
    if (d.kind === 'block') {
      // over the middle of another block: swap the two (the owner: things moved each other "too easily")
      const px = (d.x - r.left) / cw, py = (d.y - r.top) / rh;
      const o = d.snap.find(b => b.id !== m.id && px > b.x + b.w * .25 && px < b.x + b.w * .75 && py > b.y + b.h * .2 && py < b.y + b.h * .8);
      if (o) swapWith = o;
      else {
        m.x = Math.max(0, Math.min(COLS - m.w, Math.round((d.x - d.grab.x - r.left) / cw)));
        m.y = Math.max(0, Math.round((d.y - d.grab.y - r.top) / rh));
      }
    } else {
      if (d.ax !== 's') m.w = Math.max(3, Math.min(COLS - m.x, Math.round((d.x - r.left) / cw - m.x)));
      if (d.ax !== 'e') { m.h = Math.max(2, Math.min(60, Math.round((d.y - r.top) / rh - m.y))); m.uh = m.h; }
      d.tag.textContent = `${m.w} × ${m.h}`;
    }
    const key = swapWith ? 'swap:' + swapWith.id : [m.x, m.y, m.w, m.h].join();
    if (d.at === key) return;
    d.at = key;
    d.bl.querySelectorAll('.lk-swap').forEach(x => x.classList.remove('lk-swap'));
    if (swapWith) {
      const me = d.snap.find(b => b.id === m.id);
      const a = {...me, x: Math.min(swapWith.x, COLS - me.w), y: swapWith.y}, b = {...swapWith, x: Math.min(me.x, COLS - swapWith.w), y: me.y};
      setBlocks(d.bl, arrange(d.snap.map(x => x.id === b.id ? b : x), a));
      const el = d.bl.querySelector(`.lk-group[data-group="${CSS.escape(swapWith.id)}"]`); if (el) el.classList.add('lk-swap');
    } else setBlocks(d.bl, arrange(d.snap, m));
  }
  function dropBlock(d) {
    const now = [...d.bl.querySelectorAll(':scope > .lk-group')].map(boxOf);
    const changed = now.filter(b => { const o = d.snap.find(x => x.id === b.id); return !o || o.x !== b.x || o.y !== b.y || o.w !== b.w || o.h !== b.h; });
    if (!changed.length) return;
    d.bl.querySelectorAll('.lk-swap').forEach(x => x.classList.remove('lk-swap'));
    const places = Object.fromEntries(now.map(b => [b.id, {x: b.x, y: b.y, w: b.w, h: b.uh || b.h}]));   // the whole layout, so nothing shifts on reload
    post({op: 'group_place', page: curPage().id, places, main: d.me.id, what: d.kind === 'resize' ? 'resize' : 'move'})
      .then(j => { toast(j.note, true); say(j.note); }, err => { if (err && err.message === 'network') setBlocks(d.bl, d.snap); });
  }
  // Page settings → Tidy up (close the gaps: every block moves up as far as it can, nothing else changes) and
  // Arrange evenly (rows that fill the width, two or three blocks a row, each as wide as its share of the links)
  function arrangeAll(how) {
    const bl = pageEl() && $('.lk-blocks', pageEl()); if (!bl) return;
    const gs = [...bl.querySelectorAll(':scope > .lk-group')].filter(g => getComputedStyle(g).display !== 'none');
    const boxes = gs.map(boxOf).sort((a, b) => a.y - b.y || a.x - b.x);
    let out = [];
    if (how === 'up') {
      for (const b of boxes) { while (b.y > 0 && !out.some(o => hits(o, {...b, y: b.y - 1}))) b.y--; out.push(b); }
    } else {
      // rows inside a one-column margin each side (the owner: "it defaulted to using the whole width instead of having some
      // class"), each block as wide as its share of the links; heights back to what the links need
      const n = boxes.length, per = n <= 2 ? n : n === 4 ? 2 : 3, links = id => $$('.lk-grid > .lk', gs.find(g => g.dataset.group === id)).length || 1;
      const L = 1, SPAN = COLS - 2 * L;
      let y = 0;
      for (let i = 0; i < n; i += per) {
        const row = boxes.slice(i, i + per), tot = row.reduce((a, b) => a + links(b.id) + 2, 0);
        let x = L;
        row.forEach((b, k) => {
          const w = k === row.length - 1 ? L + SPAN - x : Math.max(5, Math.round(SPAN * (links(b.id) + 2) / tot));
          out.push({...b, x, y, w, h: 2, uh: 0}); x += w;
        });
        y += 2;
      }
      setBlocks(bl, out);                          // measure the new heights, then close the gaps they leave
      out = [...bl.querySelectorAll(':scope > .lk-group')].map(boxOf).sort((a, b) => a.y - b.y || a.x - b.x);
      const up = [];
      for (const b of out) { while (b.y > 0 && !up.some(o => hits(o, {...b, y: b.y - 1}))) b.y--; up.push(b); }
      out = up;
    }
    // a row's blocks share its tallest height, so the row ends level
    if (how !== 'up') for (const b of out) b.uh = Math.max(...out.filter(o => o.y === b.y).map(o => o.h));
    const places = Object.fromEntries(out.map(b => [b.id, {x: b.x, y: b.y, w: b.w, h: b.uh || b.h}]));
    act({op: 'group_place', page: curPage().id, places, main: out[0] && out[0].id, what: how === 'up' ? 'tidy' : 'even'});
  }
  // the no-drag way: Page settings sets a category's size; ‹ › on a block swaps it with the one before or after it
  function placeGroup(gid, change) {
    const bl = pageEl() && $('.lk-blocks', pageEl()); if (!bl) return false;
    const boxes = [...bl.querySelectorAll(':scope > .lk-group')].map(boxOf), me = boxes.find(b => b.id === gid); if (!me) return false;
    let out;
    if (change.swap) {
      const order = [...boxes].sort((a, b) => a.y - b.y || a.x - b.x), i = order.indexOf(me), o = order[i + change.swap];
      if (!o) return true;
      const a = {...me, x: Math.min(o.x, COLS - me.w), y: o.y}, b = {...o, x: Math.min(me.x, COLS - o.w), y: me.y};
      out = arrange(arrange(boxes, b), a);
    } else out = arrange(boxes, {...me, ...change, ...(change.h ? {uh: change.h} : {}), x: Math.min(me.x, COLS - (change.w || me.w))});
    const moved = out.some(b => { const o = boxes.find(x => x.id === b.id); return o.x !== b.x || o.y !== b.y || o.w !== b.w || o.h !== b.h; });
    const places = Object.fromEntries(out.map(b => [b.id, {x: b.x, y: b.y, w: b.w, h: b.uh || b.h}]));
    if (moved) act({op: 'group_place', page: curPage().id, places, main: gid, what: change.swap ? 'move' : 'resize'});
    return true;
  }

  // the keyboard way: focus a link, Space picks it up, arrows move it, Space drops it, Esc puts it back
  let lifted = null;
  function lift(el) {
    lifted = {el, origin: [el.parentNode, el.nextSibling], pe: el.closest('.lk-pg')};
    el.classList.add('lk-lifted'); document.body.classList.add('lk-lifting');
    say(`Picked up ${el.dataset.name}. Arrow keys move it, Space drops it, Escape puts it back.`);
  }
  function lower(cancelled) {
    const l = lifted; if (!l) return;
    lifted = null;
    l.el.classList.remove('lk-lifted'); document.body.classList.remove('lk-lifting');
    if (cancelled) { putBack(l); say('Move cancelled'); return; }
    dropLink({...l, swap: null});
    l.el.focus();
  }
  function step(key) {
    const l = lifted, all = tilesOf(l.pe), i = all.indexOf(l.el);
    all.forEach(x => { x.style.transition = 'none'; x.style.transform = ''; });      // measure where things are, not where they're sliding
    let t = null, after = false;
    if (key === 'ArrowLeft' || key === 'ArrowRight') { after = key === 'ArrowRight'; t = all[i + (after ? 1 : -1)]; }
    else {                                       // the nearest link in the row above or below
      const r = l.el.getBoundingClientRect(), down = key === 'ArrowDown';
      const rows = all.filter(x => x !== l.el).map(x => [x, x.getBoundingClientRect()]).filter(([, b]) => down ? b.top > r.top + r.height / 2 : b.bottom < r.top + r.height / 2);
      if (rows.length) {
        const y = down ? Math.min(...rows.map(([, b]) => b.top)) : Math.max(...rows.map(([, b]) => b.top));
        t = rows.filter(([, b]) => Math.abs(b.top - y) < 4).sort((a, b) => Math.abs(a[1].left - r.left) - Math.abs(b[1].left - r.left))[0][0];
        after = down;
      }
    }
    if (!t) return;
    flip(l.pe, () => t.parentNode.insertBefore(l.el, after ? t.nextSibling : t));
    l.el.focus(); l.el.scrollIntoView({block: 'nearest'});
    const now = tilesOf(l.pe), g = l.el.closest('.lk-group');
    say(`${now.indexOf(l.el) + 1} of ${now.length}${g ? ', in ' + $('h2', g).textContent : ''}`);
  }
  main.addEventListener('keydown', e => {
    if (!editing() || !e.target.matches || !e.target.matches('.lk')) return;
    const el = e.target;
    if (lifted) {
      if (e.key.startsWith('Arrow')) { e.preventDefault(); step(e.key); }
      else if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); lower(false); }
      else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); lower(true); el.focus(); }
      else if (e.key === 'Tab') lower(true);
      return;
    }
    if (e.key === ' ' && arrangeable(el.closest('.lk-pg')) && !el.closest('.lk-offgroup')) { e.preventDefault(); lift(el); }
    else if (e.key === 'h' || e.key === 'H') { e.preventDefault(); act({op: 'hide', page: curPage().id, id: el.dataset.id, hidden: !el.closest('.lk-offgroup')}); }
  });

  // ---------- the link editor ----------
  const fx = n => F.elements[n];
  const up = $('.ed-up', ed);
  const cands = $('.ed-cands', ed), sw = $('.ed-swatches', ed), status = $('.ed-status', ed), prev = $('.ed-prev', ed);
  let cur = null, icon = null, touched = {}, lookSeq = 0;
  const lastWhere = {};          // page id → where the last new link went, so the next one starts there
  const hex6 = c => /^#[0-9a-f]{3}$/i.test(c) ? '#' + [...c.slice(1)].map(x => x + x).join('') : (/^#[0-9a-f]{6}$/i.test(c) ? c : '#1d2b38');
  function iconSrc(i) { return !i ? '' : i.kind === 'file' ? '/icons/' + i.file : i.kind === 'data' ? i.data : ''; }
  function drawPrev() {
    const name = fx('name').value.trim() || host(fx('url').value) || 'New link', src = iconSrc(icon);
    prev.style.setProperty('--c', fx('color').value);
    $('.lk-ic', prev).className = 'lk-ic' + (src ? '' : ' letter');
    $('.lk-ic', prev).innerHTML = src ? `<img src="${esc(src)}" alt="">` : esc(name[0].toUpperCase());
    $('b', prev).textContent = name; $('small', prev).textContent = host(fx('url').value);
    $('.lk-ic', prev).style.setProperty('--is', fx('scale').value);
    $('.ed-scale output', ed).textContent = Math.round(fx('scale').value * 100) + '%';
  }
  function addCand(i, label, pick) {
    const key = i.kind === 'file' ? i.file : i.kind === 'data' ? i.data : 'none';
    if ($$('button', cands).some(b => b._key === key)) return;
    const b = document.createElement('button');
    b.type = 'button'; b._key = key; b._icon = i; b.className = 'ed-cand';
    b.innerHTML = (i.kind === 'none' ? '<span class="ed-ci letter">Aa</span>' : `<span class=ed-ci><img src="${esc(iconSrc(i))}" alt=""></span>`) + `<small>${esc(label)}</small>`;
    b.onclick = () => choose(i, true);
    i.kind === 'none' ? cands.append(b) : cands.insertBefore(b, $$('button', cands).find(x => x._icon.kind === 'none') || null);
    cands.append(up);            // Upload stays the last tile in the row
    if (pick) choose(i, false);
  }
  function choose(i, byHand) {
    icon = i; if (byHand) touched.icon = true;
    $$('button', cands).forEach(b => b.setAttribute('aria-pressed', b._icon === i));
    drawPrev();
    suggest(iconSrc(i)).then(cols => {
      if (icon !== i) return;
      sw.innerHTML = [...new Set([...cols, '#1d2b38'])].map(c => `<button type=button style="--s:${c}" data-c="${c}" title="${c}" aria-label="Colour ${c}"></button>`).join('');
      if (cols[1] && !touched.color && !cur) { fx('color').value = cols[1]; drawPrev(); }
    });
  }
  sw.addEventListener('click', e => { const b = e.target.closest('[data-c]'); if (b) { fx('color').value = b.dataset.c; touched.color = true; drawPrev(); } });
  // colours from the icon: the main hue, a darker one (the default, like Heimdall's tiles), a deep one
  function suggest(src) {
    return new Promise(res => {
      if (!src) return res([]);
      const img = new Image();
      img.onload = () => {
        const c = document.createElement('canvas'); c.width = c.height = 40;
        const x = c.getContext('2d'); let d;
        try { x.drawImage(img, 0, 0, 40, 40); d = x.getImageData(0, 0, 40, 40).data; } catch (_) { return res([]); }
        const bins = Array.from({length: 13}, () => ({w: 0, r: 0, g: 0, b: 0}));
        for (let p = 0; p < d.length; p += 4) {
          if (d[p + 3] < 140) continue;
          const [r, g, b] = [d[p], d[p + 1], d[p + 2]], mx = Math.max(r, g, b), mn = Math.min(r, g, b), s = mx ? (mx - mn) / mx : 0;
          let k = 12, w = 0.15;                                       // bin 12: greys
          if (s > 0.25 && mx > 40) {
            let h = mx === r ? ((g - b) / (mx - mn)) % 6 : mx === g ? (b - r) / (mx - mn) + 2 : (r - g) / (mx - mn) + 4;
            k = Math.floor(((h * 60 + 360) % 360) / 30); w = s;
          }
          Object.assign(bins[k], {w: bins[k].w + w, r: bins[k].r + r * w, g: bins[k].g + g * w, b: bins[k].b + b * w});
        }
        const top = bins.slice(0, 12).sort((a, b) => b.w - a.w)[0];
        const pick = top.w > bins[12].w * 0.2 && top.w > 2 ? top : bins[12];
        if (!pick.w) return res([]);
        const rgb = [pick.r, pick.g, pick.b].map(v => v / pick.w);
        const mix = (t) => '#' + rgb.map((v, i) => Math.round(v * t + [11, 23, 34][i] * (1 - t)).toString(16).padStart(2, '0')).join('');
        res([mix(1), mix(0.5), mix(0.28)]);
      };
      img.onerror = () => res([]);
      img.src = src;
    });
  }
  function readImage(file) {
    if (!file || !/^image\//.test(file.type)) return;
    if (file.size > 512 * 1024) { status.textContent = 'That image is over 512 KB. Try a smaller one.'; return; }
    const r = new FileReader();
    r.onload = () => { addCand({kind: 'data', data: r.result}, 'Yours', true); touched.icon = true; };
    r.readAsDataURL(file);
  }
  $('.ed-up input', ed).addEventListener('change', e => { readImage(e.target.files[0]); e.target.value = ''; });
  ed.addEventListener('paste', e => {
    const f = [...e.clipboardData.files].find(f => /^image\//.test(f.type));
    if (f) { e.preventDefault(); readImage(f); }
  });
  ed.addEventListener('dragover', e => { if ([...e.dataTransfer.types].includes('Files')) { e.preventDefault(); ed.classList.add('drop'); } });
  ed.addEventListener('dragleave', e => { if (!ed.contains(e.relatedTarget)) ed.classList.remove('drop'); });
  ed.addEventListener('drop', e => { ed.classList.remove('drop'); const f = e.dataTransfer.files[0]; if (f) { e.preventDefault(); readImage(f); } });

  async function lookUp(url) {
    if (!isUrl(url)) return;
    const seq = ++lookSeq;
    status.textContent = 'Looking up ' + host(url) + '…'; status.className = 'ed-status busy';
    let j;
    try { j = await (await fetch('/api/links/lookup?url=' + encodeURIComponent(url.trim()))).json(); } catch (_) { j = {error: "Couldn't look it up"}; }
    if (seq !== lookSeq) return;
    status.className = 'ed-status';
    if (j.error) { status.textContent = j.error; return; }
    if (!touched.name && !fx('name').value.trim()) fx('name').value = j.name;
    if (j.description) { fx('description').placeholder = 'The site says: ' + j.description; $('.ed-use', ed).hidden = !!fx('description').value.trim(); }
    j.icons.forEach((i, n) => addCand({kind: 'data', data: i.data}, i.label, n === 0 && !touched.icon && !cur));
    const dup = D.library.find(l => l !== cur && host(l.url) === host(j.url));
    status.className = 'ed-status' + (dup ? ' ed-dup' : '');
    if (dup) { status.textContent = `Already in your links as “${dup.name}”. Saving adds a second one.`; drawPrev(); return; }
    status.textContent = j.icons.length ? `Found ${j.icons.length} icon${j.icons.length > 1 ? 's' : ''}. Pick one, or upload your own.`
                                        : 'No icon found. Upload one, or keep the letter.';
    drawPrev();
  }
  let lookT;
  fx('url').addEventListener('input', () => { drawPrev(); clearTimeout(lookT); lookT = setTimeout(() => lookUp(fx('url').value), 600); });
  fx('url').addEventListener('paste', () => setTimeout(() => { clearTimeout(lookT); lookUp(fx('url').value); }, 0));
  fx('scale').addEventListener('input', drawPrev);
  ['name', 'description', 'color'].forEach(n => fx(n).addEventListener('input', () => { touched[n] = true; drawPrev(); }));
  $('.ed-use', ed).addEventListener('click', e => {
    e.preventDefault(); fx('description').value = fx('description').placeholder.replace(/^The site says: /, ''); e.target.hidden = true; touched.description = true;
  });
  // "Where it shows": a checklist of pages. Ticked = Visible there (highlighted), with its category and position;
  // unticked = Hidden there (the owner, 2026-11-17: "select and deselect from a list of pages… highlighted").
  const places = $('.ed-places', ed);
  const vis = p => p.items.filter(it => !it.hidden);
  function catOpts(p, v) {
    return `<option value=""${v === '' ? ' selected' : ''}>No category</option>`
      + p.groups.map(g => `<option value="${esc(g.id)}"${g.id === v ? ' selected' : ''}>${esc(g.name)}</option>`).join('')
      + '<option value="__new">＋ New category…</option>';
  }
  function posOpts(p, group, keep) {
    const among = vis(p).filter(it => (p.template !== 'categories' || (it.group || '') === group) && !(cur && it.link === cur.id));
    return (keep ? '<option value="keep" selected>Where it is now</option>' : '')
      + among.map(it => `<option value="${esc(it.link)}">Before ${esc(linkName(it.link))}</option>`).join('')
      + `<option value=""${keep ? '' : ' selected'}>At the end</option>`;
  }
  function placeRow(p, i) {
    const here = curPage();
    const v = cur ? whereOn(p, cur.id) : (p === here || p.default) ? (p.template === 'categories' && p === here && p.groups.length ? p.groups[0].id : '') : '-';
    const on = v !== '-', g = on ? v : '';
    const keep = !!cur && on && p.template !== 'directory';
    return `<div class="ed-pg${on ? ' on' : ''}" data-page="${esc(p.id)}">`
      + `<label class=ed-pgl><input type=checkbox${on ? ' checked' : ''}><span><b>${esc(p.name)}</b><small>${esc(TNAME[p.template] || '')}${p.default ? ' · opens at /links' : ''}</small></span></label>`
      + '<div class=ed-pgo>'
      + (p.template === 'categories' ? `<label><span>Category</span><select class=ed-cat aria-label="Category on ${esc(p.name)}">${catOpts(p, g)}</select></label>`
         + `<input class=ed-newcat hidden maxlength=60 autocomplete=off placeholder="Name of the new category" aria-label="New category on ${esc(p.name)}">` : '')
      + (p.template !== 'directory' ? `<label><span>Position</span><select class=ed-pos aria-label="Position on ${esc(p.name)}">${posOpts(p, g, keep)}</select></label>` : '')
      + '</div></div>';
  }
  places.addEventListener('change', e => {
    const row = e.target.closest('.ed-pg'); if (!row) return;
    const p = D.pages.find(x => x.id === row.dataset.page);
    if (e.target.type === 'checkbox') row.classList.toggle('on', e.target.checked);
    if (e.target.matches('.ed-cat')) {
      const nw = e.target.value === '__new', inp = $('.ed-newcat', row);
      inp.hidden = !nw; if (nw) inp.focus();
      const pos = $('.ed-pos', row);
      if (pos) pos.innerHTML = posOpts(p, nw ? '__none' : e.target.value, !!cur && whereOn(p, cur.id) === e.target.value);
    }
  });

  function openEditor(id, url) {
    cur = id ? D.library.find(l => l.id === id) : null;
    if (id && !cur) return;
    touched = {}; icon = null; lookSeq++; cands.innerHTML = ''; fx('description').placeholder = ''; $('.ed-use', ed).hidden = true; sw.innerHTML = ''; status.textContent = ''; status.className = 'ed-status';
    $('#lked-h').textContent = cur ? 'Edit ' + cur.name : 'Add a link';
    $('.ed-del', ed).hidden = !cur;
    F.reset();
    places.innerHTML = D.pages.map(placeRow).join('');
    $('#lktags').innerHTML = [...new Set(D.library.flatMap(l => l.tags || []))].sort().map(t => `<option value="${esc(t)}">`).join('');
    if (cur) {
      fx('url').value = cur.url; fx('name').value = cur.name; fx('color').value = hex6(cur.color);
      fx('tags').value = (cur.tags || []).join(', '); fx('description').value = cur.description || '';
      fx('private').checked = !!cur.private; fx('pinned').checked = !!cur.pinned; fx('scale').value = cur.scale || 1;
      if (cur.icon) addCand({kind: 'file', file: cur.icon}, 'Current', true);
      else choose(null, false);
    } else {
      fx('url').value = url || ''; fx('color').value = '#1d2b38';
    }
    addCand({kind: 'none'}, 'Letter', !cur || !cur.icon);
    drawPrev();
    ed.showModal();
    (cur ? fx('name') : url ? fx('name') : fx('url')).focus();
    if (url) lookUp(url);
  }
  F.addEventListener('submit', async e => {
    e.preventDefault();
    const link = {
      url: fx('url').value.trim(), name: fx('name').value.trim(), color: fx('color').value, tags: fx('tags').value,
      description: fx('description').value, private: fx('private').checked, pinned: fx('pinned').checked, scale: +fx('scale').value,
    };
    if (!isUrl(link.url)) { status.textContent = 'That address doesn\'t look like a link.'; fx('url').focus(); return; }
    if (icon && icon.kind === 'data') link.icon_data = icon.data;
    else link.icon = icon && icon.kind === 'file' ? icon.file : '';
    const pl = {};
    for (const row of $$('.ed-pg', places)) {
      if (!$('input[type=checkbox]', row).checked) { pl[row.dataset.page] = {on: false}; continue; }
      const sp = {on: true}, c = $('.ed-cat', row), pos = $('.ed-pos', row);
      if (c) {
        if (c.value === '__new') { const n = $('.ed-newcat', row); if (!n.value.trim()) { n.focus(); return; } sp.new_group = n.value.trim(); }
        else sp.group = c.value;
      }
      if (pos && pos.value !== 'keep') sp.before = pos.value;
      pl[row.dataset.page] = sp;
    }
    const body = cur ? {op: 'update', id: cur.id, link, places: pl} : {op: 'add', link, places: pl};
    const btn = $('button[value=save]', ed); btn.disabled = true;
    try { const j = await post(body); ed.close(); toast(j.note, true); }
    catch (_) { /* the toast said why */ } finally { btn.disabled = false; }
  });
  $('.ed-del', ed).addEventListener('click', async () => {
    const j = await post({op: 'delete', id: cur.id}).catch(() => null);
    if (j) { ed.close(); toast(j.note, true); }
  });
  ed.addEventListener('close', () => { if (lib._reopen) { lib._reopen = false; openLib(); } });

  // ---------- the link list ----------
  let libF = '';
  function openLib() { drawLib(); if (!lib.open) lib.showModal(); $('.lk-dlg-q', lib).focus(); }
  function drawLib() {
    const s = $('.lk-dlg-q', lib).value.trim().toLowerCase();
    const rows = D.library.filter(l => {
      const w = onAny(l.id);
      if (libF === 'on' && !w || libF === 'off' && w || libF === 'private' && !l.private || libF === 'pinned' && !l.pinned) return false;
      return !s || (l.name + ' ' + l.url + ' ' + (l.tags || []).join(' ') + ' ' + (l.description || '')).toLowerCase().includes(s);
    }).sort((a, b) => a.name.localeCompare(b.name, undefined, {sensitivity: 'base'}));
    $('.meta', lib).textContent = `${D.library.length} links · ` + D.pages.map(p => `${D.library.filter(l => whereOn(p, l.id) !== '-').length} visible on ${p.name}`).join(' · ');
    $('thead', lib).innerHTML = `<tr><th>Link</th>${D.pages.map(p => `<th>${esc(p.name)}</th>`).join('')}<th>Private</th><th>Pinned</th><th></th></tr>`;
    $('tbody', lib).innerHTML = rows.map(l => `<tr data-id="${esc(l.id)}">
      <td><button type=button class=lib-name data-edit style="--c:${esc(l.color || '#1d2b38')}">${l.icon ? `<span class=lk-ic><img src="/icons/${esc(l.icon)}" alt="" loading=lazy></span>` : `<span class="lk-ic letter">${esc(l.name[0].toUpperCase())}</span>`}<span><b>${esc(l.name)}</b><small>${esc(host(l.url))}${(l.tags || []).map(t => ` <i>${esc(t)}</i>`).join('')}</small></span></button></td>
      ${D.pages.map(p => { const w = whereOn(p, l.id); return `<td class="lib-w${w === '-' ? ' off' : ''}"><label><span>${esc(p.name)}</span><select data-where="${esc(p.id)}" aria-label="${esc(l.name)} on ${esc(p.name)}">${whereOpts(p, w)}</select></label></td>`; }).join('')}
      <td><label class=lib-tg><input type=checkbox data-k=private${l.private ? ' checked' : ''}><span>Private</span></label></td>
      <td><label class=lib-tg><input type=checkbox data-k=pinned${l.pinned ? ' checked' : ''}><span>Pinned</span></label></td>
      <td><button type=button class="btn sm" data-edit>Edit</button></td></tr>`).join('')
      || `<tr><td colspan=${D.pages.length + 4} class=lib-none>No link matches.</td></tr>`;
  }
  $('.lk-dlg-q', lib).addEventListener('input', drawLib);
  $('.lib-chips', lib).addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    libF = b.dataset.f; $$('.lib-chips button', lib).forEach(x => x.classList.toggle('on', x === b)); drawLib();
  });
  lib.addEventListener('click', e => {
    const b = e.target.closest('[data-edit]'); if (!b) return;
    lib._reopen = true; lib.close(); openEditor(b.closest('tr').dataset.id);
  });
  lib.addEventListener('change', async e => {
    const tr = e.target.closest('tr'); if (!tr) return;
    const id = tr.dataset.id, p = D.pages.find(x => x.id === e.target.dataset.where);
    const body = p ? {op: 'update', id, places: {[p.id]: spec(p, e.target.value)}} : {op: 'update', id, link: {[e.target.dataset.k]: e.target.checked}};
    await act(body);
  });

  // ---------- Page settings ▾ (this page: name, template, look, default, categories, tab order, delete; export/import) ----------
  const optsBtn = bar.querySelector('[data-opts]');
  function setMenu(on) {
    if (on) setNew(false);
    menu.hidden = !on; optsBtn.setAttribute('aria-expanded', on);
    if (on) drawMenu(); else if (window.lkSky && window.lkSky.get().preview !== null) window.lkSky.preview(null);   // a preview ends with the menu
  }
  function sizeSel(gid) {             // width and height on the block grid, for anyone who'd rather not drag
    const g = pageEl() && pageEl().querySelector(`.lk-blocks > .lk-group[data-group="${CSS.escape(gid)}"]`); if (!g) return '';
    const opt = (n, lo, hi) => Array.from({length: hi - lo + 1}, (_, i) => i + lo).map(v => `<option${v === n ? ' selected' : ''}>${v}</option>`).join('');
    return `<span class=mn-size title="Width × height, in squares (never lower than its links need)"><select data-sz=w aria-label="Width">${opt(+g.dataset.w, 3, COLS)}</select>×<select data-sz=h aria-label="Height">${opt(+g.dataset.he || +g.dataset.h, 2, 16)}</select></span>`;
  }
  function drawMenu() {
    const p = curPage(), n = $('[name=pagename]', menu);
    if (document.activeElement !== n) n.value = p.name;
    $('.mn-tpls', menu).innerHTML = D.templates.map(([k, name, d]) => `<button type=button data-tpl="${k}" aria-pressed=${k === p.template} title="${esc(d)}">${esc(name)}</button>`).join('');
    $('.mn-sizes', menu).innerHTML = [['s', 'Small'], ['m', 'Medium'], ['l', 'Large']].map(([k, name]) => `<button type=button data-size="${k}" aria-pressed=${k === (p.size || 'm')}>${name}</button>`).join('');
    $('.mn-sizes-row', menu).hidden = p.template !== 'categories' || p.tiles === 'index';
    const sky = D.sky || {mode: 'live', golden: 1, night: 1}, pct = v => Math.round(v * 100) + '%';
    $('.mn-skymodes', menu).innerHTML = [['live', 'Live'], ['day', 'Day'], ['golden', 'Golden Hour'], ['night', 'Night']]
      .map(([k, nm]) => `<button type=button data-skymode="${k}" aria-pressed=${k === sky.mode}>${nm}</button>`).join('');
    [['skygolden', sky.golden], ['skynight', sky.night]].forEach(([n, v]) => { const i = $(`[name=${n}]`, menu); i.value = Math.round(v * 100); i.nextElementSibling.textContent = pct(v); });
    $('.mn-skyprev', menu).hidden = sky.mode !== 'live';
    const pv = window.lkSky && window.lkSky.get().preview, pi = $('[name=skyprev]', menu), nowMin = d => d.getHours() * 60 + d.getMinutes();
    pi.value = nowMin(pv ? new Date(pv) : new Date()); pi.nextElementSibling.textContent = pv ? clock(+pi.value) : 'Now';
    $('.mn-shades', menu).innerHTML = [['off', 'Off'], ['pool', 'Pool'], ['vignette', 'Vignette'], ['even', 'Even'], ['band', 'Band']]
      .map(([k, nm]) => `<button type=button data-shade="${k}" aria-pressed=${k === (p.shade || 'pool')}>${nm}</button>`).join('');
    $('.mn-shadek-row', menu).hidden = (p.shade || 'pool') === 'off';
    $('[name=shadek]', menu).value = Math.round((p.shade_k || 1) * 100); $('.mn-shadev', menu).textContent = Math.round((p.shade_k || 1) * 100) + '%';
    const flat = (p.template === 'grid' || p.template === 'start') && p.tiles !== 'index';
    $('.mn-shape-row', menu).hidden = !flat; $('.mn-rowlist', menu).hidden = !flat;
    $('.mn-shapes', menu).innerHTML = [['fill', 'Fill'], ['even', 'Even'], ['triangle', 'Triangle']].map(([k, nm]) => `<button type=button data-shape="${k}" aria-pressed=${k === (p.shape || 'fill')}>${nm}</button>`).join('');
    const rows = window.lkRows || [];
    $('.mn-rowlist', menu).innerHTML = flat && rows.length ? rows.map((c, i) => `<li data-row=${i}><span>Row ${i + 1}</span><b>${c}</b>`
      + `<button type=button class=ib data-rowmv=down aria-label="Move the last link of row ${i + 1} down"${i === rows.length - 1 && c < 2 ? ' disabled' : ''} title="Send the last link down a row">−</button>`
      + `<button type=button class=ib data-rowmv=up aria-label="Pull a link up into row ${i + 1}"${i === rows.length - 1 || c >= (window.lkFitRow || 99) ? ' disabled' : ''} title="Pull the first link of the next row up (a row holds at most ${window.lkFitRow || ''})">+</button></li>`).join('') : '';
    $('.mn-lks', menu).innerHTML = D.looks.map(([k, name, d]) => `<button type=button data-look="${k}" aria-pressed=${k === p.tiles} title="${esc(d)}">${esc(name)}</button>`).join('');
    const dft = $('[name=isdefault]', menu); dft.checked = !!p.default; dft.disabled = !!p.default;
    dft.parentNode.title = p.default ? 'To change it, open another page and tick this there' : '';
    const cats = $('.mn-cats', menu); cats.hidden = p.template !== 'categories';
    const ol = $('.mn-catlist', menu);
    if (!ol.contains(document.activeElement)) ol.innerHTML = p.groups.map((g, i) => `<li data-group="${esc(g.id)}">`
      + `<input value="${esc(g.name)}" maxlength=60 aria-label="Name of ${esc(g.name)}">`
      + `<span class=mn-n>${p.items.filter(it => it.group === g.id && !it.hidden).length}</span>`
      + sizeSel(g.id)
      + `<button type=button class=ib data-cmove=-1 aria-label="Move ${esc(g.name)} earlier"${i ? '' : ' disabled'}>‹</button>`
      + `<button type=button class=ib data-cmove=1 aria-label="Move ${esc(g.name)} later"${i < p.groups.length - 1 ? '' : ' disabled'}>›</button>`
      + `<button type=button class=ib data-cdel aria-label="Delete ${esc(g.name)}" title="Delete (its links stay on the page)">×</button></li>`).join('')
      || '<li class=dim>No categories yet. Add one below.</li>';
    const i = D.pages.indexOf(p);
    $('[data-pmove="-1"]', menu).disabled = i === 0; $('[data-pmove="1"]', menu).disabled = i === D.pages.length - 1;
    const del = $('.mn-del', menu); del.disabled = D.pages.length < 2; del.title = del.disabled ? "It's the only page" : 'Its links stay in the link list. Undo brings the page back.';
  }
  document.addEventListener('lkpage', () => { if (!menu.hidden) drawMenu(); });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || document.querySelector('dialog[open]')) return;
    if (!menu.hidden) { setMenu(false); optsBtn.focus(); }
    if (!newp.hidden) setNew(false);
  });
  const enterBlurs = el => el.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('input') && !e.target.form) { e.preventDefault(); e.target.blur(); } });
  enterBlurs(menu);
  // the sky (every page): pick a time or Live; the strengths preview while dragging and save on release; Preview scrubs today
  const clock = m => { const h = Math.floor(m / 60), mm = String(m % 60).padStart(2, '0'); return `${(h + 11) % 12 + 1}:${mm} ${h < 12 ? 'am' : 'pm'}`; };
  ['skygolden', 'skynight'].forEach(n => {
    const i = $(`[name=${n}]`, menu), key = n === 'skygolden' ? 'golden' : 'night';
    i.addEventListener('input', () => { i.nextElementSibling.textContent = i.value + '%'; window.lkSky && window.lkSky.set({[key]: i.value / 100}); });
    i.addEventListener('change', () => act({op: 'sky', [key]: i.value / 100}, true));
  });
  $('[name=skyprev]', menu).addEventListener('input', e => { e.target.nextElementSibling.textContent = clock(+e.target.value); window.lkSky && window.lkSky.preview(+e.target.value); });
  // the shade's strength previews live while the slider moves and saves when it's let go
  $('[name=shadek]', menu).addEventListener('input', e => {
    const el = document.querySelector('.lk-pg[data-page="' + CSS.escape(curPage().id) + '"]');
    if (el) el.dataset.shadek = e.target.value / 100; $('.mn-shadev', menu).textContent = e.target.value + '%'; window.lkShade && window.lkShade();
  });
  $('[name=shadek]', menu).addEventListener('change', e => act({op: 'page_update', page: curPage().id, shade_k: e.target.value / 100}, true));
  $('[name=pagename]', menu).addEventListener('change', e => {
    const p = curPage(), v = e.target.value.trim();
    if (!v || v === p.name) { e.target.value = p.name; return; }
    act({op: 'page_update', page: p.id, name: v});
  });
  $('.mn-catlist', menu).addEventListener('change', e => {
    const li = e.target.closest('li[data-group]'), v = e.target.value.trim(); if (!li) return;
    if (e.target.dataset.sz) { placeGroup(li.dataset.group, {[e.target.dataset.sz]: +v}); return; }
    if (v) act({op: 'group_update', page: curPage().id, group: li.dataset.group, name: v});
  });
  $('.mn-addcat', menu).addEventListener('submit', e => {
    e.preventDefault(); const n = e.target.elements.newcat, v = n.value.trim(); if (!v) return;
    act({op: 'group_add', page: curPage().id, name: v}).then(j => { if (j) { n.value = ''; n.focus(); } });
  });
  $('[name=isdefault]', menu).addEventListener('change', e => { if (e.target.checked) act({op: 'page_update', page: curPage().id, default: true}); });
  menu.addEventListener('click', e => {
    const p = curPage(), t = e.target, li = t.closest('li[data-group]');
    const look = t.closest('[data-look]'), tpl = t.closest('[data-tpl]'), pm = t.closest('[data-pmove]'), sz = t.closest('[data-size]');
    const shp = t.closest('[data-shape]'), rmv = t.closest('[data-rowmv]'), shd = t.closest('[data-shade]');
    const skm = t.closest('[data-skymode]');
    if (skm && skm.getAttribute('aria-pressed') !== 'true') { window.lkSky && window.lkSky.set({mode: skm.dataset.skymode}); act({op: 'sky', mode: skm.dataset.skymode}, true).then(drawMenu); return; }
    if (shd && shd.getAttribute('aria-pressed') !== 'true') { act({op: 'page_update', page: p.id, shade: shd.dataset.shade}, true); return; }
    if (shp && shp.getAttribute('aria-pressed') !== 'true') { act({op: 'page_update', page: p.id, shape: shp.dataset.shape}); return; }
    if (rmv) {                                   // − sends this row's last link down; + pulls the next row's first up
      const rows = [...(window.lkRows || [])], i = +rmv.closest('[data-row]').dataset.row;
      if (rmv.dataset.rowmv === 'down') { rows[i]--; if (i + 1 < rows.length) rows[i + 1]++; else rows.push(1); }
      else if (i + 1 < rows.length && rows[i] < (window.lkFitRow || 99)) { rows[i]++; rows[i + 1]--; }
      else return;
      act({op: 'page_update', page: p.id, shape: 'custom', rows: rows.filter(x => x > 0)});
      return;
    }
    if (sz && sz.getAttribute('aria-pressed') !== 'true') act({op: 'page_update', page: p.id, size: sz.dataset.size});
    else if (look && look.getAttribute('aria-pressed') !== 'true') act({op: 'page_update', page: p.id, tiles: look.dataset.look});
    else if (tpl && tpl.getAttribute('aria-pressed') !== 'true') act({op: 'page_update', page: p.id, template: tpl.dataset.tpl});
    else if (t.closest('[data-cmove]') && li) moveGroup(li.dataset.group, +t.closest('[data-cmove]').dataset.cmove);
    else if (t.closest('[data-tidy]')) arrangeAll(t.closest('[data-tidy]').dataset.tidy);
    else if (t.closest('[data-cdel]') && li) act({op: 'group_delete', page: p.id, group: li.dataset.group});
    else if (pm) {
      const i = D.pages.indexOf(p), d = +pm.dataset.pmove;
      act({op: 'page_move', page: p.id, before: d < 0 ? (D.pages[i - 1] || {}).id : (D.pages[i + 2] || {}).id || ''});
    } else if (t.closest('.mn-del')) act({op: 'page_delete', page: p.id});
  });
  $('input[type=file]', menu).addEventListener('change', async e => {
    const f = e.target.files[0]; e.target.value = ''; if (!f) return;
    let doc;
    try { doc = JSON.parse(await f.text()); } catch (_) { toast("That file isn't JSON"); return; }
    const n = (doc.library || doc.links || []).length;
    if (!n) { toast("That file has no links in it, so nothing was changed"); return; }
    if (!confirm(`Replace your ${D.library.length} links and ${D.pages.length} pages with the ${n} links in ${f.name}? Undo brings them back.`)) return;
    act({op: 'import', doc});
  });

  // ---------- ＋ Page: name, template, what it starts with ----------
  let npT = 'grid';
  function setNew(on) {
    if (on) { setMenu(false); drawNew(); const t = $('#lktoast'); if (t) t.classList.remove('on'); }
    newp.hidden = !on;
    const b = $('[data-newpage]', main); if (b) b.setAttribute('aria-expanded', on);
    if (on) { const n = $('[name=npname]', newp); n.value = ''; n.focus(); }
  }
  function drawNew() {
    $('.np-tpls', newp).innerHTML = D.templates.map(([k, name, d]) => `<button type=button role=radio data-np="${k}" aria-checked=${k === npT}><b>${esc(name)}</b><small>${esc(d)}</small></button>`).join('');
    $('.np-start', newp).hidden = npT === 'directory';
    $('[name=npstart]', newp).value = npT === 'start' ? 'empty' : 'all';
  }
  newp.addEventListener('click', async e => {
    const t = e.target.closest('[data-np]');
    if (t) { npT = t.dataset.np; drawNew(); return; }
    if (e.target.closest('[data-npcancel]')) { setNew(false); return; }
    if (!e.target.closest('[data-npmake]')) return;
    const name = $('[name=npname]', newp).value.trim() || TNAME[npT];
    const j = await act({op: 'page_add', name, template: npT, start: $('[name=npstart]', newp).value, from: curPage().id});
    if (j) { setNew(false); window.lkShow(D.pages[D.pages.length - 1].id); }
  });
  newp.addEventListener('keydown', e => {
    if (e.key === 'Enter' && e.target.matches('[name=npname]')) { e.preventDefault(); $('[data-npmake]', newp).click(); }
  });

  // ---------- pop-outs at the bottom middle (the owner, 2026-11-21: "a popout option to put the settings for the time and shadings
  // and amounts like bottom middle, separate options for separate popouts"): ☀ Sky (every page) left of the page tabs,
  // ◐ Shade (this page) right of them. Each opens its own small panel above the tabs; changes save at once (Undo works).
  const SUN = '<svg viewBox="0 0 24 24" width=18 height=18 aria-hidden=true><circle cx=12 cy=12 r=4.2 fill=currentColor /><g stroke=currentColor stroke-width=1.8 stroke-linecap=round><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/></g></svg>';
  const HALF = '<svg viewBox="0 0 24 24" width=18 height=18 aria-hidden=true><circle cx=12 cy=12 r=8.5 fill=none stroke=currentColor stroke-width=1.8 /><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill=currentColor /></svg>';
  const EYE = '<svg viewBox="0 0 24 24" width=18 height=18 aria-hidden=true><path d="M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z" fill=none stroke=currentColor stroke-width=1.8 /><circle cx=12 cy=12 r=2.8 fill=currentColor /><path d="M4 20 20 4" stroke=currentColor stroke-width=1.8 stroke-linecap=round /></svg>';
  // one row, left of the page tabs (the owner, 2026-11-21: not in front of them; the Hidden list as a pop-out "in the same row")
  const dock = document.createElement('div'); dock.className = 'lk-dock';
  dock.innerHTML = '<div class=lk-dockrow>'
    + `<button type=button class=lk-dockbtn data-pop=sky aria-expanded=false title="Sky: time of day (every page)" aria-label="Sky settings">${SUN}</button>`
    + `<button type=button class=lk-dockbtn data-pop=shade aria-expanded=false title="Shade behind this page" aria-label="Shade settings">${HALF}</button>`
    + `<button type=button class="lk-dockbtn lk-dockhid" data-pop=hidden aria-expanded=false title="Links hidden on this page" aria-label="Hidden on this page">${EYE}<b></b></button>`
    + '</div><div class=lk-pop data-for=sky hidden role=dialog aria-label="Sky"></div><div class=lk-pop data-for=shade hidden role=dialog aria-label="Shade"></div>';
  document.body.append(dock);
  const pop = k => $(`.lk-pop[data-for=${k}]`, dock), btn = k => $(`[data-pop=${k}]`, dock);
  const hhmm = m => { const h = Math.floor(m / 60); return `${(h + 11) % 12 + 1}:${String(m % 60).padStart(2, '0')} ${h < 12 ? 'am' : 'pm'}`; };
  const range = (name, label, v, min, max, step, out) => `<label class=lk-poprow><span>${label}</span><input type=range name=${name} min=${min} max=${max} step=${step} value=${v}><output>${out}</output></label>`;
  function drawSky() {
    const sk = D.sky || {mode: 'live', golden: 1, night: 1}, pv = window.lkSky && window.lkSky.get().preview, now = pv ? new Date(pv) : new Date();
    pop('sky').innerHTML = '<h3>Sky <small>every page</small></h3><div class="mn-looks lk-popseg">'
      + [['live', 'Live'], ['day', 'Day'], ['golden', 'Golden Hour'], ['night', 'Night']].map(([k, n]) => `<button type=button data-skymode2="${k}" aria-pressed=${k === sk.mode}>${n}</button>`).join('') + '</div>'
      + range('pg', 'Golden', Math.round(sk.golden * 100), 0, 150, 5, Math.round(sk.golden * 100) + '%')
      + range('pn', 'Night', Math.round(sk.night * 100), 0, 150, 5, Math.round(sk.night * 100) + '%')
      + (sk.mode === 'live' ? range('pp', 'Preview', now.getHours() * 60 + now.getMinutes(), 0, 1439, 5, pv ? hhmm(now.getHours() * 60 + now.getMinutes()) : 'Now') : '')
      + '<small class=lk-popnote>Live follows the sun. Preview scrubs today without saving.</small>';
  }
  function drawShade() {
    const p = curPage(), k = p.shade || 'pool', v = Math.round((p.shade_k || 1) * 100);
    pop('shade').innerHTML = `<h3>Shade <small>${esc(p.name)}</small></h3><div class="mn-looks lk-popseg">`
      + [['off', 'Off'], ['pool', 'Pool'], ['vignette', 'Vignette'], ['even', 'Even'], ['band', 'Band']].map(([x, n]) => `<button type=button data-shade2="${x}" aria-pressed=${x === k}>${n}</button>`).join('') + '</div>'
      + (k === 'off' ? '' : range('ps', 'Strength', v, 40, 160, 5, v + '%'));
  }
  const hidOpen = () => document.body.classList.contains('lk-hidopen');
  function openPop(k) {
    const hid = k === 'hidden' && !hidOpen();
    document.body.classList.toggle('lk-hidopen', hid); btn('hidden').setAttribute('aria-expanded', hid);
    ['sky', 'shade'].forEach(x => { const on = x === k && pop(x).hidden; pop(x).hidden = !on; btn(x).setAttribute('aria-expanded', on); });
    if (!pop('sky').hidden) drawSky(); else if (window.lkSky && window.lkSky.get().preview !== null) window.lkSky.preview(null);
    if (!pop('shade').hidden) drawShade();
    placeDock();
  }
  // the Hidden button counts this page's hidden links and only shows in edit mode (that's when the list does anything)
  function countHidden() {
    const pe = pageEl(), n = pe ? $$('.lk-offgroup .lk', pe).length : 0, b = btn('hidden');
    b.hidden = !editing() || !n; $('b', b).textContent = n || '';
    if (b.hidden && hidOpen()) openPop(null);
  }
  function placeDock() {
    if (!editing()) { if (anyOpen()) openPop(null); return; }   // leaving edit mode closes whatever was open
    countHidden();
    const t = $('#lkmain .lk-tabs'), r = t && t.getClientRects().length ? t.getBoundingClientRect() : null, row = $('.lk-dockrow', dock);
    const w = row.offsetWidth, h = row.offsetHeight;
    if (r && innerWidth > 720 && r.left - w - 12 >= 8) { row.style.left = (r.left - w - 12) + 'px'; row.style.top = (r.top + (r.height - h) / 2) + 'px'; }
    else { row.style.left = Math.max(8, (innerWidth - w) / 2) + 'px'; row.style.top = ((r ? r.top : innerHeight - 22) - h - 10) + 'px'; }
    const above = Math.min(row.getBoundingClientRect().top, r ? r.top : innerHeight);
    document.body.style.setProperty('--popb', (innerHeight - above + 10) + 'px');
  }
  // the tab strip can change width after it's measured (fonts, edit mode's + Page), so watch it
  const tabsRO = new ResizeObserver(() => placeDock());
  const watchTabs = () => { tabsRO.disconnect(); const t = $('#lkmain .lk-tabs'); if (t) tabsRO.observe(t); };
  dock.addEventListener('click', e => {
    const t = e.target, b = t.closest('[data-pop]');
    if (b) { openPop(b.dataset.pop); return; }
    const m = t.closest('[data-skymode2]'), sh = t.closest('[data-shade2]');
    if (m && m.getAttribute('aria-pressed') !== 'true') { window.lkSky && window.lkSky.set({mode: m.dataset.skymode2}); D.sky = {...(D.sky || {}), mode: m.dataset.skymode2}; drawSky(); act({op: 'sky', mode: m.dataset.skymode2}, true).then(drawSky); }
    if (sh && sh.getAttribute('aria-pressed') !== 'true') act({op: 'page_update', page: curPage().id, shade: sh.dataset.shade2}, true).then(drawShade);
  });
  dock.addEventListener('input', e => {
    const i = e.target, o = i.nextElementSibling;
    if (i.name === 'pg' || i.name === 'pn') { o.textContent = i.value + '%'; window.lkSky && window.lkSky.set({[i.name === 'pg' ? 'golden' : 'night']: i.value / 100}); }
    if (i.name === 'pp') { o.textContent = hhmm(+i.value); window.lkSky && window.lkSky.preview(+i.value); }
    if (i.name === 'ps') { o.textContent = i.value + '%'; const el = pageEl(); if (el) el.dataset.shadek = i.value / 100; window.lkShade && window.lkShade(); }
  });
  dock.addEventListener('change', e => {
    const i = e.target;
    if (i.name === 'pg' || i.name === 'pn') act({op: 'sky', [i.name === 'pg' ? 'golden' : 'night']: i.value / 100}, true);
    if (i.name === 'ps') act({op: 'page_update', page: curPage().id, shade_k: i.value / 100}, true);
  });
  const anyOpen = () => dock.querySelector('.lk-pop:not([hidden])') || hidOpen();
  document.addEventListener('pointerdown', e => { if (!e.target.closest('.lk-dock, .lk-offgroup, #lked, .lk-menu') && anyOpen()) openPop(null); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && anyOpen()) openPop(null); });
  document.addEventListener('lkpage', () => { if (!pop('shade').hidden) drawShade(); placeDock(); });
  addEventListener('resize', placeDock);
  new MutationObserver(() => requestAnimationFrame(() => { watchTabs(); placeDock(); })).observe(main, {childList: true});
  new MutationObserver(() => placeDock()).observe(document.body, {attributes: true, attributeFilter: ['class']});
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(placeDock); watchTabs(); placeDock();
})();
