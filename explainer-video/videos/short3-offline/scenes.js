// Short 3: a community without internet (the drill figures are in doc/local-deployment.md).
(() => {
  const s = scene('hook', `
    <div class="hook bad" style="top:215px">The internet<br>is <em>gone</em>.</div>
    <div class="ctr wifi" style="top:560px"><div style="font-size:560px;color:var(--coral);display:grid">${ico('wifioff', 'stroke-width:1.3')}</div></div>
    <div class="hook good h2" style="top:215px;font-size:96px">Our photos are<br><em>still here</em>.</div>
    ${Array.from({ length: 9 }, (_, k) => `<div class="ptile" style="left:${110 + (k % 3) * 293}px;top:${470 + Math.floor(k / 3) * 200}px;width:274px;height:182px">${photoTile(k + 1, 274, 182)}</div>`).join('')}
    <div class="abs two" style="left:110px;top:1100px;width:860px;display:flex;gap:24px">
      <div class="card f" style="position:relative;flex:1;height:170px;display:flex;align-items:center;justify-content:center;gap:24px;font:800 46px/1 var(--display)"><span style="font-size:84px;color:var(--cyan);display:grid">${ico('folder')}</span>Files</div>
      <div class="card v" style="position:relative;flex:1;height:170px;display:flex;align-items:center;justify-content:center;gap:24px;font:800 46px/1 var(--display)"><span style="font-size:84px;color:var(--ok);display:grid">${ico('video')}</span>Calls</div></div>`);
  const p = cue('hook', 'still').start;
  tl.fromTo(s.$('.wifi'), { scale: 1 }, { scale: 1.07, duration: 0.5, yoyo: true, repeat: 2 * Math.max(0, Math.round((p - 1.5) / (2 * 0.5))) + 1, ease: 'sine.inOut' }, 0.1);
  hide([s.$('.hook'), s.$('.wifi')], p - 0.25, { duration: 0.2 });
  rise(s.$('.h2'), p - 0.05, { duration: 0.4 });
  s.$$('.ptile').forEach((t, k) => pop(t, p + 0.1 + k * 0.08, { duration: 0.45 }));
  pop(s.$('.f'), word('hook', 'still', 'files') - 0.15); pop(s.$('.v'), word('hook', 'still', 'video') - 0.1);
})();

(() => {
  const dev = [['phone', 130, 990], ['laptop', 430, 1060], ['phone', 730, 990]];
  const s = scene('home', `
    <div class="title" style="top:225px">One computer,<br><em>right here at home</em></div>
    <svg class="abs" style="left:0;top:0" width="1080" height="1920"><path class="roof" pathLength="1" stroke-dasharray="1" d="M90 660 L540 410 L990 660 M150 628 V1275 H930 V628" fill="none" stroke="#29dfc5" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/>
      <g fill="none" stroke="#ffd34e" stroke-width="9" stroke-linecap="round" stroke-dasharray="0 26"><path class="fl" d="M540 850 C 500 930 320 900 260 1000"/><path class="fl" d="M540 850 V1070"/><path class="fl" d="M540 850 C 580 930 760 900 820 1000"/></g></svg>
    <div class="abs srv" style="left:425px;top:610px;width:230px;height:230px;border-radius:54px;background:var(--teal);color:#071d3b;display:grid;place-items:center;font-size:146px;box-shadow:0 0 90px rgba(41,223,197,.5)">${ico('server')}</div>
    ${dev.map(([i, x, y]) => `<div class="abs dv" style="left:${x + 20}px;top:${y + 10}px;width:180px;height:180px;display:grid;place-items:center;font-size:170px;color:#eef4ff">${ico(i, 'stroke-width:1.5')}</div>`).join('')}`);
  fade(s.$('.title'), s.t0, { duration: 0.3 });
  draw(s.$('.roof'), s.t0, 0.9);
  pop(s.$('.srv'), word('home', 'one', 'one computer') - 0.2);
  s.$$('.dv').forEach((d, k) => pop(d, word('home', 'one', 'right') - 0.2 + k * 0.15));
  fade(s.$$('.fl'), word('home', 'one', 'right') + 0.2); flow(s.$$('.fl'), word('home', 'one', 'right') + 0.2, s.t1, 90);
})();

