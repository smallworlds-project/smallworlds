// Short 1: the photos leave the phone for someone else's computer, then come home.
(() => {
  const PX = 290, PY = 620, GX = 24, TW = 141, TH = 141; // the phone and its photo grid
  const tiles = Array.from({ length: 12 }, (_, k) => [PX + 13 + GX + (k % 3) * (TW + 16), PY + 110 + Math.floor(k / 3) * (TH + 16)]);
  const s = scene('hook', `
    <div class="hook h1" style="top:215px">Where are your<br><em>family photos</em><br>right now?</div>
    <div class="phoneframe" style="left:${PX}px;top:${PY}px;width:529px;height:760px"><div class="abs" style="left:26px;top:34px;font:700 36px/1 var(--display)">Photos</div></div>
    <div class="abs corp" style="left:190px;top:210px;width:700px;height:360px">
      <div class="tower" style="left:30px;width:180px;height:230px"></div><div class="tower" style="left:235px;width:230px;height:340px"></div><div class="tower" style="left:490px;width:180px;height:270px"></div>
      <div class="abs" style="left:0;width:700px;bottom:30px;display:flex;justify-content:center"><div class="bigchip" style="color:var(--coral);font-size:40px;padding:20px 32px">${ico('cloud')}<span style="color:#fff">Someone else's computer</span></div></div>
    </div>
    ${tiles.map(([x, y], k) => `<div class="ptile" style="left:${x}px;top:${y}px;width:${TW}px;height:${TH}px">${photoTile(k, TW, TH)}</div>`).join('')}`);
  const e = cue('hook', 'else').start;
  s.$$('.ptile').forEach((p, k) => tl.fromTo(p, { scale: 1 }, { scale: 1.06, duration: 0.25, yoyo: true, repeat: 1, ease: 'sine.inOut', immediateRender: false }, 0.5 + k * 0.1));
  tl.to(s.$('.h1'), { autoAlpha: 0, y: -60, duration: 0.35, ease: 'power2.in' }, e - 0.35);
  tl.fromTo(s.$('.corp'), { autoAlpha: 0, y: 70 }, { autoAlpha: 1, y: 0, duration: 0.6 }, e - 0.1);
  s.$$('.ptile').forEach((p, k) => tl.to(p, { x: 540 - TW / 2 - tiles[k][0] + ((k * 47) % 160 - 80), y: 330 - tiles[k][1], scale: 0.25, autoAlpha: 0, duration: 0.8, ease: 'power2.in' }, e + 0.15 + k * 0.1));
})();

(() => {
  const s = scene('home', `
    <div class="title" style="top:225px">What if they lived<br>on <em>your own</em>?</div>
    <svg class="abs" style="left:170px;top:440px" width="740" height="800" viewBox="0 0 740 800"><path class="roof" pathLength="1" stroke-dasharray="1" d="M30 360 L370 60 L710 360 M110 300 V760 H630 V300" fill="none" stroke="#29dfc5" stroke-width="20" stroke-linecap="round" stroke-linejoin="round"/></svg>
    <div class="abs srv" style="left:420px;top:720px;width:240px;height:240px;border-radius:56px;background:var(--teal);color:#071d3b;display:grid;place-items:center;font-size:150px;box-shadow:0 0 90px rgba(41,223,197,.5)">${ico('server')}</div>
    <div class="lab sl" style="left:290px;width:500px;top:1000px">Your server<small>your photos</small></div>
    ${Array.from({ length: 10 }, (_, k) => `<div class="ptile" style="left:${470 + (k % 2 ? 1 : -1) * (60 + (k * 71) % 330)}px;top:${430 + (k * 97) % 260}px;width:140px;height:140px">${photoTile(k, 140, 140)}</div>`).join('')}`);
  draw(s.$('.roof'), s.t0, 0.7);
  pop(s.$('.srv'), s.t0 + 0.2); fade(s.$('.sl'), s.t0 + 0.6);
  s.$$('.ptile').forEach((p, k) => {
    const a = s.t0 + 0.15 + k * 0.07;
    tl.fromTo(p, { autoAlpha: 0, scale: 0.4, x: 0, y: -80 }, { autoAlpha: 1, scale: 1, y: 0, duration: 0.35 }, a);
    tl.to(p, { x: 540 - 70 - parseFloat(p.style.left), y: 840 - 70 - parseFloat(p.style.top), scale: 0.2, autoAlpha: 0, duration: 0.5, ease: 'power2.in' }, a + 0.75);
  });
})();

(() => {
  const rows = [['photo', 'Photos', 'Immich', '#ff6554'], ['folder', 'Files', 'Nextcloud', '#13d5f5'], ['video', 'Video calls', 'Jitsi Meet', '#3ee08f'], ['pencil', 'Whiteboard', 'Excalidraw', '#9a62f5'], ['mail', 'Mail', 'Stalwart', '#ffd34e']];
  const s = scene('apps', `
    ${rows.map(([i, n, a, c], k) => `<div class="card bigrow r${k}" style="top:${235 + k * 182}px"><i style="background:${c}">${ico(i)}</i><div><b>${n}</b><small>${a}</small></div><div class="tickc">${ico('check', 'stroke-width:3')}</div></div>`).join('')}
    <div class="ctr one" style="top:1160px"><div class="bigchip" style="color:var(--teal)">${ico('finger')}<span style="color:#fff">One sign-in</span></div></div>`);
  rows.forEach((_, k) => slide(s.$('.r' + k), sent('apps', 'list', k) - 0.1, k % 2 ? 120 : -120, { duration: 0.5 }));
  const o = cue('apps', 'signin').start;
  pop(s.$('.one'), o - 0.1);
  s.$$('.tickc').forEach((t, k) => tl.fromTo(t, { autoAlpha: 0, scale: 0 }, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2.5)' }, word('apps', 'signin', 'opens') + k * 0.13));
})();

(() => {
  const s = scene('where', `
    <div class="title" style="top:225px">Where does it <em>run</em>?</div>
    <div class="card a" style="left:90px;top:380px;width:430px;height:500px"></div><div class="card b" style="left:560px;top:380px;width:430px;height:500px"></div>
    <div class="abs a" style="left:90px;width:430px;top:440px;text-align:center;font-size:210px;color:var(--cyan);display:grid;place-items:center">${ico('server')}</div>
    <div class="lab a" style="left:90px;width:430px;top:710px">Rented server<small>at a provider you pick</small></div>
    <div class="abs b" style="left:560px;width:430px;top:440px;text-align:center;font-size:210px;color:var(--sun);display:grid;place-items:center">${ico('home')}</div>
    <div class="lab b" style="left:560px;width:430px;top:710px">At home<small>on hardware you own</small></div>
    <div class="ctr c1" style="top:960px"><div class="bigchip" style="color:var(--teal)">${ico('code')}<span style="color:#fff">Open source</span></div></div>
    <div class="ctr c2" style="top:1110px"><div class="bigchip" style="color:var(--sun)">${ico('check')}<span style="color:#fff">No ads</span></div></div>`);
  fade(s.$('.title'), s.t0, { duration: 0.3 });
  rise(s.$$('.a'), word('where', 'runs', 'rented') - 0.2);
  rise(s.$$('.b'), word('where', 'runs', 'computer') - 0.2);
  pop(s.$('.c1'), sent('where', 'open', 0) - 0.1); pop(s.$('.c2'), sent('where', 'open', 1) - 0.1);
})();
endCard();
