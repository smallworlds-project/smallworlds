// Shared building blocks: a paused GSAP timeline that render.js seeks frame by
// frame (window.seek), the painted background and small animation helpers.
// Nothing runs by itself: every frame is a pure function of time.
const PLAN = window.PLAN;
const [VW, VH] = PLAN.size || [1920, 1080]; // a Short is 1080×1920
const stage = document.getElementById('stage');
const tl = gsap.timeline({ paused: true, defaults: { ease: 'power3.out' } });
gsap.ticker.lagSmoothing(0);

const C = { teal: '#29dfc5', cyan: '#13d5f5', coral: '#ff6554', sun: '#ffd34e', violet: '#9a62f5', ok: '#3ee08f' };

const ICONS = {
  photo: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="10" r="1.5"/><path d="M21 16l-5-5-8 8"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
  video: '<rect x="3" y="6" width="13" height="12" rx="2"/><path d="M16 10l5-3v10l-5-3z"/>',
  pencil: '<path d="M4 20l1-4L16.5 4.5a2.1 2.1 0 0 1 3 3L8 19z"/>',
  code: '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 5l-3 14"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M14 9l2 2"/>',
  bell: '<path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21a2 2 0 0 0 4 0"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01M11 7.5h6M11 16.5h6"/>',
  home: '<path d="M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  git: '<circle cx="6" cy="6" r="2.5"/><circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="8" r="2.5"/><path d="M6 8.5v7M18 10.5c0 4-7 2.5-10 5.5"/>',
  db: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  spark: '<path d="M11 3l1.9 5.6L18.5 10.5l-5.6 1.9L11 18l-1.9-5.6L3.5 10.5l5.6-1.9zM19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  doc: '<path d="M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6"/>',
  rules: '<path d="M4 6l1.5 1.5L8 5M4 12l1.5 1.5L8 11M4 18l1.5 1.5L8 17M11 6h9M11 12h9M11 18h9"/>',
  chart: '<path d="M4 19V5M4 19h16M7 15l4-5 3 3 5-7"/>',
  lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  finger: '<path d="M7 11a5 5 0 0 1 10 0v2M12 11v4c0 2-1 4-2 5M9.5 12.5c0 2.2-.5 4.2-1.5 5.8M14.5 13.5c0 2.2-.5 4.6-1.5 6.5M17 15.5c0 1.5-.3 2.8-.8 4M5 14.5V11a7 7 0 0 1 3-5.7M11 4.1a7 7 0 0 1 8 6.9"/>',
  cloud: '<path d="M7 18a4.5 4.5 0 0 1-.5-9A6 6 0 0 1 18 10.5a3.8 3.8 0 0 1-.5 7.5z"/>',
  share: '<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.2 10.8l7.6-3.6M8.2 13.2l7.6 3.6"/>',
  sync: '<path d="M4 12a8 8 0 0 1 13.7-5.7L20 8M20 4v4h-4M20 12a8 8 0 0 1-13.7 5.7L4 16M4 20v-4h4"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5"/>',
  box: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
  list: '<path d="M4 6h16M4 12h16M4 18h10"/>',
  phone: '<rect x="6" y="2.5" width="12" height="19" rx="2.5"/><path d="M10.5 18.5h3"/>',
  qr: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3M21 14v.01M14 21h3M20 17v4M17 20h.01"/>',
  usb: '<rect x="7" y="9" width="10" height="13" rx="2"/><path d="M9 9V3h6v6M10.5 5.5h.01M13.5 5.5h.01"/>',
  laptop: '<rect x="4" y="4" width="16" height="11" rx="1.5"/><path d="M2 19h20l-2-4H4z"/>',
  link: '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>',
  door: '<path d="M5 21V4a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v17M3 21h18M15 12h.01"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  people: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6.5 6.5 0 0 1 3.5 6"/>',
  eyeoff: '<path d="M3 3l18 18M10.6 5.1A9.8 9.8 0 0 1 12 5c5 0 9 4.5 10 7a13 13 0 0 1-2.6 3.6M6.6 6.6C4.4 8 2.8 10.1 2 12c1 2.5 5 7 10 7 1.8 0 3.4-.6 4.8-1.4M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  tool: '<path d="M14.5 6.5a4 4 0 0 0 5 5L21 13l-8 8-3-3 8-8-1.5-1.5a4 4 0 0 1-5-5L13 2l1.5 1.5z"/>',
  music: '<path d="M9 18V5l11-2v13"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/>',
  undo: '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2"/>',
  net: '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="18" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M10.8 7.2l-4.6 8.6M13.2 7.2l4.6 8.6M7.5 18h9"/>',
  wifioff: '<path d="M3 3l18 18M8.5 16.5a5 5 0 0 1 7 0M5 13a10 10 0 0 1 5.2-2.8M14.8 10.6A10 10 0 0 1 19 13M2 9.5a15 15 0 0 1 4.3-2.6M10 6.1A15 15 0 0 1 22 9.5M12 20h.01"/>',
  tag: '<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
  heart: '<path d="M12 20s-7.5-4.6-9.2-9.3C1.6 7.3 4 4 7.3 4c2 0 3.5 1.1 4.7 2.7C13.2 5.1 14.7 4 16.7 4 20 4 22.4 7.3 21.2 10.7 19.5 15.4 12 20 12 20z"/>',
  table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M9 4v16"/>',
};
const ico = (name, style = '') => `<svg class="ico" viewBox="0 0 24 24" style="${style}">${ICONS[name]}</svg>`;

