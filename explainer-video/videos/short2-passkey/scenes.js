// Short 2: the real Invitation Desk and join page (the pictures of operator episode 2).
const DIR = '../ops2-safety/shots';
(() => {
  const s = scene('hook', `
    <div class="hook bad" style="top:225px">Imagine never<br>needing a<br><em>password</em> again</div>
    <div class="card pw" style="left:130px;top:700px;width:820px;height:170px;display:flex;align-items:center;gap:34px;padding:0 44px;font-size:76px;color:var(--mute)">${ico('lock')}<span style="font:800 80px/1 var(--mono);letter-spacing:.12em;color:#fff">••••••••</span></div>
    <svg class="abs" style="left:90px;top:650px" width="900" height="270"><path class="x" pathLength="1" stroke-dasharray="1" d="M30 240 L870 30" stroke="#ff6554" stroke-width="22" stroke-linecap="round"/></svg>
    <div class="ctr fi" style="top:960px"><div style="width:280px;height:280px;border-radius:50%;background:var(--teal);color:#071d3b;display:grid;place-items:center;font-size:180px;box-shadow:0 0 110px rgba(41,223,197,.55)">${ico('finger')}</div></div>`);
  tl.fromTo(s.$('.pw'), { scale: 1 }, { scale: 1.05, duration: 0.5, yoyo: true, repeat: 2 * Math.max(0, Math.round((cue('hook', 'watch').start - 1) / (2 * 0.5))) + 1, ease: 'sine.inOut' }, 0);
  draw(s.$('.x'), word('hook', 'watch', 'needing') - 0.1, 0.45);
  tl.to(s.$('.pw'), { opacity: 0.45, duration: 0.4 }, word('hook', 'watch', 'password'));
  pop(s.$('.fi'), word('hook', 'watch', 'password') - 0.1);
})();

(() => {
  const s = scene('invite', `<div class="title" style="top:225px">It starts with<br>an <em>invitation</em></div>`);
  const W = shotWin(s, { left: 90, top: 440, width: 900, height: 800, url: 'join.riverchoir.example/desk', dir: DIR });
  const D = 'desk-1-issued', t = cue('invite', 'mira').start;
  rise(W.el, t - 0.15);
  W.show(D, s.t0, [92, 655, 690, 560], 0.01, 0);
  const qr = W.box(D, '#issued-qr');
  W.move(D, qr, word('invite', 'mira', 'and scans') - 0.5, 0.8);
  W.el.insertAdjacentHTML('beforeend', '<div class="abs scan" style="left:150px;width:600px;top:140px;height:10px;border-radius:5px;background:#29dfc5;box-shadow:0 0 40px 12px rgba(41,223,197,.7)"></div>');
  tl.fromTo(s.$('.scan'), { autoAlpha: 0, y: 0 }, { autoAlpha: 1, y: 560, duration: 0.9, ease: 'sine.inOut' }, word('invite', 'mira', 'scans') - 0.1);
})();

