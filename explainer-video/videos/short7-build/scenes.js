// Short 7: the real setup wizard (example data, nothing is created) and its globe,
// recorded picture by picture with capture/globe.mjs.
(() => {
  const s = scene('hook', `
    <div class="hook good" style="top:215px">Your own <em>cloud</em>.<br>One command.</div>
    <div class="abs term" style="left:60px;top:500px;width:960px;height:300px;z-index:2"><div class="tbar"><i></i><i></i><i></i></div>
      <p><u>$</u> <span class="c"></span><span class="cur">▍</span></p><p class="o2" style="color:var(--teal);font-size:40px">Opening your browser …</p></div>
    <div class="abs peek" style="left:240px;top:760px;width:600px;height:530px;overflow:hidden;-webkit-mask-image:radial-gradient(circle at 50% 50%,#000 256px,transparent 262px)"><img src="shots/globe/171.jpg" alt="" style="position:absolute;left:-20px;top:-76px;width:640px"></div>`);
  tl.fromTo(s.$('.peek'), { scale: 0.92 }, { scale: 1.12, duration: s.t1 - s.t0, ease: 'none' }, 0);
  const go = cue('hook', 'one').start; // typed while the voice says "One command"
  tl.fromTo(s.$('.cur'), { opacity: 1 }, { opacity: 0, duration: 0.01, repeat: 2 * Math.floor(go / 0.8) - 1, yoyo: true, repeatDelay: 0.39 }, 0.4);
  tl.set(s.$('.cur'), { opacity: 1 }, go - 0.1);
  type(s.$('.c'), './smallworlds-setup', go - 0.05, 1.1);
  tl.set(s.$('.cur'), { autoAlpha: 0 }, go + 1.3);
  fade(s.$('.o2'), go + 1.45, { duration: 0.1 });
})();
(() => {
  const G = window.GLOBE, n = (f) => String(f).padStart(3, '0');
  const s = scene('globe', `<div class="title" style="top:200px">Tick what you <em>want</em></div>
    <canvas class="abs gl" width="890" height="952" style="left:155px;top:300px;width:770px;height:824px;border-radius:44px;box-shadow:0 30px 100px rgba(0,0,0,.6)"></canvas>
    <div class="abs" style="left:60px;width:960px;top:1150px;display:flex;flex-wrap:wrap;justify-content:center;gap:14px">${["Photos", "Files", "Video calls", "Whiteboard"].map((x) => `<span class="ck" style="display:inline-flex;align-items:center;gap:12px;padding:14px 22px;border-radius:18px;background:#e7f3ea;color:#123b27;font:800 34px/1 var(--display)"><span style="width:38px;height:38px;border-radius:10px;background:#2f7255;color:#fff;display:grid;place-items:center;font-size:28px">${ico("check", "stroke-width:3.5")}</span>${x}</span>`).join("")}</div>
    <div hidden>${Array.from({ length: G.frames }, (_, f) => `<img src="shots/globe/${n(f)}.jpg" alt="">`).join('')}</div>`);
  const img = s.$$('img'), g = s.$('.gl').getContext('2d'), p = { f: 0 };
  const put = () => { const i = img[Math.max(0, Math.min(G.frames - 1, Math.round(p.f)))]; g.drawImage(i, 0, 0, 890, 952); };
  // The globe plays so that each continent appears on its word.
  const keys = [[s.t0, 0], ...[['Photos', 'immich'], ['Files', 'nextcloud'], ['Video', 'jitsi'], ['whiteboard', 'excalidraw'], ['world', 'forgejo'], ['grows', 'stalwart']].map(([w, a]) => [word('globe', 'pick', w) - 0.1, G.ticks[a]]), [s.t1, G.frames - 1]];
  ['Photos', 'Files', 'Video', 'whiteboard'].forEach((w, k) => pop(s.$$('.ck')[k], word('globe', 'pick', w) - 0.1, { duration: 0.35 }));
  tl.set(p, { f: 0, onUpdate: put }, Math.max(0, s.t0 - 0.02));
  for (let k = 1; k < keys.length; k++) tl.fromTo(p, { f: keys[k - 1][1] }, { f: keys[k][1], duration: keys[k][0] - keys[k - 1][0], ease: 'none', immediateRender: false, onUpdate: put }, keys[k - 1][0]);
})();
(() => {
  const s = scene('where', `
    <div class="title" style="top:225px">You <em>bring</em></div>
    <div class="card bigrow d" style="top:345px;height:200px"><i style="background:var(--teal)">${ico('globe')}</i><div><b style="font-size:56px">A domain</b><small style="font-size:34px">your-family.net</small></div></div>
    <div class="card a" style="left:110px;top:600px;width:415px;height:560px"></div><div class="card b" style="left:555px;top:600px;width:415px;height:560px"></div>
    <div class="abs a" style="left:110px;width:415px;top:680px;font-size:210px;color:var(--cyan);display:grid;place-items:center">${ico('server')}</div><div class="lab a" style="left:110px;width:415px;top:960px;font-size:46px">Rented server<small style="font-size:32px">you pick the provider</small></div>
    <div class="abs b" style="left:555px;width:415px;top:680px;font-size:210px;color:var(--sun);display:grid;place-items:center">${ico('home')}</div><div class="lab b" style="left:555px;width:415px;top:960px;font-size:46px">At home<small style="font-size:32px">on your own hardware</small></div>`);
  fade(s.$('.title'), s.t0, { duration: 0.3 });
  slide(s.$('.d'), word('where', 'pick', 'domain') - 0.2, -140, { duration: 0.45 });
  rise(s.$$('.a'), word('where', 'pick', 'rented') - 0.2, { duration: 0.45 }); rise(s.$$('.b'), word('where', 'pick', 'computer') - 0.2, { duration: 0.45 });
})();
const DIR = '../ops1-built/shots';
(() => {
  const s = scene('plan', `<div class="title" style="top:225px">You see the <em>plan</em> first</div>`);
  const W = shotWin(s, { left: 50, top: 350, width: 980, height: 930, url: 'SmallWorlds setup', dir: DIR });
  const A = 'wizard-2-hetzner', B = 'wizard-5-plan';
  fade(s.$('.title'), s.t0, { duration: 0.3 }); rise(W.el, s.t0 + 0.05);
  const c = W.box(A, '#check-hetzner');
  W.show(A, s.t0, [300, c[1] - 420, 680, 560], 0.01, 0);
  W.mark(A, c, word('plan', 'checks', 'checks'), null, 10);
  W.show(B, word('plan', 'checks', 'shows') - 0.15, [300, 270, 680, 600], 0.25, 0);
  W.move(B, [300, 770, 680, 600], word('plan', 'checks', 'before') - 0.2, 1.3);
})();
(() => {
  const s = scene('run', `<div class="title" style="top:225px">Press <em>install</em></div>`);
  const W = shotWin(s, { left: 50, top: 350, width: 980, height: 800, url: 'SmallWorlds setup', dir: DIR });
  const A = 'wizard-6-installing';
  fade(s.$('.title'), s.t0, { duration: 0.3 }); rise(W.el, s.t0 + 0.05);
  W.show(A, s.t0, [300, 240, 680, 540], 0.01, 0);
  s.el.insertAdjacentHTML('beforeend', '<div class="ctr cof" style="top:1060px;z-index:4;font-size:210px;line-height:1">☕</div>');
  pop(s.$('.cof'), word('run', 'go', 'coffee') - 0.25);
})();
(() => {
  const s = scene('done', `<div class="title" style="top:215px">Invite your <em>family</em></div>
    <div class="ctr qr" style="top:560px"><div style="padding:34px;background:#fff;border-radius:44px;box-shadow:0 40px 110px rgba(0,0,0,.6)">${qrSvg(440)}</div></div>
    <div class="ctr np" style="top:1165px;z-index:4"><div class="bigchip" style="color:var(--ok);background:#04122b">${ico('finger')}<span style="color:#fff">No passwords</span></div></div>`);
  const P = shotWin(s, { left: 240, top: 330, width: 600, height: 960, phone: true, dir: '../ops2-safety/shots' });
  fade(s.$('.title'), s.t0, { duration: 0.3 });
  tl.fromTo(P.el, { y: 160, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.45 }, s.t0 + 0.05);
  P.show('join-0-welcome', s.t0, [10, 70, 370, 560], 0.01, 0);
  pop(s.$('.np'), word('done', 'in', 'passwords') - 0.25);
  const q = word('done', 'in', 'just') - 0.05;
  tl.to(P.el, { x: -900, autoAlpha: 0, duration: 0.35, ease: 'power2.in' }, q - 0.25);
  pop(s.$('.qr'), q, { duration: 0.4 });
})();
tryCard();