// The logo (from logos/smallworlds_logo.svg, without its background), in parts.
const logoSvg = (size, id) => `
<svg id="${id}" width="${size}" height="${size}" viewBox="100 100 800 800">
  <defs><radialGradient id="${id}-g" cx="38%" cy="32%" r="80%"><stop offset="0" stop-color="#8ff3ff"/><stop offset=".55" stop-color="#13d5f5"/><stop offset="1" stop-color="#0a8fc4"/></radialGradient>
  <filter id="${id}-b" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="34"/></filter></defs>
  <circle class="halo" cx="500" cy="500" r="170" fill="#13d5f5" opacity=".55" filter="url(#${id}-b)"/>
  <path class="orbit" pathLength="1" d="M324 276C480 170 690 180 756 470c84 180-156 390-399 263C150 700 120 480 324 276Z" fill="none" stroke="#29dfc5" stroke-width="30" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1" stroke-dashoffset="0"/>
  <circle class="core" cx="500" cy="500" r="140" fill="url(#${id}-g)"/>
  <circle class="w w1" cx="324" cy="276" r="57" fill="#ff6554"/>
  <circle class="w w2" cx="756" cy="470" r="57" fill="#ffd34e"/>
  <circle class="w w3" cx="357" cy="733" r="57" fill="#9a62f5"/>
</svg>`;

function rng(seed) { return () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296); }

// Painted landscape tiles in place of real photos (k picks the palette).
const SKIES = [['#ffb26b', '#ff6554', '#5a2a6b'], ['#8fd3ff', '#3a8fd6', '#12416b'], ['#ffe28a', '#f59e4c', '#7a3b2e'], ['#b6f0d6', '#35b48f', '#0f4f52'],
  ['#d9b8ff', '#8a62d6', '#2c1f66'], ['#ffd0c2', '#f0738a', '#5b2350'], ['#a8e6ff', '#4cc0c9', '#134a5c'], ['#ffe9b0', '#e6b23c', '#6b4a12'],
  ['#c2d4ff', '#5f7fe0', '#1c2b6e'], ['#ffc9a1', '#e66a4f', '#52203a'], ['#b8f5c9', '#4fb86b', '#17512f'], ['#e6ccff', '#a06be0', '#3a1f6e']];
