// Short 4: Ring 0 goes first. The Update Desk and the board are the pictures of operator episode 3.
const DIR = '../ops3-updates/shots';
(() => {
  const s = scene('hook', `
    <div class="hook good" style="top:215px">Self-hosting<br>is <em>fun</em>.</div>
    <div class="hook bad h2" style="top:470px;font-size:88px">Until you press<br><em>update</em>.</div>
    <div class="abs btnu" style="left:190px;top:790px;width:700px;height:200px;border-radius:50px;background:linear-gradient(90deg,var(--teal),var(--cyan));color:#052032;display:flex;align-items:center;justify-content:center;gap:30px;font:800 84px/1 var(--display);box-shadow:0 24px 0 #0b6f7e,0 50px 90px rgba(0,0,0,.6)">${ico('sync')}Update</div>
    <div class="abs err mono" style="left:110px;top:1060px;width:860px;padding:38px 0;border-radius:26px;text-align:center;background:#2a0f18;border:5px solid var(--coral);color:#ffc1b9;font-size:56px;font-weight:700">502 Bad Gateway</div>`);
  const pr = word('hook', 'fun', 'update'), e = cue('hook', 'fun').end;
  tl.fromTo(s.$('.btnu'), { scale: 1 }, { scale: 1.05, duration: 0.5, yoyo: true, repeat: 2 * Math.max(0, Math.round((sent('hook', 'fun', 1) - 1) / (2 * 0.5))) + 1, ease: 'sine.inOut' }, 0);
  rise(s.$('.h2'), sent('hook', 'fun', 1) - 0.1, { duration: 0.4 });
  tl.to(s.$('.btnu'), { y: 20, boxShadow: '0 4px 0 #0b6f7e, 0 20px 40px rgba(0,0,0,.6)', duration: 0.1, yoyo: true, repeat: 1 }, pr + 0.1);
  tl.fromTo(s.$('.err'), { autoAlpha: 0, scale: 1.5 }, { autoAlpha: 1, scale: 1, duration: 0.22, ease: 'power4.in' }, e - 0.05);
  tl.to(s.$('.btnu'), { filter: 'grayscale(1) brightness(.6)', duration: 0.2 }, e + 0.15);
  tl.fromTo(s.el, { x: 0 }, { x: 14, duration: 0.045, yoyo: true, repeat: 7, ease: 'none', immediateRender: false }, e + 0.17);
})();

(() => {
  const s = scene('canary', `
    <div class="title" style="top:225px">One cluster whose<br>job is to <em>go first</em></div>
    <svg class="abs" style="left:0;top:0" width="1080" height="1920" fill="none" stroke-width="10">
      <circle class="r2" cx="540" cy="850" r="390" stroke="#9a62f5" opacity=".55" stroke-dasharray="6 22" stroke-linecap="round"/>
      <circle class="r0" cx="540" cy="850" r="215" stroke="#ffd34e"/></svg>
    <div class="abs core0" style="left:370px;top:680px;width:340px;height:340px;border-radius:50%;background:var(--sun);color:#071d3b;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px"><span style="font-size:150px;display:grid">${ico('server')}</span><b style="font:800 56px/1 var(--display)">Ring 0</b></div>
    ${[[190, 600], [890, 600], [190, 1100], [890, 1100]].map(([x, y], k) => `<div class="abs cm" style="left:${x - 75}px;top:${y - 75}px;width:150px;height:150px;border-radius:44px;background:#2c2a66;border:3px solid #9a62f5;color:#e2d4ff;display:grid;place-items:center;font-size:88px">${ico(k % 2 ? 'people' : 'home')}</div>`).join('')}
    <div class="ctr ex" style="top:1165px"><div class="bigchip" style="background:#0a1630;color:var(--sun);font-size:42px;padding:20px 34px">${ico('box')}<span style="color:#fff">Example data only</span></div></div>`);
  fade(s.$('.title'), s.t0, { duration: 0.3 });
  pop(s.$('.core0'), s.t0 + 0.2); tl.fromTo(s.$('.r0'), { scale: 0.7, autoAlpha: 0, transformOrigin: '50% 50%' }, { scale: 1, autoAlpha: 1, duration: 0.7 }, s.t0 + 0.5);
  fade(s.$('.r2'), word('canary', 'first', 'only')); tl.fromTo(s.$('.r2'), { rotation: 0, svgOrigin: '540 850' }, { rotation: 25, duration: s.t1 - s.t0, ease: 'none' }, s.t0);
  s.$$('.cm').forEach((c, k) => pop(c, word('canary', 'first', 'only') + k * 0.12));
  tl.fromTo(s.$('.core0'), { boxShadow: '0 0 0 0 rgba(255,211,78,.7)' }, { boxShadow: '0 0 0 70px rgba(255,211,78,0)', duration: 1, repeat: 1, immediateRender: false }, word('canary', 'ring', 'Ring'));
  pop(s.$('.ex'), word('canary', 'ring', 'example') - 0.2);
})();

