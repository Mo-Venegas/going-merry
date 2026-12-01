// The sky behind the links pages: day, golden hour and night, blended by where the sun really is (the owner, 2026-11-21:
// "a bit nicer than just a recolor, stars in night mode and some cool lens effects and lighting in golden hour mode…
// a slider for each option and then a live option to update with the time", "try to be tasteful instead of cheesy").
// The scene itself (sky and clouds on <html>, sea on body::before) is untouched; these are fixed layers on top of it and
// under the page shade (.lk-dim) and everything else. Each layer blends with the scene below (soft-light, multiply,
// screen), so nothing here repaints the art. The sun's height comes from the date and Merry's location (a standard
// low-precision solar formula, well under a degree off); the moon uses its real phase and an approximate position.
(function () {
  const src = document.getElementById('lksky'); if (!src) return;
  let C; try { C = JSON.parse(src.textContent); } catch (e) { return; }
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const R = Math.PI / 180, cl = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));

  // ---- the sun: altitude (degrees above the horizon) and hour angle (negative = morning, east; positive = evening, west)
  function sunAt(t) {
    const d = t / 86400000 - 10957.5;                                     // days since J2000.0
    const g = (357.529 + 0.98560028 * d) * R, q = 280.459 + 0.98564736 * d;
    const L = (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * R, e = (23.439 - 0.00000036 * d) * R;
    const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L)) / R, dec = Math.asin(Math.sin(e) * Math.sin(L)) / R;
    const lst = ((18.697374558 + 24.06570982441908 * d) % 24) * 15 + C.lon;
    const H = (((lst - ra) % 360) + 540) % 360 - 180;
    return {H, dec, alt: altOf(H, dec)};
  }
  const altOf = (H, dec) => Math.asin(Math.sin(C.lat * R) * Math.sin(dec * R) + Math.cos(C.lat * R) * Math.cos(dec * R) * Math.cos(H * R)) / R;
  // the moon: phase from a known new moon; position approximated as trailing the sun by its phase (good enough to
  // know whether it's up and on which side; its own declination is ignored)
  function moonAt(t, s) {
    const p = (((t - Date.UTC(2000, 0, 6, 18, 14)) / 86400000 / 29.530588853) % 1 + 1) % 1;
    const H = ((s.H - p * 360) % 360 + 540) % 360 - 180;
    return {p, lit: (1 - Math.cos(2 * Math.PI * p)) / 2, H, alt: altOf(H, s.dec)};
  }

  // ---- the layers
  const wrap = document.createElement('div'); wrap.className = 'sky'; wrap.setAttribute('aria-hidden', 'true');
  wrap.innerHTML = '<div class="sk sk-ggrade"></div><div class="sk sk-gtint"></div><div class="sk sk-gair"></div><div class="sk sk-gclouds"></div>'
    + '<div class="sk sk-rays"></div><div class="sk sk-sun"></div><div class="sk sk-glitter"></div>'
    + '<div class="sk sk-flare"><i></i><i></i><i></i><i></i><b></b></div>'
    + '<div class="sk sk-ngrade"></div><div class="sk sk-nair"></div><canvas class="sk sk-stars"></canvas>'
    + '<div class="sk sk-nclouds"></div><canvas class="sk sk-moon"></canvas><div class="sk sk-moonpath"></div>';
  document.body.prepend(wrap);
  const $ = s => wrap.querySelector(s), cv = $('.sk-stars'), cx = cv.getContext('2d'), mv = $('.sk-moon'), mx = mv.getContext('2d');

  // ---- stars: fixed for the session (seeded), drawn into the sky part only, fading toward the horizon
  let stars = [], W = 0, Hs = 0;
  function seed() {
    const dpr = Math.min(2, devicePixelRatio || 1);
    W = innerWidth; Hs = Math.round(innerHeight * 0.66);
    for (const [c, x] of [[cv, cx], [mv, mx]]) { c.width = W * dpr; c.height = Hs * dpr; c.style.width = W + 'px'; c.style.height = Hs + 'px'; x.setTransform(dpr, 0, 0, dpr, 0, 0); }
    let s = 20261121; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
    const n = Math.round(W * Hs / 4200); stars = [];
    for (let i = 0; i < n; i++) {
      const m = rnd() ** 3;                                               // most are faint, a few are bright
      stars.push({x: rnd() * W, y: rnd() * Hs, r: 0.35 + m * 1.25, a: 0.25 + m * 0.75, tw: rnd() < 0.22 ? 0.6 + rnd() * 1.6 : 0,
        ph: rnd() * 6.3, c: rnd() < 0.15 ? '255,236,214' : rnd() < 0.3 ? '214,228,255' : '246,248,255'});
    }
    for (let i = 0; i < n * 1.4; i++) {                                    // a faint band of dense dust, like the Milky Way
      const u = rnd(), w = (rnd() - 0.5) * (rnd() - 0.5) * 2;
      stars.push({x: u * W, y: Hs * (0.95 - u * 0.75) + w * Hs * 0.28, r: 0.3 + rnd() * 0.35, a: 0.1 + rnd() * 0.22, tw: 0, ph: 0, c: '226,234,255'});
    }
  }
  let moon = null;
  function draw(time) {
    cx.clearRect(0, 0, W, Hs);
    for (const s of stars) {
      const a = s.tw && !still ? s.a * (0.72 + 0.28 * Math.sin(time / 1000 * s.tw + s.ph)) : s.a;
      cx.fillStyle = `rgba(${s.c},${a})`; cx.beginPath(); cx.arc(s.x, s.y, s.r, 0, 6.2832); cx.fill();
      if (s.r > 1.25) { cx.fillStyle = `rgba(${s.c},${a * 0.12})`; cx.beginPath(); cx.arc(s.x, s.y, s.r * 3.2, 0, 6.2832); cx.fill(); }
    }
  }
  // the moon sits above the redrawn clouds, so it stays crisp (thin cloud would only veil it)
  function drawMoonLayer() { mx.clearRect(0, 0, W, Hs); if (moon) drawMoon(moon.x, moon.y, moon.r, moon.p, moon.lit); }
  function drawMoon(x, y, r, p, lit) {
    const cx = mx;
    const g = cx.createRadialGradient(x, y, r * 0.6, x, y, r * 7);           // the halo, brighter near full
    g.addColorStop(0, `rgba(214,226,245,${0.10 + 0.22 * lit})`); g.addColorStop(1, 'rgba(214,226,245,0)');
    cx.fillStyle = g; cx.beginPath(); cx.arc(x, y, r * 7, 0, 6.2832); cx.fill();
    cx.save(); cx.beginPath(); cx.arc(x, y, r, 0, 6.2832); cx.clip();
    cx.fillStyle = 'rgba(40,52,80,.55)'; cx.fill();                         // the dark part, faintly lit by earthshine
    const k = Math.cos(2 * Math.PI * p), s = p < 0.5 ? 1 : -1;              // lit on the right while waxing
    cx.beginPath(); cx.arc(x, y, r, -Math.PI / 2, Math.PI / 2, s < 0);
    cx.ellipse(x, y, Math.abs(k) * r, r, 0, Math.PI / 2, -Math.PI / 2, (k > 0) === (s > 0));
    const f = cx.createRadialGradient(x - r * 0.3, y - r * 0.3, r * 0.1, x, y, r);
    f.addColorStop(0, '#f4f2ea'); f.addColorStop(1, '#cfd3d6'); cx.fillStyle = f; cx.fill();
    cx.fillStyle = 'rgba(150,156,160,.18)';                                 // a few soft maria, so it isn't a flat disc
    [[-.25, -.2, .28], [.18, .1, .2], [-.05, .32, .16]].forEach(([a, b, c]) => { cx.beginPath(); cx.arc(x + a * r, y + b * r, c * r, 0, 6.2832); cx.fill(); });
    cx.restore();
  }

  // ---- state: how golden and how dark it is, and where the sun and moon sit on screen
  let preview = null, mode = C.mode || 'live', gK = C.golden ?? 1, nK = C.night ?? 1, night = 0;
  function update() {
    const now = preview === null ? Date.now() : preview;
    let s = sunAt(now), m = moonAt(now, s);
    if (mode === 'day') s = {...s, alt: 40, H: 20};
    if (mode === 'golden') s = {...s, alt: 2.5, H: 92};
    if (mode === 'night') { s = {...s, alt: -18}; m = {...m, alt: Math.max(m.alt, 32), H: m.alt > 5 ? m.H : 38}; }
    const e = s.alt;
    const g = cl((14 - e) / 8) * cl((e + 7) / 5) * gK;                        // builds from 14° up, full from about -2° to +6°
    night = cl((-3 - e) / 8) * nK;                                         // starts at -3°, full by -11°
    const hy = innerHeight * 0.66, X = H => cl(50 + H / 115 * 42, 5, 95);
    const sx = X(s.H), sy = hy - e * innerHeight * 0.011;
    const vis = cl((e + 3) / 4);                                           // the disc and flare fade as it sinks
    const st = wrap.style;
    st.setProperty('--g', cl(g, 0, 1.5)); st.setProperty('--n', cl(night, 0, 1.5)); st.setProperty('--sv', vis);
    st.setProperty('--sx', sx + 'vw'); st.setProperty('--sy', sy + 'px'); st.setProperty('--hy', hy + 'px');
    const ccx = 50, ccy = innerHeight * 0.5 / innerWidth * 100;              // flare ghosts sit on the line through the centre
    [0.45, 0.72, 1.18, 1.55].forEach((t, i) => {
      st.setProperty(`--f${i}x`, (sx + (ccx - sx) * t) + 'vw'); st.setProperty(`--f${i}y`, (sy + (innerHeight * 0.5 - sy) * t) + 'px');
    });
    const up = m.alt > -1 && m.lit > 0.03;
    // on screen the moon keeps to the upper sky (between about 10% and 45% of it), so it never sits behind the search box
    moon = up ? {x: X(m.H) / 100 * W, y: hy * (0.45 - cl(m.alt / 70) * 0.35), r: Math.max(11, Math.min(18, innerWidth / 110)), p: m.p, lit: m.lit} : null;
    st.setProperty('--mx', moon ? moon.x + 'px' : '50vw'); st.setProperty('--ml', moon ? m.lit * cl((m.alt + 1) / 6) : 0);
    wrap.dataset.on = (g > 0.01 ? 'g' : '') + (night > 0.01 ? 'n' : '');
    mv.style.opacity = cl(night);
    if (night > 0.01) { draw(performance.now()); drawMoonLayer(); }
  }
  // twinkle: about 12 frames a second, only while it's night, the tab is visible and motion is welcome
  let last = 0;
  function loop(t) {
    requestAnimationFrame(loop);
    if (still || night <= 0.01 || document.hidden || t - last < 83) return;
    last = t; draw(t);
  }
  seed(); update(); requestAnimationFrame(loop); requestAnimationFrame(() => requestAnimationFrame(() => wrap.classList.add('sky-on')));
  setInterval(() => { if (preview === null) update(); }, 60000);
  let rq = 0; addEventListener('resize', () => { cancelAnimationFrame(rq); rq = requestAnimationFrame(() => { seed(); update(); }); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && preview === null) update(); });

  // for Page settings: change the saved sky, or scrub through today without saving (minutes after midnight; null = now)
  window.lkSky = {
    set(o) { if (o.mode) mode = o.mode; if (o.golden != null) gK = +o.golden; if (o.night != null) nK = +o.night; update(); },
    preview(min) { if (min === null) preview = null; else { const d = new Date(); d.setHours(0, min, 0, 0); preview = d.getTime(); } update(); },
    get: () => ({mode, golden: gK, night: nK, preview}),
  };
})();