let photoIds = 0;
function photoTile(k, w = 270, h = 180) {
  const [a, b, c] = SKIES[k % SKIES.length], id = 'sk' + photoIds++;
  const sx = 40 + (k * 53) % 180, h1 = 90 + (k * 37) % 50, h2 = 110 + (k * 23) % 40;
  return `<svg width="${w}" height="${h}" viewBox="0 0 270 180" preserveAspectRatio="xMidYMid slice"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs>
    <rect width="270" height="180" fill="url(#${id})"/><circle cx="${sx}" cy="${48 + (k % 3) * 10}" r="20" fill="#fff" opacity=".85"/>
    <path d="M0 180 L0 ${h2} L60 ${h1 - 20} L120 ${h2 + 10} L180 ${h1} L230 ${h2 - 12} L270 ${h1 + 16} L270 180Z" fill="${c}" opacity=".75"/>
    <path d="M0 180 L0 ${h2 + 34} L70 ${h2 + 12} L150 ${h2 + 40} L210 ${h2 + 18} L270 ${h2 + 38} L270 180Z" fill="${c}"/></svg>`;
}
// A QR-like square (decorative, deterministic): three finder marks and a seeded pattern.
function qrSvg(size, seed = 5, fg = '#0b1730') {
  const n = 25, r = rng(seed), cells = [];
  const finder = (x, y) => x < 7 && y < 7 || x >= n - 7 && y < 7 || x < 7 && y >= n - 7;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (!finder(x, y) && r() < 0.48) cells.push(`<rect x="${x}" y="${y}" width="1" height="1"/>`);
  const f = (x, y) => `<rect x="${x + 0.5}" y="${y + 0.5}" width="6" height="6" fill="none" stroke="${fg}" stroke-width="1"/><rect x="${x + 2}" y="${y + 2}" width="3" height="3"/>`;
  return `<svg width="${size}" height="${size}" viewBox="-1 -1 ${n + 2} ${n + 2}" shape-rendering="crispEdges"><rect x="-1" y="-1" width="${n + 2}" height="${n + 2}" fill="#fff"/><g fill="${fg}">${cells.join('')}${f(0, 0)}${f(n - 7, 0)}${f(0, n - 7)}</g></svg>`;
}

// ---------- Scenes ----------
const sceneNames = Object.keys(PLAN.scenes);
function scene(name, html) {
  const s = PLAN.scenes[name];
  const el = document.createElement('section');
  el.className = 'scene';
  el.id = 's-' + name;
  el.innerHTML = html;
  stage.appendChild(el);
  const first = s.start === 0, last = name === sceneNames[sceneNames.length - 1];
  // A Short shows its hook from the very first frame.
  if (first && PLAN.short) gsap.set(el, { autoAlpha: 1 });
  else tl.fromTo(el, { autoAlpha: 0, scale: 1.04 }, { autoAlpha: 1, scale: 1, duration: first ? 0.9 : 0.55, ease: 'power2.out' }, s.start);
  if (!last) tl.to(el, { autoAlpha: 0, scale: 0.97, duration: 0.36, ease: 'power2.in' }, s.end - 0.36);
  return { el, t0: s.start, t1: s.end, $: (q) => el.querySelector(q), $$: (q) => [...el.querySelectorAll(q)] };
}
// A spoken line (scene, optional part) and its timing.
const cue = (sc, part) => {
  const c = PLAN.cues.find((x) => x.scene === sc && (!part || x.part === part));
  if (!c) throw new Error(`no cue ${sc}/${part}`);
  return c;
};
// When sentence k of a line starts.
const sent = (sc, part, k = 0) => cue(sc, part).sents[k].start;
// About when a word is spoken: its position in the sentence, by characters.
function word(sc, part, w, nth = 0) {
  for (const s of cue(sc, part).sents) {
    let i = -1;
    for (let n = 0; n <= nth; n++) { i = s.text.indexOf(w, i + 1); if (i < 0) break; }
    if (i >= 0) return s.start + (s.end - s.start) * (i / s.text.length);
  }
  throw new Error(`no word "${w}" in ${sc}/${part}`);
}

// ---------- Animation helpers ----------
const pop = (t, at, o = {}) => tl.fromTo(t, { autoAlpha: 0, scale: 0.8, y: 24 }, { autoAlpha: 1, scale: 1, y: 0, duration: 0.6, ease: 'back.out(1.7)', ...o }, at);
const rise = (t, at, o = {}) => tl.fromTo(t, { autoAlpha: 0, y: 44 }, { autoAlpha: 1, y: 0, duration: 0.7, ...o }, at);
const slide = (t, at, x, o = {}) => tl.fromTo(t, { autoAlpha: 0, x }, { autoAlpha: 1, x: 0, duration: 0.7, ...o }, at);
const fade = (t, at, o = {}) => tl.fromTo(t, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.5, ease: 'power1.out', ...o }, at);
const hide = (t, at, o = {}) => tl.to(t, { autoAlpha: 0, duration: 0.35, ease: 'power1.in', ...o }, at);
// Draw a line: the path needs pathLength="1" and stroke-dasharray="1".
const draw = (t, at, dur = 0.8, o = {}) => tl.fromTo(t, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: dur, ease: 'power2.inOut', ...o }, at);
// Dots travelling along a dashed path.
const flow = (t, at, until, speed = 90) => tl.fromTo(t, { strokeDashoffset: 0 }, { strokeDashoffset: -speed * (until - at), duration: until - at, ease: 'none' }, at);
function type(el, text, at, dur) {
  const p = { n: 0 };
  tl.fromTo(p, { n: 0 }, { n: text.length, duration: dur, ease: 'none', onUpdate: () => { el.textContent = text.slice(0, Math.round(p.n)); } }, at);
  el.textContent = '';
}
function count(el, to, at, dur) {
  const p = { n: 0 };
  tl.fromTo(p, { n: 0 }, { n: to, duration: dur, ease: 'power2.out', onUpdate: () => { el.textContent = Math.round(p.n); } }, at);
  el.textContent = '0';
}
// A gentle float (deterministic, on the timeline).
const float = (t, at, until, dy = 10, period = 4) => tl.fromTo(t, { y: 0 }, { y: -dy, duration: period / 2, ease: 'sine.inOut', yoyo: true, repeat: Math.max(1, Math.round((until - at) / (period / 2)) - 1), immediateRender: false }, at);