(() => {
  const stick = (c, i, t, d) => `<div style="position:relative;height:430px"><div class="abs" style="left:150px;top:0;width:130px;height:110px;border-radius:12px 12px 0 0;background:#c9d4e6"><i class="abs" style="left:26px;top:34px;width:26px;height:26px;background:#5d6c86"></i><i class="abs" style="right:26px;top:34px;width:26px;height:26px;background:#5d6c86"></i></div>
    <div class="abs" style="left:85px;top:108px;width:260px;height:322px;border-radius:26px 26px 46px 46px;background:${c};color:#071d3b;display:grid;place-items:center;font-size:150px">${ico(i)}</div></div><div class="lab" style="position:static;margin-top:34px;font-size:46px">${t}<small style="font-size:32px">${d}</small></div>`;
  const s = scene('sticks', `
    <div class="title q" style="top:225px">And if that computer<br><em style="color:var(--coral)">breaks</em>?</div>
    <div class="title q2" style="top:225px">Two sticks bring<br>it <em>all back</em></div>
    <div class="abs brk" style="left:340px;top:560px;width:400px;height:400px;border-radius:90px;background:#3a2530;border:6px solid var(--coral);color:var(--coral);display:grid;place-items:center;font-size:250px">${ico('server')}</div>
    <div class="abs s1" style="left:90px;top:500px;width:430px">${stick('#29dfc5', 'box', 'Software', 'every app, about 12 GB')}</div>
    <div class="abs s2" style="left:560px;top:500px;width:430px">${stick('#ffd34e', 'photo', 'Our data', 'a copy, made beforehand')}</div>`);
  const w = word('sticks', 'breaks', 'breaks'), o = cue('sticks', 'two').start;
  fade(s.$('.q'), s.t0, { duration: 0.2 }); pop(s.$('.brk'), s.t0 + 0.1);
  tl.fromTo(s.$('.brk'), { x: 0 }, { x: 16, duration: 0.05, yoyo: true, repeat: 7, ease: 'none', immediateRender: false }, w);
  hide([s.$('.q'), s.$('.brk')], o - 0.3, { duration: 0.2 });
  fade(s.$('.q2'), o - 0.05, { duration: 0.3 });
  tl.fromTo(s.$('.s1'), { autoAlpha: 0, y: -260 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'back.out(1.3)' }, sent('sticks', 'two', 0) - 0.1);
  tl.fromTo(s.$('.s2'), { autoAlpha: 0, y: -260 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'back.out(1.3)' }, sent('sticks', 'two', 1) - 0.1);
})();

(() => {
  const box = (cls, top, l, c, d) => `<div class="card ${cls}" style="left:110px;top:${top}px;width:860px;height:330px;padding:44px 54px"><div style="font:700 42px/1 var(--display);color:var(--mute)">${l}</div><div style="display:flex;align-items:baseline;gap:26px;margin-top:26px"><b style="font:800 190px/1 var(--display);letter-spacing:-.04em;color:${c};font-variant-numeric:tabular-nums">0</b><span style="font:800 62px/1 var(--display)">minutes</span></div></div>`;
  const s = scene('drill', `
    <div class="title" style="top:225px">Our drill, <em>offline</em></div>
    ${box('i', 350, 'Install everything', 'var(--teal)')}${box('r', 710, 'Restore the data', 'var(--sun)')}
    <div class="ctr pk" style="top:1110px"><div class="bigchip" style="color:var(--ok);font-size:42px">${ico('finger')}<span style="color:#fff">Same passkeys as before</span></div></div>`);
  fade(s.$('.title'), s.t0, { duration: 0.3 });
  rise(s.$('.i'), s.t0 + 0.2); count(s.$('.i b'), 23, word('drill', 'install', 'took') - 0.2, 1.3);
  rise(s.$('.r'), cue('drill', 'restore').start - 0.1); count(s.$('.r b'), 7, word('drill', 'restore', 'took'), 0.5);
  pop(s.$('.pk'), word('drill', 'passkeys', 'signs') - 0.1);
})();
endCard();