(() => {
  const s = scene('phone', '');
  const P = shotWin(s, { left: 190, top: 205, width: 700, height: 1080, phone: true, dir: DIR });
  const top = [10, 80, 370, 320];
  tl.fromTo(P.el, { y: 120 }, { y: 0, duration: 0.6 }, s.t0);
  P.show('join-0-welcome', s.t0, [10, 70, 370, 520], 0.01, 0);
  const nm = word('phone', 'name', 'picks');
  P.show('join-1-form', nm - 0.1, top, 0.2, 0);
  P.mark('join-1-form', P.box('join-1-form', '#username'), nm + 0.3, cue('phone', 'passkey').start);
  P.el.insertAdjacentHTML('beforeend', `<div class="sheet abs" style="left:0;bottom:0;width:100%;height:620px;border-radius:44px 44px 0 0;background:#10294f;text-align:center;padding-top:56px;box-shadow:0 -20px 80px rgba(0,0,0,.5)">
    <div class="fp" style="width:210px;height:210px;margin:0 auto;border-radius:50%;background:var(--teal);color:#071d3b;display:grid;place-items:center;font-size:136px">${ico('finger')}</div>
    <div style="font:800 54px/1.1 var(--display);margin-top:36px">Create a passkey</div>
    <div class="ways" style="display:flex;justify-content:center;gap:18px;margin-top:38px">${['Fingerprint', 'Face', 'PIN'].map((x) => `<span class="chip way" style="font-size:34px;padding:18px 28px">${x}</span>`).join('')}</div></div>`);
  const sh = P.el.querySelector('.sheet'), pk = cue('phone', 'passkey').start, pa = cue('phone', 'paper').start;
  tl.fromTo(sh, { yPercent: 110 }, { yPercent: 0, duration: 0.5 }, pk);
  ['fingerprint', 'face', 'PIN'].forEach((w, k) => tl.to(P.el.querySelectorAll('.way')[k], { backgroundColor: '#29dfc5', color: '#071d3b', duration: 0.2 }, word('phone', 'key', w)));
  tl.fromTo(P.el.querySelector('.fp'), { scale: 1 }, { scale: 1.14, duration: 0.25, yoyo: true, repeat: 3, immediateRender: false }, word('phone', 'key', 'that is'));
  // The codes on paper: example codes, drawn (the page shows its own only once).
  s.el.insertAdjacentHTML('beforeend', `<div class="abs paper" style="left:200px;top:470px;width:680px;padding:54px 60px 60px;background:#fbf7ea;color:#1c2333;border-radius:10px;box-shadow:0 40px 110px rgba(0,0,0,.7)">
    <div style="font:800 52px/1 var(--display)">Recovery codes</div>
    ${['••••  ••••  ••••', '••••  ••••  ••••', '••••  ••••  ••••', '••••  ••••  ••••'].map((c) => `<div class="cd" style="margin-top:38px;padding-bottom:16px;border-bottom:3px solid #d8cfb4;font:700 46px/1 var(--mono);white-space:pre;color:#35507e">${c}</div>`).join('')}</div>`);
  tl.fromTo(s.$('.paper'), { autoAlpha: 0, y: 500, rotation: 8 }, { autoAlpha: 1, y: 0, rotation: -3, duration: 0.6, ease: 'back.out(1.2)' }, pa);
  fade(s.$$('.cd'), pa + 0.5, { stagger: 0.2, duration: 0.3 });
  const dn = cue('phone', 'done').start;
  tl.to(s.$('.paper'), { autoAlpha: 0, y: -400, duration: 0.4, ease: 'power2.in' }, dn - 0.3);
  tl.set(sh, { autoAlpha: 0 }, pa + 0.6);
  P.show('join-2-done', pa + 0.6, [10, 70, 370, 430], 0.01, 0);
})();

(() => {
  const apps = [['photo', 'Photos', '#ff6554'], ['folder', 'Files', '#13d5f5'], ['video', 'Calls', '#3ee08f'], ['pencil', 'Whiteboard', '#b48bff'], ['mail', 'Mail', '#ffd34e'], ['code', 'Code', '#8fd3ff']];
  const pos = apps.map((_, k) => { const a = (-90 + k * 60) * Math.PI / 180; return [540 + Math.cos(a) * 350, 700 + Math.sin(a) * 350]; });
  const s = scene('apps', `
    <svg class="abs" style="left:0;top:0" width="1080" height="1920">${pos.map(([x, y]) => `<path class="ln" pathLength="1" stroke-dasharray="1" d="M540 700 L${x} ${y}" stroke="#29dfc5" stroke-width="6" opacity=".6"/>`).join('')}</svg>
    <div class="abs key" style="left:415px;top:575px;width:250px;height:250px;border-radius:50%;background:var(--teal);color:#071d3b;display:grid;place-items:center;font-size:160px;box-shadow:0 0 110px rgba(41,223,197,.5)">${ico('finger')}</div>
    ${apps.map(([i, n, c], k) => `<div class="abs ap" style="left:${pos[k][0] - 110}px;top:${pos[k][1] - 85}px;width:220px;text-align:center"><div style="width:150px;height:150px;margin:0 auto;border-radius:42px;background:${c};color:#071d3b;display:grid;place-items:center;font-size:86px">${ico(i)}</div><div style="font:700 34px/1 var(--display);margin-top:14px">${n}</div></div>`).join('')}
    <div class="ctr np" style="top:1195px"><div class="bigchip" style="color:var(--ok);font-size:42px;padding:20px 34px">${ico('shield')}<span style="color:#fff">No password to steal</span></div></div>`);
  pop(s.$('.key'), s.t0 + 0.05);
  const at = [word('apps', 'every', 'photos'), word('apps', 'every', 'files'), word('apps', 'every', 'calls'), word('apps', 'every', 'everything'), word('apps', 'every', 'everything') + 0.15, word('apps', 'every', 'everything') + 0.3];
  s.$$('.ap').forEach((a, k) => { draw(s.$$('.ln')[k], at[k] - 0.25, 0.3); pop(a, at[k] - 0.05, { duration: 0.45 }); });
  pop(s.$('.np'), word('apps', 'steal', 'no password') - 0.1);
})();
endCard();