// ---------- Background: star field and colour haze ----------
const bg = document.getElementById('bg');
const ctx = bg.getContext('2d');
const r = rng(271);
const stars = Array.from({ length: 260 }, () => ({ x: r() * 1920, y: r() * 1080, z: 0.25 + r() * 0.75, p: r() * 6.28, s: 0.6 + r() * 1.6 }));
// Colour mood per scene, [haze 1, haze 2]: each video sets window.MOOD.
const moodOf = (n) => (window.MOOD && window.MOOD[n]) || ['#0e5a6b', '#123a7a'];
const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const mix = (a, b, k) => a.map((v, i) => Math.round(v + (b[i] - v) * k));
function mood(t) {
  let i = sceneNames.findIndex((n) => t < PLAN.scenes[n].end);
  if (i < 0) i = sceneNames.length - 1;
  const cur = moodOf(sceneNames[i]).map(hex), s = PLAN.scenes[sceneNames[i]];
  const k = Math.min(1, (t - s.start) / 1.2);
  if (i === 0 || k >= 1) return cur;
  const prev = moodOf(sceneNames[i - 1]).map(hex);
  return [mix(prev[0], cur[0], k), mix(prev[1], cur[1], k)];
}
function drawBg(t) {
  const g = ctx.createLinearGradient(0, 0, 0, VH);
  g.addColorStop(0, '#04122b'); g.addColorStop(1, '#020916');
  ctx.globalCompositeOperation = 'source-over';
  ctx.fillStyle = g; ctx.fillRect(0, 0, VW, VH);
  const [m1, m2] = mood(t);
  ctx.globalCompositeOperation = 'lighter';
  const blobs = [
    [360 + Math.sin(t * 0.11) * 220, 260 + Math.cos(t * 0.09) * 120, 820, m1, 0.75],
    [1500 + Math.cos(t * 0.08) * 240, 820 + Math.sin(t * 0.1) * 140, 900, m2, 0.8],
    [1100 + Math.sin(t * 0.07 + 2) * 300, 180 + Math.cos(t * 0.06) * 90, 560, m2, 0.4],
  ];
  for (const [bx, by, rad, c, a] of blobs) {
    const x = bx * VW / 1920, y = by * VH / 1080;
    const rg = ctx.createRadialGradient(x, y, 0, x, y, rad);
    rg.addColorStop(0, `rgba(${c[0]},${c[1]},${c[2]},${a})`); rg.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = rg; ctx.fillRect(0, 0, VW, VH);
  }
  for (const s of stars) {
    const x = (s.x - t * 5 * s.z + 19200) % 1920 * VW / 1920, y = s.y * VH / 1080 + Math.sin(t * 0.2 + s.p) * 3 * s.z;
    const a = (0.3 + 0.55 * (0.5 + 0.5 * Math.sin(t * (0.8 + s.z) + s.p))) * s.z;
    ctx.fillStyle = `rgba(200,225,255,${a.toFixed(3)})`;
    ctx.beginPath(); ctx.arc(x, y, s.s * s.z, 0, 6.2832); ctx.fill();
  }
  ctx.globalCompositeOperation = 'source-over';
}

window.seek = (t) => { tl.seek(Math.max(0, Math.min(PLAN.total, t)), false); drawBg(t); };
