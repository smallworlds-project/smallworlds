// Episode 2, first half: the sting, identity, and invitations (the real
// Invitation Desk and join page, captured by capture/join.sh).

// ---- intro ----
(() => {
  const s = scene('intro', `
    <div class="sting"><div class="logo">${logoSvg(130, 'logo-ep2')}</div>
      <div class="series">Operating a <em>SmallWorlds</em> cluster</div>
      <div class="sub">A series for operators</div></div>
    ${episodeTiles(600)}`);
  seriesIntro(s, 2, { four: s.t0 + 0.9, words: [], this: cue('intro', 'this').start + 0.4 });
})();

// ---- identity ----
(() => {
  const faces = [['M', '#29dfc5'], ['T', '#ffd34e'], ['I', '#ff9db0'], ['P', '#8fd3ff'], ['S', '#b6f0d6']];
  const names = ['mira', 'theo', 'ines', 'paul', 'sam'];
  const apps = [['folder', 'Files'], ['photo', 'Photos'], ['video', 'Calls'], ['pencil', 'Whiteboard'], ['git', 'Git'], ['mail', 'Mail']];
  const s = scene('identity', `
    <div class="kicker">Identity</div>
    <div class="headline">One sign-in, <em>by passkey</em></div>
    <div class="card realm members-realm" style="left:120px;top:290px;width:980px;height:440px">
      <h4>${ico('key')}Keycloak · the members' realm</h4>
      <div class="sub">identity.riverchoir.example</div>
      <div class="members">${faces.map(([l, c], k) => `<div class="mem m${k}"><div class="face" style="background:${c}">${l}<span class="pk">${ico('finger')}</span></div>${names[k]}</div>`).join('')}</div>
      <div class="pwfield">${ico('lock')}password<span class="strike"></span></div>
      <div class="okline">${ico('check')}Every member signs in with a passkey: fingerprint, face or PIN.</div>
    </div>
    <div class="divider"></div>
    <div class="card realm admin-realm" style="left:1200px;top:290px;width:600px;height:440px">
      <h4>${ico('shield')}The administration realm</h4>
      <div class="sub">kept apart from the members</div>
      <div class="members"><div class="mem"><div class="face" style="background:#9a62f5;color:#fff">${ico('user', 'font-size:44px')}</div>operator</div></div>
      <div class="okline" style="color:#e2d4ff">${ico('lock')}Keycloak, Argo CD and the Desks</div>
    </div>
    ${apps.map(([i, a], k) => `<div class="app a${k}" style="left:${120 + k * 282}px;top:850px">${ico(i)}${a}</div>`).join('')}
    <svg class="abs" style="left:0;top:0;overflow:visible" width="1920" height="1080">${apps.map((a, k) => `
      <path class="cl cl${k}" d="M${215 + k * 282} 848 L${300 + k * 150} 736" fill="none" stroke="rgba(41,223,197,.7)" stroke-width="3" stroke-dasharray="8 8"/>`).join('')}</svg>
    <div class="secretchip" style="left:120px;top:800px">each app: its own client, its secret in keycloak-secret</div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const kc = cue('identity', 'keycloak').start;
  rise(s.$('.members-realm'), kc - 0.1);
  s.$$('.members-realm .mem').forEach((m, k) => pop(m, kc + 0.6 + k * 0.15));
  s.$$('.members-realm .pk').forEach((p, k) => tl.fromTo(p, { scale: 0 }, { scale: 1, duration: 0.4, ease: 'back.out(2.5)' }, word('identity', 'keycloak', 'passkey') + k * 0.1));
  const np = cue('identity', 'nopw').start;
  fade(s.$('.pwfield'), np);
  tl.fromTo(s.$('.strike'), { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: 'power2.inOut' }, word('identity', 'nopw', 'passwords'));
  tl.to(s.$('.pwfield'), { autoAlpha: 0.45, duration: 0.4 }, word('identity', 'nopw', 'passwords') + 0.6);
  fade(s.$('.members-realm .okline'), cue('identity', 'nopw').end);
  const ad = cue('identity', 'admin').start;
  tl.fromTo(s.$('.divider'), { scaleY: 0 }, { scaleY: 1, duration: 0.6, transformOrigin: '50% 0%' }, ad + 0.2);
  slide(s.$('.admin-realm'), word('identity', 'admin', 'separate') - 0.3, 80);
  pop(s.$('.admin-realm .mem'), word('identity', 'admin', 'separate') + 0.3);
  fade(s.$('.admin-realm .okline'), word('identity', 'admin', 'members') + 0.2);
  const cli = cue('identity', 'clients').start;
  s.$$('.app').forEach((a, k) => pop(a, cli + k * 0.12));
  s.$$('.cl').forEach((c, k) => { fade(c, word('identity', 'clients', 'registers') + k * 0.08); flow(c, word('identity', 'clients', 'registers'), s.t1, 30); });
  fade(s.$('.secretchip'), word('identity', 'clients', 'installed'));
})();

// ---- invitations ----
(() => {
  const s = scene('invite', `
    <div class="kicker">Invitations</div>
    <div class="headline">People join <em>by invitation</em></div>
    <div class="tailbadge tb" style="left:900px;top:282px">${ico('lock')}private network only</div>
    <div class="card fragcard f1" style="left:1240px;width:560px;top:290px"><div class="lbl">The link</div><div class="url">join.riverchoir.example/<b>#${SHOTS['desk-1-issued'].code}</b></div></div>
    <div class="card fragcard f2" style="left:1240px;width:560px;top:480px"><div class="lbl">What the server sees</div><div class="log">GET / <span class="hit">200</span><br><span class="mute">the part after # stays in the browser</span></div></div>
    <div class="card fragcard f3" style="left:1240px;width:560px;top:690px"><div class="lbl">What the cluster keeps</div><div class="hash">a hash of the code — never the code</div></div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const W = shotWin(s, { left: 120, top: 270, width: 1060, height: 700, url: 'join.riverchoir.example/desk · Invitations', dir: 'shots' });
  const P = shotWin(s, { left: 1420, top: 250, width: 360, height: 751, phone: true, dir: 'shots' });
  W.el.after(s.$('.tb'));
  const D0 = 'desk-0-start', D1 = 'desk-1-issued';
  const by = cue('invite', 'by').start;
  tl.fromTo(W.el, { autoAlpha: 0, y: 60 }, { autoAlpha: 1, y: 0, duration: 0.8 }, by - 0.2);
  W.show(D0, by - 0.2, W.join(W.box(D0, 'header'), W.box(D0, '#new')), 0.01);
  const dk = cue('invite', 'desk').start;
  pop(s.$('.tb'), word('invite', 'desk', 'private'));
  W.mark(D0, W.box(D0, '#label'), word('invite', 'desk', 'creates') - 0.4, null);
  const code = word('invite', 'desk', 'short');
  W.show(D1, code, W.box(D1, '#issued'), 0.4);
  W.move(D1, W.join(W.box(D1, '#issued-qr'), W.box(D1, '#issued-link')), word('invite', 'desk', 'QR') - 0.6, 0.9);
  W.mark(D1, W.box(D1, '#issued-qr'), word('invite', 'desk', 'QR'), cue('invite', 'hash').start);
  W.mark(D1, W.box(D1, '#issued-code'), code + 0.4, cue('invite', 'hash').start);
  W.move(D1, W.box(D1, '#issued'), word('invite', 'desk', 'prints') - 0.3, 0.9);

  // The code in the fragment: what the server sees, what the cluster keeps.
  const hs = cue('invite', 'hash').start;
  W.move(D1, W.join(W.box(D1, '#issued-qr'), W.box(D1, '#issued-link')), hs - 0.2, 0.8);
  W.mark(D1, W.box(D1, '#issued-link'), hs + 0.5, cue('invite', 'redeem').start);
  hide(s.$('.tb'), hs - 0.3);
  // The three cards stand where the phone comes later.
  slide(s.$('.f1'), hs, 60);
  tl.fromTo(s.$('.f1 b'), { backgroundColor: 'rgba(255,211,78,0)' }, { backgroundColor: 'rgba(255,211,78,.35)', duration: 0.4, yoyo: true, repeat: 1 }, word('invite', 'hash', 'fragment'));
  slide(s.$('.f2'), word('invite', 'hash', 'server'), 60);
  slide(s.$('.f3'), word('invite', 'hash', 'hash') - 0.4, 60);
  const rd = cue('invite', 'redeem').start;
  hide([s.$('.f1'), s.$('.f2'), s.$('.f3')], rd - 0.4);

  // Mira's phone: welcome, about you, the passkey, done.
  tl.to(W.el, { autoAlpha: 0.35, duration: 0.5 }, rd - 0.2);
  tl.fromTo(P.el, { autoAlpha: 0, y: 80 }, { autoAlpha: 1, y: 0, duration: 0.8 }, rd - 0.4);
  tl.set(P.el, { autoAlpha: 0 }, s.t0);
  const full = [0, 0, 390, 844];
  P.show('join-0-welcome', rd - 0.4, full, 0.01, 0);
  P.show('join-1-form', word('invite', 'redeem', 'creates') - 0.5, full, 0.3, 0);
  P.el.insertAdjacentHTML('beforeend', `<div class="passkey" style="left:0;bottom:0;width:100%"><div class="fp">${ico('finger')}</div>Create a passkey<small>for identity.riverchoir.example<br>with your fingerprint</small></div>`);
  const sheet = P.el.querySelector('.passkey');
  const pk = word('invite', 'redeem', 'passkey');
  tl.fromTo(sheet, { yPercent: 105 }, { yPercent: 0, duration: 0.6, ease: 'power3.out' }, pk - 0.3);
  tl.fromTo(sheet.querySelector('.fp'), { scale: 1 }, { scale: 1.12, duration: 0.3, yoyo: true, repeat: 1, immediateRender: false }, pk + 0.6);
  const done = word('invite', 'redeem', 'signed');
  tl.to(sheet, { yPercent: 105, duration: 0.45, ease: 'power2.in' }, done - 0.6);
  P.show('join-2-done', done - 0.2, full, 0.3, 0);
})();
