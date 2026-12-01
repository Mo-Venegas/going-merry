// Crow's Nest (app/outpost.py; named Outpost until the owner renamed it on 2026-11-29): a button in the Feed header and a pop-up
// for watched topics. Topics on the left (reorder with ▲▼, × to stop watching), the chosen topic's headlines on the right,
// new ones first; each headline has 👍 / 👎 for its source (liked sources sort first, muted ones drop out of view), pin
// to the News feed, and hide. A new headline with a signal word ("announces", "revealed"…) is pinned to the top of the
// News column automatically until you dismiss it (the owner: "if there's like big news like a reveal… pinned to the top").
// Only from home or Tailscale: the button stays hidden when /api/outpost says no.
(function () {
  let S = null, cur = null, form = null, wasSeen = '', showHidden = false;
  const NAME = "Crow's Nest";
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const ago = iso => { if (!iso) return 'not yet'; const m = Math.round((Date.now() - Date.parse(iso)) / 60000);
    return m < 2 ? 'just now' : m < 60 ? m + ' min ago' : m < 1440 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' d ago'; };
  const day = iso => { if (!iso) return ''; const d = new Date(iso); return d.toLocaleDateString([], {month: 'short', day: 'numeric', year: d.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined}); };
  const I = {
    up: '<svg viewBox="0 0 24 24" width=14 height=14 aria-hidden=true><path d="M7 11v9H4v-9zM7 11l4-8c1.5 0 2.5 1 2.5 2.5V9H19a2 2 0 0 1 2 2.3l-1.2 6.9A2 2 0 0 1 17.8 20H7" fill=none stroke=currentColor stroke-width=1.8 stroke-linejoin=round /></svg>',
    down: '<svg viewBox="0 0 24 24" width=14 height=14 aria-hidden=true><path d="M7 13V4H4v9zM7 13l4 8c1.5 0 2.5-1 2.5-2.5V15H19a2 2 0 0 0 2-2.3l-1.2-6.9A2 2 0 0 0 17.8 4H7" fill=none stroke=currentColor stroke-width=1.8 stroke-linejoin=round /></svg>',
    pin: '<svg viewBox="0 0 24 24" width=14 height=14 aria-hidden=true><path d="M9 3h6l-1 6 4 4H6l4-4zM12 13v8" fill=none stroke=currentColor stroke-width=1.8 stroke-linejoin=round stroke-linecap=round /></svg>',
    hide: '<svg viewBox="0 0 24 24" width=14 height=14 aria-hidden=true><path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z" fill=none stroke=currentColor stroke-width=1.8 /><path d="M4 20 20 4" stroke=currentColor stroke-width=1.8 stroke-linecap=round /></svg>',
    show: '<svg viewBox="0 0 24 24" width=14 height=14 aria-hidden=true><path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z" fill=none stroke=currentColor stroke-width=1.8 /><circle cx=12 cy=12 r=2.6 fill=currentColor /></svg>',
    nest: '<svg viewBox="0 0 24 24" width=14 height=14 aria-hidden=true><path d="M12 2v20M7 7h10l-1.5 5h-7z" fill=none stroke=currentColor stroke-width=2 stroke-linejoin=round stroke-linecap=round /></svg>',
  };
  const box = document.createElement('div'); box.id = 'opbox'; box.hidden = true;
  box.innerHTML = `<div class=op-in role=dialog aria-modal=true aria-labelledby=op-h><header><h2 id=op-h>${NAME}</h2><span class=op-sub>Watching for news that hasn't happened yet</span>`
    + '<button class=ib data-op=close aria-label=Close>×</button></header><div class=op-cols><nav class=op-list></nav><section class=op-main></section></div>'
    + '<div class=op-confirm hidden role=alertdialog aria-modal=true><div><p></p><div class=op-acts><button class="btn op-rm" data-op=yes>Stop Watching</button><button class=btn data-op=no>Cancel</button></div></div></div></div>';
  document.body.append(box);
  const $ = s => box.querySelector(s);

  async function get() { const r = await fetch('/api/outpost'); if (!r.ok) return null; S = await r.json(); return S; }
  async function post(a) {
    const r = await fetch('/api/outpost', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(a)});
    const j = await r.json().catch(() => ({})); if (j.state) S = j.state; if (!r.ok) throw new Error(j.error || 'Failed'); return j;
  }
  const pref = src => (S && S.prefs && S.prefs[src]) || 0;

  // ---- the button in the Feed header, and big news pinned at the top of the News column
  function badge() {
    const b = document.getElementById('opbtn'); if (!b || !S) return;
    const n = S.topics.reduce((a, t) => a + t.new, 0), sig = S.topics.some(t => t.signals_new);
    b.hidden = false; b.querySelector('b').textContent = n ? n : ''; b.classList.toggle('sig', sig);
    b.title = n ? `${n} new headline${n === 1 ? '' : 's'} on your watched topics` : 'Watched topics';
    pins();
  }
  function pins() {
    const col = document.querySelector('.p-feed .fcol[data-m=news]'); if (!col || !S) return;
    let el = col.querySelector('.fpins');
    if (!S.pins.length) { if (el) el.remove(); return; }
    if (!el) { el = document.createElement('div'); el.className = 'fpins'; col.querySelector('.fgrid').before(el); }
    el.innerHTML = S.pins.map(h => `<div class=fpin><div class=fpin-top>${I.nest}<span>${NAME} · ${esc(h.tname)}</span>${h.signal ? `<em>${esc(h.signal)}</em>` : ''}`
      + `<button class=ib data-unpin="${esc(h.topic)}" data-link="${esc(h.link)}" title="Unpin" aria-label="Unpin">×</button></div>`
      + `<a href="${esc(h.link)}" target=_blank rel=noopener>${esc(h.title)}</a><span class=fpin-meta>${esc(h.src)} · ${esc(day(h.when || h.first))}</span></div>`).join('');
  }
  document.addEventListener('click', async e => {
    const u = e.target.closest('[data-unpin]'); if (!u) return;
    u.closest('.fpin').remove(); await post({op: 'hit', id: u.dataset.unpin, link: u.dataset.link, pin: false}).catch(() => {}); badge();
  });

  // ---- the pop-up
  function list() {
    $('.op-list').innerHTML = S.topics.map((t, i) => `<div class=op-card aria-current=${t.id === cur && !form}>`
      + `<span class=op-ord><button type=button data-move=-1 data-id="${esc(t.id)}" ${i ? '' : 'disabled'} aria-label="Move ${esc(t.name)} up">▲</button>`
      + `<button type=button data-move=1 data-id="${esc(t.id)}" ${i < S.topics.length - 1 ? '' : 'disabled'} aria-label="Move ${esc(t.name)} down">▼</button></span>`
      + `<button type=button class=op-pick data-topic="${esc(t.id)}"><span class=op-tn>${esc(t.name)}</span>${t.new ? `<b class="op-new${t.signals_new ? ' sig' : ''}">${t.new} new</b>` : ''}`
      + `<small>${t.count} headline${t.count === 1 ? '' : 's'} · checked ${ago(t.checked)}</small></button>`
      + `<button type=button class="ib op-x" data-del="${esc(t.id)}" title="Stop watching ${esc(t.name)}" aria-label="Stop watching ${esc(t.name)}">×</button></div>`).join('')
      + `<button type=button class=op-add data-op=new aria-current=${!!form && !form.id}>＋ New Topic</button>`;
  }
  function srcLine(t) {
    const s = [t.sources.news && 'Google News', t.sources.hn && 'Hacker News', ...(t.sources.reddit || []).map(x => 'r/' + x)].filter(Boolean);
    return s.length ? s.join(', ') : 'no sources yet';
  }
  function hitRow(h, isNew) {
    const p = pref(h.src), muted = p < 0, gone = h.hidden || muted;
    return `<li class="${isNew ? 'isnew' : ''}${gone ? ' gone' : ''}"><div class=op-ht><a href="${esc(h.link)}" target=_blank rel=noopener>${esc(h.title)}</a>`
      + `<span class=op-meta>${h.pin ? '<span class=op-pinned>Pinned</span>' : ''}${h.signal ? `<span class=op-sig title="The headline says “${esc(h.signal)}”">Signal: ${esc(h.signal)}</span>` : ''}`
      + `${p > 0 ? '<span class=op-liked title="A source you like">★</span>' : ''}${esc(h.src)}${muted ? ' (muted)' : ''} · ${esc(day(h.when || h.first))}${isNew ? ' · <em>new</em>' : ''}</span></div>`
      + `<span class=op-tools data-link="${esc(h.link)}" data-src="${esc(h.src)}">`
      + `<button type=button data-pref=1 aria-pressed=${p > 0} title="Like ${esc(h.src)}: its headlines sort first, on every topic">${I.up}</button>`
      + `<button type=button data-pref=-1 aria-pressed=${p < 0} title="Mute ${esc(h.src)}: its headlines drop out of view, on every topic">${I.down}</button>`
      + `<button type=button data-pin aria-pressed=${!!h.pin} title="${h.pin ? 'Unpin from' : 'Pin to the top of'} the News feed">${I.pin}</button>`
      + `<button type=button data-hide aria-pressed=${!!h.hidden} title="${h.hidden ? 'Show this headline again' : 'Hide this headline'}">${h.hidden ? I.show : I.hide}</button></span></li>`;
  }
  function show(id, keepSeen) {
    form = null; cur = id; const t = S.topics.find(x => x.id === id); list();
    if (!t) { $('.op-main').innerHTML = S.topics.length ? '<p class=op-empty>Pick a topic.</p>' : '<div class=op-empty><p>Nothing watched yet.</p><p>Add something you\'re waiting on, like a car, a game or a product, and the Crow\'s Nest checks the news for it every few hours.</p><button class="btn primary" data-op=new>＋ New Topic</button></div>'; return; }
    if (!keepSeen) wasSeen = t.seen || '';
    const all = S.hits[id] || [], vis = all.filter(h => !h.hidden && pref(h.src) >= 0), off = all.filter(h => h.hidden || pref(h.src) < 0);
    const order = a => [...a].sort((x, y) => (pref(y.src) - pref(x.src)) || 0);          // liked sources first, otherwise newest first
    const fresh = order(vis.filter(h => h.first > wasSeen)), old = order(vis.filter(h => h.first <= wasSeen));
    $('.op-main').innerHTML = `<div class=op-head><h3>${esc(t.name)}</h3><button class="btn sm" data-op=check>Check Now</button><button class="btn sm" data-op=edit>Edit</button>`
      + `<button class="ib op-x" data-del="${esc(t.id)}" title="Stop watching ${esc(t.name)}" aria-label="Stop watching">×</button></div>`
      + `<p class=op-what>Looking for <b>${t.words.map(esc).join('</b>, <b>')}</b> in ${esc(srcLine(t))}. Checked ${ago(t.checked)}.</p>`
      + (t.err ? `<p class=op-err>Last check: ${esc(t.err)}</p>` : '')
      + (fresh.length ? `<h4>New Since You Last Looked <span>${fresh.length}</span></h4><ul class=op-hits>${fresh.map(h => hitRow(h, true)).join('')}</ul>` : '')
      + (old.length ? `<h4>Earlier <span>${old.length}</span></h4><ul class=op-hits>${old.map(h => hitRow(h, false)).join('')}</ul>` : '')
      + (off.length ? `<button type=button class=op-toggle data-op=hidden aria-expanded=${showHidden}>${showHidden ? 'Hide' : 'Show'} ${off.length} hidden or muted</button>`
        + (showHidden ? `<ul class="op-hits op-off">${off.map(h => hitRow(h, false)).join('')}</ul>` : '') : '')
      + (!all.length ? `<p class=op-empty>${t.checked ? 'No headlines mention it yet.' : 'Checking for the first time; this takes a minute.'}</p>` : '');
    if (!keepSeen && (fresh.length || !t.seen)) post({op: 'seen', id}).then(badge).catch(() => {});
  }
  function edit(t) {
    form = t ? {id: t.id} : {}; list();
    const v = t || {name: '', words: [], signals: S.default_signals, sources: {news: true, hn: false, reddit: []}};
    const subs = [...(v.sources.reddit || [])];
    $('.op-main').innerHTML = `<form class=op-form><h3>${t ? 'Edit Topic' : 'New Topic'}</h3>`
      + `<label><span>Name</span><input name=name required maxlength=60 value="${esc(v.name)}" placeholder="e.g. Hot Hatch X"></label>`
      + `<label><span>Search Words</span><input name=words value="${esc(v.words.join(', '))}" placeholder="e.g. Hot Hatch X, Hot Hatch X"><small>Any of these, separated by commas. A headline has to mention one to count.</small></label>`
      + `<label><span>Signal Words</span><input name=signals value="${esc(v.signals.join(', '))}"><small>A new headline with one of these is marked and pinned to the top of the News feed. Denials ("hasn't confirmed") don't count.</small></label>`
      + `<fieldset><legend>Sources</legend>`
      + `<label class=op-chk><input type=checkbox name=news ${v.sources.news ? 'checked' : ''}> Google News <em>recommended: every major outlet</em></label>`
      + `<label class=op-chk><input type=checkbox name=hn ${v.sources.hn ? 'checked' : ''}> Hacker News <em>good for tech and software</em></label>`
      + `<div class=op-subs><span>Subreddits</span><div class=op-chips></div><div class=op-subadd><input name=sub placeholder="e.g. mazda3" aria-label="Add a subreddit"><button type=button class="btn sm" data-op=addsub>Add</button><button type=button class="btn sm" data-op=suggest>Suggest</button></div><div class=op-sugg></div><small>Each subreddit's newest posts are checked for your search words.</small></div>`
      + `</fieldset><div class=op-acts><button class="btn primary">${t ? 'Save' : 'Start Watching'}</button><button type=button class=btn data-op=cancel>Cancel</button></div></form>`;
    const chips = () => { $('.op-chips').innerHTML = subs.map((s, i) => `<span class=op-chip>r/${esc(s)}<button type=button data-rmsub=${i} aria-label="Remove r/${esc(s)}">×</button></span>`).join('') || '<em class=op-none>none</em>'; };
    chips();
    const f = $('.op-form');
    f.addEventListener('click', async e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.rmsub) { subs.splice(+b.dataset.rmsub, 1); chips(); }
      if (b.dataset.op === 'addsub') { const x = f.sub.value.trim().replace(/^\/?r\//i, ''); if (x && !subs.includes(x)) subs.push(x); f.sub.value = ''; chips(); }
      if (b.dataset.addsugg) { if (!subs.includes(b.dataset.addsugg)) subs.push(b.dataset.addsugg); b.remove(); chips(); }
      if (b.dataset.op === 'suggest') {
        b.disabled = true; b.textContent = 'Looking…';
        const words = (f.words.value || f.name.value).split(',').map(x => x.trim()).filter(Boolean);
        try { const j = await post({op: 'suggest', words});
          $('.op-sugg').innerHTML = (j.subs || []).length ? j.subs.map(s => `<button type=button class=op-sg data-addsugg="${esc(s.name)}" title="${esc(s.about)}">＋ r/${esc(s.name)} <small>${s.subs >= 1000 ? Math.round(s.subs / 1000) + 'k' : s.subs}</small></button>`).join('') : '<small>No suggestions right now (Reddit may be busy). You can type one in.</small>';
        } catch (_) { $('.op-sugg').innerHTML = '<small>Couldn\'t reach Reddit just now.</small>'; }
        b.disabled = false; b.textContent = 'Suggest';
      }
      if (b.dataset.op === 'cancel') show(cur, true);
    });
    f.sub.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); f.querySelector('[data-op=addsub]').click(); } });
    f.addEventListener('submit', async e => {
      e.preventDefault();
      const topic = {name: f.name.value, words: f.words.value, signals: f.signals.value, sources: {news: f.news.checked, hn: f.hn.checked, reddit: subs}};
      try { const j = t ? await post({op: 'update', id: t.id, topic}) : await post({op: 'add', topic}); show(t ? t.id : j.id); badge(); }
      catch (err) { alert(err.message); }
    });
    f.name.focus();
  }
  // a small confirm box inside the pop-up (not the browser's), for stopping a topic
  let pending = null;
  function ask(t) { pending = t; $('.op-confirm p').innerHTML = `Stop watching <b>${esc(t.name)}</b>? Its headlines are set aside, not lost.`; $('.op-confirm').hidden = false; $('.op-confirm [data-op=no]').focus(); }
  box.addEventListener('click', async e => {
    if (e.target === box) return close();
    if (e.target.closest('.op-form')) return;
    const b = e.target.closest('button'); if (!b) return;
    const t = S && S.topics.find(x => x.id === cur);
    if (b.dataset.topic) return show(b.dataset.topic);
    if (b.dataset.move) { await post({op: 'move', id: b.dataset.id, by: +b.dataset.move}); return form ? list() : show(cur, true); }
    if (b.dataset.del) return ask(S.topics.find(x => x.id === b.dataset.del));
    const tools = b.closest('.op-tools');
    if (tools && t) {
      const link = tools.dataset.link, src = tools.dataset.src, h = (S.hits[t.id] || []).find(x => x.link === link);
      if (b.dataset.pref) await post({op: 'pref', src, v: pref(src) === +b.dataset.pref ? 0 : +b.dataset.pref});
      else if ('pin' in b.dataset) await post({op: 'hit', id: t.id, link, pin: !(h && h.pin)});
      else if ('hide' in b.dataset) await post({op: 'hit', id: t.id, link, hidden: !(h && h.hidden)});
      await get(); show(cur, true); badge(); return;
    }
    const op = b.dataset.op;
    if (op === 'close') close();
    if (op === 'new') edit(null);
    if (op === 'edit' && t) edit(t);
    if (op === 'hidden') { showHidden = !showHidden; show(cur, true); }
    if (op === 'no') { $('.op-confirm').hidden = true; pending = null; }
    if (op === 'yes' && pending) { $('.op-confirm').hidden = true; await post({op: 'remove', id: pending.id}); pending = null; cur = S.topics[0] && S.topics[0].id; show(cur); badge(); }
    if (op === 'check' && t) { b.disabled = true; b.textContent = 'Checking…'; await post({op: 'refresh', id: t.id}); setTimeout(async () => { await get(); if (cur === t.id && !form) show(t.id, true); badge(); }, 15000); }
  });
  function close() { box.hidden = true; $('.op-confirm').hidden = true; document.body.classList.remove('op-open'); badge(); }
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || box.hidden) return; e.stopPropagation();
    if (!$('.op-confirm').hidden) { $('.op-confirm').hidden = true; pending = null; } else close();
  }, true);
  window.outpost = async () => {
    if (!(await get())) return;
    box.hidden = false; document.body.classList.add('op-open');
    const first = S.topics.find(t => t.new) || S.topics.find(t => t.id === cur) || S.topics[0];
    show(first && first.id);
  };
  // the button (rendered hidden in the Feed header) shows once the API answers; refresh its count every 15 min
  const refresh = () => get().then(s => { if (s) badge(); }).catch(() => {});
  refresh(); setInterval(refresh, 900000);
  // the feed is re-rendered by "New Stories" and swaps: put the button state and the pins back
  new MutationObserver(() => { if (S && (!document.querySelector('.p-feed .fpins') && S.pins.length || (document.getElementById('opbtn') || {}).hidden)) badge(); })
    .observe(document.querySelector('.grid') || document.body, {childList: true, subtree: true});
})();
