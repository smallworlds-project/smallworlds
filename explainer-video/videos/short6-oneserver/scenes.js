// Short 6: what Ring 0 runs. Names and versions are from ring0.json, 2026-12-29;
// the board is the public one, captured from that same file.
const tiles = (rows, top) => rows.map(([i, a, v, c], k) => `<div class="tile2 t${k}" style="left:${k % 2 ? 560 : 80}px;top:${top + Math.floor(k / 2) * 240}px"><i style="background:${c}">${ico(i)}</i><b>${a}</b><em></em><small>${v}</small></div>`).join('');
(() => {
  const s = scene('hook', `
    <div class="hook good" style="top:215px"><em>One</em> server.</div>
    <div class="ctr sv" style="top:400px"><div style="width:470px;height:470px;border-radius:110px;background:var(--sun);color:#071d3b;display:grid;place-items:center;font-size:300px;box-shadow:0 0 150px rgba(255,211,78,.5)">${ico('server')}</div></div>
    <div class="hook q" style="top:960px;font-size:88px">How much<br>runs on it<em>?</em></div>`);
  tl.fromTo(s.$('.sv'), { scale: 1 }, { scale: 1.09, duration: 0.42, yoyo: true, repeat: 2 * Math.max(0, Math.round((sent('hook', 'one', 1) - 0.84) / (2 * 0.42))) + 1, ease: 'sine.inOut' }, 0);
  pop(s.$('.q'), sent('hook', 'one', 1) - 0.1);
})();
(() => {
  const rows = [['photo', 'Photos', 'Gallery 6.0.0', '#ff6554'], ['folder', 'Files', 'Nextcloud 35.0.4', '#13d5f5'], ['doc', 'Office', 'Euro-Office 9.3.4', '#8fd3ff'], ['video', 'Video calls', 'Jitsi 11653', '#3ee08f'],
    ['mail', 'Mail', 'Stalwart 1.3.2', '#ffd34e'], ['pencil', 'Whiteboard', 'Excalidraw', '#b48bff'], ['code', 'Git', 'Forgejo 15.0.14', '#ff9d5c'], ['home', 'Dashboard', 'Homepage 2.11.0', '#29dfc5']];
  const s = scene('board', `<div class="title" style="top:195px;font-size:64px">The <em>apps</em></div>${tiles(rows, 300)}`);
  ['Photos', 'files', 'office', 'video', 'mail', 'whiteboard', 'Git'].forEach((w, k) => pop(s.$('.t' + k), word('board', 'all', w) - 0.12, { duration: 0.4 }));
  pop(s.$('.t7'), word('board', 'all', 'Git') + 0.25, { duration: 0.4 });
})();
(() => {
  const rows = [['finger', 'Sign-in', 'Keycloak', '#29dfc5'], ['history', 'Backups', 'Velero 1.18.2', '#ffd34e'], ['chart', 'Monitoring', 'Grafana 13.4.1', '#ff9d5c'], ['net', 'Private net', 'Headscale 0.29.9', '#b48bff'],
    ['db', 'Databases', 'CloudNativePG', '#8fd3ff'], ['lock', 'Certificates', 'cert-manager', '#3ee08f']];
  const s = scene('platform', `<div class="title" style="top:225px">What holds it <em>together</em></div>${tiles(rows, 400)}`);
  ['sign-in', 'backups', 'monitoring', 'private'].forEach((w, k) => pop(s.$('.t' + k), word('platform', 'under', w) - 0.12, { duration: 0.4 }));
  pop(s.$('.t4'), word('platform', 'under', 'network') - 0.1, { duration: 0.4 }); pop(s.$('.t5'), word('platform', 'under', 'network') + 0.1, { duration: 0.4 });
})();
(() => {
  const s = scene('count', `<div class="abs dots" style="left:120px;top:760px;width:840px;display:grid;grid-template-columns:repeat(7,1fr);gap:26px">${'<span style="height:92px;border-radius:26px;background:var(--ok);box-shadow:0 0 34px rgba(62,224,143,.45)"></span>'.repeat(28)}</div>
    <div class="abs n" style="left:0;width:1080px;top:215px;text-align:center;font:800 430px/1 var(--display);letter-spacing:-.05em;color:#fff;font-variant-numeric:tabular-nums">0</div>
    <div class="abs l" style="left:0;width:1080px;top:645px;text-align:center;font:800 62px/1 var(--display);color:var(--ok)">all healthy</div>`);
  count(s.$('.n'), 28, s.t0, 0.9);
  s.$$('.dots span').forEach((d, k) => tl.fromTo(d, { autoAlpha: 0, scale: 0.2 }, { autoAlpha: 1, scale: 1, duration: 0.3, ease: 'back.out(2)' }, s.t0 + 0.05 + k * 0.035));
  pop(s.$('.l'), sent('count', 'n', 1) - 0.1);
})();
(() => {
  const s = scene('robots', `<div class="title r1" style="top:225px">Kept up to date<br>by <em>robots</em></div><div class="title r2" style="top:225px">Watch it <em>live</em></div>
    <div class="ctr u" style="top:1165px;z-index:4"><div class="bigchip mono" style="color:var(--teal);font-size:32px;padding:22px 30px;background:#04122b"><span style="color:#fff">smallworlds-project.github.io/smallworlds</span></div></div>`);
  const W = shotWin(s, { left: 50, top: 420, width: 980, height: 870, url: 'Ring 0 Board', dir: 'shots' });
  const N = 'ring0-0-board', C = W.box(N, '#commits'), L = cue('robots', 'live').start;
  fade(s.$('.r1'), s.t0, { duration: 0.3 }); rise(W.el, s.t0 + 0.05);
  W.show(N, s.t0, [C[0], C[1], C[2], 560], 0.01, 6);
  W.move(N, [C[0], C[1] + 560, C[2], 560], s.t0 + 1.2, L - s.t0 - 1.7);

  hide(s.$('.r1'), L - 0.3, { duration: 0.2 }); fade(s.$('.r2'), L - 0.05, { duration: 0.25 });
  W.move(N, [20, 430, 1240, 1100], L - 0.4, 0.9);
  pop(s.$('.u'), word('robots', 'live', 'watch') - 0.2);
})();
tryCard();
