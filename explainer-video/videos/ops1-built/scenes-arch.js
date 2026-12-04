// Episode 1, first half: the series sting, what you need, and the architecture
// (one node, four waves, a database and a bucket per application).

// ---- intro ----
(() => {
  const s = scene('intro', `
    <div class="sting"><div class="logo">${logoSvg(130, 'logo-ep1')}</div>
      <div class="series">Operating a <em>SmallWorlds</em> cluster</div>
      <div class="sub">A series for operators</div></div>
    ${episodeTiles(600)}`);
  seriesIntro(s, 1, {
    four: cue('intro', 'four').start,
    words: ['built', 'safe', 'updates', 'without'].map((w) => word('intro', 'four', w)),
    this: cue('intro', 'this').start,
  });
})();

// ---- what you need ----
(() => {
  const items = [
    ['globe', 'A domain name', 'riverchoir.example — every app gets a name under it'],
    ['cloud', 'A machine or a cloud account', 'a server you rent, or a computer you have'],
    ['key', 'A Git access token', 'for your private settings repository'],
    ['clock', 'An afternoon', 'the install itself takes about twenty minutes'],
  ];
  const s = scene('need', `
    <div class="kicker">What you need</div>
    <div class="headline">Four things to <em>start</em></div>
    ${items.map(([i, h, p], k) => `<div class="card need n${k}" style="left:${120 + k * 430}px">${ico(i)}<h4>${h}</h4><p>${p}</p></div>`).join('')}
    <div class="card auto">${ico('spark')}Everything else is automated.</div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  s.$$('.need').forEach((n, k) => pop(n, sent('need', 'list', k) - 0.1));
  rise(s.$('.auto'), cue('need', 'rest').start - 0.1);
  tl.fromTo(s.$('.auto .ico'), { rotation: -90, scale: 0 }, { rotation: 0, scale: 1, duration: 0.7, ease: 'back.out(2)' }, cue('need', 'rest').start + 0.2);
})();

// ---- architecture ----
(() => {
  const waves = [
    ['−10', 'Foundation', ['cert-manager', 'CloudNativePG', 'Storage', 'Traefik']],
    ['−5', 'Object storage', ['Garage S3']],
    ['0', 'Platform', ['Keycloak', 'Monitoring', 'Logs', 'Velero backups', 'Dashboard']],
    ['1', 'Your apps', ['Files', 'Photos', 'Calls', 'Whiteboard', 'Git', 'Mail']],
  ];
  const cols = ['Identity', 'Files', 'Photos', 'Git', 'Mail'];
  const colX = (k) => 850 + k * 192;
  const s = scene('arch', `
    <div class="kicker">Architecture</div>
    <div class="headline">One node, <em>four waves</em></div>
    <div class="machine"><span>One Linux machine</span></div>
    <div class="card layerbar lb0" style="top:820px">${ico('server')}<div><b>Linux</b><small>Debian or Ubuntu</small></div></div>
    <div class="card layerbar lb1" style="top:680px">${ico('layers')}<div><b>K3s</b><small>a compact Kubernetes</small></div></div>
    <div class="card layerbar lb2" style="top:540px">${ico('sync')}<div><b>Argo CD</b><small>installs and keeps everything else</small></div></div>
    <svg class="abs arrow" style="left:680px;top:560px;overflow:visible" width="140" height="80">
      <path d="M0 35 C 60 35, 70 35, 130 35" fill="none" stroke="#29dfc5" stroke-width="5" stroke-linecap="round" pathLength="1" stroke-dasharray="1"/>
      <path d="M116 22 L132 35 L116 48" fill="none" stroke="#29dfc5" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    <div class="wavegroup">${waves.map(([n, t, chips], k) => `
      <div class="card wave w${k}" style="top:${800 - k * 150}px"><div class="wl"><b>wave ${n}</b><small>${t}</small></div>
        <div class="chips">${chips.map((c) => `<span class="chip">${c}</span>`).join('')}</div></div>`).join('')}
    </div>
    <div class="dbgroup">
      ${cols.map((c, k) => `<div class="col c${k}" style="left:${colX(k)}px;top:330px"><span class="chip">${c}</span></div>
        <div class="cyl y${k}" style="left:${colX(k) + 25}px;top:440px">${ico('db')}<small>PostgreSQL</small></div>`).join('')}
      <svg class="abs links" style="left:0;top:0;overflow:visible" width="1920" height="1080">${cols.map((c, k) => `
        <path class="lk" d="M${colX(k) + 85} 600 L${colX(k) + 85} 844" fill="none" stroke="rgba(255,211,78,.7)" stroke-width="3" stroke-dasharray="8 8"/>`).join('')}</svg>
      <div class="card store"><h4>${ico('box')}One object store</h4>
        ${cols.map((c, k) => `<div class="bucket b${k}" style="left:${colX(k) - 820 + 10}px">${ico('key')}${c.toLowerCase()}</div>`).join('')}</div>
    </div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const node = cue('arch', 'node').start;
  tl.fromTo(s.$('.machine'), { autoAlpha: 0, scale: 0.95 }, { autoAlpha: 1, scale: 1, duration: 0.7 }, node);
  rise(s.$('.lb0'), node + 0.3);
  rise(s.$('.lb1'), word('arch', 'k3s', 'K3s'));
  rise(s.$('.lb2'), word('arch', 'k3s', 'Argo'));
  const waves0 = cue('arch', 'waves').start;
  fade(s.$('.arrow'), waves0);
  draw(s.$('.arrow path'), waves0, 0.7);
  ['w1', 'w2', 'w3', 'w4'].forEach((p, k) => {
    const at = cue('arch', p).start - 0.1;
    slide(s.$(`.wave.w${k}`), at, 60);
    s.$$(`.wave.w${k} .chip`).forEach((c, j) => pop(c, at + 0.5 + j * 0.18));
  });
  // The four waves give way to the per-application view.
  const db = cue('arch', 'db').start;
  hide(s.$('.wavegroup'), db - 0.5);
  s.$$('.col').forEach((c, k) => pop(c, db + k * 0.12));
  s.$$('.cyl').forEach((c, k) => pop(c, word('arch', 'db', 'PostgreSQL') + k * 0.12));
  const s3 = cue('arch', 's3').start;
  rise(s.$('.store'), s3 - 0.1);
  s.$$('.lk').forEach((l, k) => { fade(l, s3 + 0.6 + k * 0.1); flow(l, s3 + 0.6, s.t1, 30); });
  s.$$('.bucket').forEach((b, k) => pop(b, word('arch', 's3', 'bucket') + k * 0.12));
  s.$$('.bucket .ico').forEach((b, k) => tl.fromTo(b, { rotation: -60, scale: 0 }, { rotation: 0, scale: 1, duration: 0.5, ease: 'back.out(2)' }, word('arch', 's3', 'bucket') + 0.5 + k * 0.12));
})();
