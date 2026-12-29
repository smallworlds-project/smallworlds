// Short 5: the real apps, in the versions Ring 0 ran on 2026-12-29, with example data
// (photos: NASA). Jitsi's page is Ring 0's own.
const same = (s, at) => {
  s.el.insertAdjacentHTML('beforeend', `<div class="ctr same" style="top:1165px;z-index:4"><div class="bigchip" style="color:var(--teal);background:#04122b;box-shadow:0 16px 60px rgba(0,0,0,.7)">${ico('server')}<span style="color:#fff">Same server</span></div></div>`);
  tl.fromTo(s.$('.same'), { autoAlpha: 0, scale: 1.6 }, { autoAlpha: 1, scale: 1, duration: 0.25, ease: 'power4.in' }, at - 0.1);
};
const PH = { left: 240, top: 400, width: 600, height: 890 };
(() => {
  const s = scene('hook', `<div class="hook bad" style="top:200px;font-size:104px">This is <em>not</em><br>Google Photos.</div>`);
  const P = phoneShots(s, { left: 170, width: 740, top: 460, height: 830, images: ['gallery-timeline'] });
  P.show('gallery-timeline', 0); P.pan('gallery-timeline', 1, 0, s.t1 - s.t0, 0, 'sine.inOut');
  s.el.insertAdjacentHTML('beforeend', `<div class="ctr own" style="top:1110px;z-index:4"><div class="bigchip" style="color:var(--teal);background:#04122b;font-size:58px;padding:32px 46px;box-shadow:0 16px 60px rgba(0,0,0,.8)">${ico('server')}<span style="color:#fff">Our own server</span></div></div>`);
  tl.fromTo(s.$('.own'), { autoAlpha: 0, scale: 1.7, rotation: -8 }, { autoAlpha: 1, scale: 1, rotation: -3, duration: 0.28, ease: 'power4.in' }, word('hook', 'ours', 'own') - 0.2);
})();
(() => {
  const s = scene('view', `<div class="title" style="top:215px">Your <em>photos</em>,<br>your server</div>`);
  const P = phoneShots(s, { ...PH, images: ['gallery-timeline', 'gallery-photo', 'gallery-albums'] });
  P.show('gallery-timeline', s.t0); P.pan('gallery-timeline', 0.5, s.t0, 1.8, 0.15);
  P.show('gallery-photo', word('view', 'phone', 'Timeline') + 0.1);
  P.show('gallery-albums', word('view', 'phone', 'albums') + 0.1);
})();
(() => {
  const s = scene('files', `<div class="title" style="top:215px">Your <em>files</em>,<br>on every device</div>`);
  const P = phoneShots(s, { ...PH, images: ['nc-files', 'nc-sheet'] });
  P.show('nc-files', s.t0); P.show('nc-sheet', s.t0 + 1.15);
  same(s, cue('files', 'files').sents[1].start);
})();
(() => {
  const s = scene('board', `<div class="title" style="top:215px">Sketch your<br><em>plans</em></div>`);
  const P = phoneShots(s, { ...PH, images: ['whiteboard'] });
  P.show('whiteboard', s.t0); P.pan('whiteboard', 0.6, s.t0 + 0.4, 2.2);
  same(s, sent('board', 'board', 1));
})();
(() => {
  const s = scene('calls', `<div class="title" style="top:215px">Video <em>calls</em>,<br>right in the browser</div>`);
  const P = phoneShots(s, { ...PH, images: ['meet'] });
  P.show('meet', s.t0);
  tl.fromTo(P.img('meet'), { scale: 1, transformOrigin: '50% 20%' }, { scale: 1.08, duration: s.t1 - s.t0, ease: 'none' }, s.t0);
  same(s, sent('calls', 'calls', 1));
})();
(() => {
  const rows = [['code', 'Open source', 'every app of it', '#29dfc5'], ['eyeoff', 'No ads', 'and no tracking for them', '#ff6554'], ['server', 'Your storage', 'full? add a disk', '#ffd34e']];
  const s = scene('price', `<div class="title" style="top:225px">What you <em>get</em></div>
    ${rows.map(([i, a, b, c], k) => `<div class="card bigrow r${k}" style="top:${400 + k * 245}px;height:205px"><i style="background:${c}">${ico(i)}</i><div><b style="font-size:58px">${a}</b><small style="font-size:35px">${b}</small></div></div>`).join('')}`);
  const at = [cue('price', 'free').start, sent('price', 'free', 1), word('price', 'free', 'storage')];
  rows.forEach((_, k) => slide(s.$('.r' + k), at[k] - 0.1, k % 2 ? 140 : -140, { duration: 0.45 }));
})();
tryCard();