(() => {
  const st = [['box', 'Installed', 'on Ring 0'], ['finger', 'Tested', 'with real sign-ins'], ['clock', 'Watched', 'for quiet minutes']];
  const s = scene('test', `
    <div class="title" style="top:225px">Every <em>update</em></div>
    ${st.map(([i, a, b], k) => `<div class="card bigrow r${k}" style="top:${350 + k * 190}px;height:168px"><i style="background:var(--sun)">${ico(i)}</i><div><b>${a}</b><small>${b}</small></div><div class="tickc">${ico('check', 'stroke-width:3')}</div></div>`).join('')}
    <div class="abs bad" style="left:110px;top:960px;width:860px;height:290px">
      <div class="abs upd" style="left:0;top:60px;width:330px;height:170px;border-radius:34px;background:var(--coral);color:#2a0f18;display:flex;align-items:center;justify-content:center;gap:18px;font:800 46px/1 var(--display)">${ico('box', 'font-size:70px')}Failed</div>
      <div class="abs wall" style="left:500px;top:10px;width:22px;height:270px;border-radius:11px;background:var(--sun);box-shadow:0 0 40px rgba(255,211,78,.6)"></div>
      <div class="abs" style="right:0;top:45px;width:250px;text-align:center;font:700 38px/1.1 var(--display)"><div style="font-size:130px;display:grid;place-items:center;color:var(--teal)">${ico('home')}</div>You</div></div>`);
  fade(s.$('.title'), s.t0, { duration: 0.3 });
  ['installed', 'tested', 'watched'].forEach((w, k) => { const a = word('test', 'steps', w); slide(s.$('.r' + k), a - 0.25, -120, { duration: 0.45 }); tl.fromTo(s.$('.r' + k + ' .tickc'), { scale: 0 }, { scale: 1, duration: 0.35, ease: 'back.out(2.5)' }, a + 0.35); });
  const f = cue('test', 'fails').start;
  rise(s.$('.bad'), f - 0.15, { duration: 0.4 });
  tl.to(s.$('.upd'), { x: 165, duration: 0.6, ease: 'power2.in' }, word('test', 'fails', 'never') - 0.45);
  tl.to(s.$('.upd'), { x: 60, rotation: -5, duration: 0.4, ease: 'power2.out' }, word('test', 'fails', 'never') + 0.15);
  tl.fromTo(s.$('.wall'), { scaleX: 1 }, { scaleX: 1.9, duration: 0.12, yoyo: true, repeat: 1, immediateRender: false }, word('test', 'fails', 'never') + 0.13);
})();

(() => {
  const s = scene('desk', `<div class="title" style="top:225px"><em>You</em> decide when</div>`);
  const W = shotWin(s, { left: 70, top: 350, width: 940, height: 900, url: 'Update Desk · on your computer', dir: DIR });
  const A = 'desk-0-path', B = 'desk-5-following';
  fade(s.$('.title'), s.t0, { duration: 0.3 }); rise(W.el, s.t0 + 0.05);
  W.show(A, s.t0, [100, 200, 700, 660], 0.01, 0);
  const go = W.box(A, '[data-plan]', 0);
  W.move(A, [700, 480, 470, 440], word('desk', 'decide', 'decide') - 0.2, 0.9);
  W.mark(A, go, word('desk', 'decide', 'when'), null, 10);
  W.show(B, word('desk', 'button', 'your server') - 0.1, [110, W.box(B, '#progress-section')[1] - 10, 700, 560], 0.3, 0);
})();

(() => {
  const s = scene('board', `<div class="title" style="top:225px">See for <em>yourself</em></div>
    <div class="ctr u" style="top:1165px"><div class="bigchip mono" style="color:var(--teal);font-size:32px;padding:22px 30px;background:#04122b"><span style="color:#fff">smallworlds-project.github.io/smallworlds</span></div></div>`);
  const W = shotWin(s, { left: 70, top: 350, width: 940, height: 790, url: 'Ring 0 Board', dir: DIR });
  const N = 'ring0-0-board';
  fade(s.$('.title'), s.t0, { duration: 0.3 }); rise(W.el, s.t0 + 0.05);
  W.show(N, s.t0, [20, 428, 760, 590], 0.01, 0);
  W.move(N, [20, 980, 760, 590], word('board', 'public', 'watch') - 0.1, 2.2);
  pop(s.$('.u'), word('board', 'public', 'public') - 0.4);
})();
endCard();
