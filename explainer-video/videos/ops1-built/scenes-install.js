// Episode 1, second half: the two repositories, installing (the real setup
// wizard, captured by capture/wizard.sh), and the three steps after.

// ---- two repositories ----
(() => {
  const s = scene('repos', `
    <div class="kicker">Written down</div>
    <div class="headline">Two repositories, <em>one truth</em></div>
    <div class="card repo base" style="left:120px;width:760px">
      <h4>${ico('globe')}smallworlds <span class="chip" style="margin-left:auto;font-size:18px">public</span></h4>
      <div class="sub">the base · the same for every community</div>
      <div class="lines"><div>${ico('folder')}apps/ <span class="mute">one Application each</span></div><div>${ico('folder')}tenants/nextcloud/</div>
        <div>${ico('folder')}tenants/immich/</div><div>${ico('folder')}tenants/keycloak/ <span class="mute">…</span></div></div>
      <div class="tags">${['v2.0.0', 'v2.0.1', 'v2.1.0'].map((t) => `<span class="chip tg">${ico('tag')}${t}</span>`).join('')}</div>
    </div>
    <div class="card repo over" style="left:1040px;width:760px">
      <h4>${ico('lock')}riverchoir-config <span class="chip" style="margin-left:auto;font-size:18px">private</span></h4>
      <div class="sub">your overlay</div>
      <div class="codeline">smallworlds/…?ref=<b>v2.1.0</b></div>
      <div class="lines"><div>${ico('globe')}domain: riverchoir.example</div><div>${ico('box')}apps: files, photos, git, mail</div>
        <div>${ico('rules')}settings: alerts, updates, storage</div></div>
      <div class="commits"><i></i><u></u><i></i><u></u><i class="c3"></i><u class="u4"></u><i class="c4"></i></div>
    </div>
    <svg class="abs names" style="left:880px;top:420px;overflow:visible" width="160" height="60">
      <path d="M160 30 L14 30" fill="none" stroke="#ffd34e" stroke-width="5" stroke-linecap="round" pathLength="1" stroke-dasharray="1"/>
      <path d="M28 16 L12 30 L28 44" fill="none" stroke="#ffd34e" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    <div class="card box2 secret" style="left:120px;width:460px">${ico('key')}<div>Passwords and keys<small>created on the node, never in Git</small></div></div>
    <div class="card box2 cluster" style="left:660px;width:420px">${ico('server')}<div>Your cluster<small>identical to the commit</small></div></div>
    <div class="card box2 argo" style="left:1180px;width:400px">${ico('sync')}<div>Argo CD<small>watches one commit</small></div></div>
    <div class="pin p1" style="left:1600px;top:808px">@ 4f2a9c1</div>
    <div class="pin p2" style="left:1600px;top:808px">@ 9b1e07d</div>
    <svg class="abs flows" style="left:0;top:0;overflow:visible" width="1920" height="1080">
      <path class="f1" d="M1180 835 L1090 835" fill="none" stroke="#29dfc5" stroke-width="5" stroke-dasharray="12 10"/>
      <path class="f2" d="M580 835 L650 835" fill="none" stroke="#29dfc5" stroke-width="5" stroke-dasharray="12 10"/>
      <path class="f3" d="M1700 800 C 1700 740, 1700 730, 1700 692" fill="none" stroke="#ffd34e" stroke-width="5" stroke-dasharray="12 10"/>
    </svg>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  slide(s.$('.base'), cue('repos', 'base').start - 0.1, -80);
  s.$$('.base .lines > div').forEach((d, k) => fade(d, cue('repos', 'base').start + 0.5 + k * 0.2));
  s.$$('.tg').forEach((t, k) => pop(t, word('repos', 'base', 'same') + k * 0.15));
  const ov = cue('repos', 'overlay').start;
  slide(s.$('.over'), ov - 0.1, 80);
  fade(s.$('.names'), word('repos', 'overlay', 'names'));
  draw(s.$('.names path'), word('repos', 'overlay', 'names'), 0.6);
  tl.to(s.$('.tg:last-child'), { borderColor: C.sun, backgroundColor: 'rgba(255,211,78,.2)', duration: 0.3 }, word('repos', 'overlay', 'version'));
  tl.fromTo(s.$('.codeline b'), { backgroundColor: 'rgba(255,211,78,0)' }, { backgroundColor: 'rgba(255,211,78,.35)', duration: 0.3, yoyo: true, repeat: 1 }, word('repos', 'overlay', 'version'));
  s.$$('.over .lines > div').forEach((d, k) => fade(d, word('repos', 'overlay', ['domain', 'apps', 'settings'][k]) - 0.1));
  const sec = cue('repos', 'secrets').start;
  rise(s.$('.secret'), sec);
  rise(s.$('.cluster'), word('repos', 'secrets', 'node') - 0.2);
  fade(s.$('.f2'), word('repos', 'secrets', 'node')); flow(s.$('.f2'), word('repos', 'secrets', 'node'), s.t1, 40);
  const argo = cue('repos', 'argo').start;
  rise(s.$('.argo'), argo);
  pop(s.$('.p1'), word('repos', 'argo', 'commit'));
  fade(s.$('.f3'), word('repos', 'argo', 'commit')); flow(s.$('.f3'), word('repos', 'argo', 'commit'), s.t1, 40);
  fade(s.$('.f1'), word('repos', 'argo', 'identical')); flow(s.$('.f1'), word('repos', 'argo', 'identical'), s.t1, 40);
  tl.to(s.$('.cluster'), { borderColor: C.teal, boxShadow: '0 0 50px rgba(41,223,197,.35)', duration: 0.5 }, word('repos', 'argo', 'identical'));
  // Every change is a commit: a new one appears, and the pin moves to it.
  const ch = word('repos', 'commit', 'commit');
  [s.$('.u4'), s.$('.c4')].forEach((e) => tl.fromTo(e, { autoAlpha: 0, scale: 0 }, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, ch));
  tl.set(s.$('.u4'), { autoAlpha: 0 }, s.t0); tl.set(s.$('.c4'), { autoAlpha: 0 }, s.t0);
  tl.to(s.$('.c4'), { backgroundColor: C.sun, borderColor: C.sun, duration: 0.3 }, ch + 0.3);
  const pull = word('repos', 'commit', 'pull');
  hide(s.$('.p1'), pull - 0.3); pop(s.$('.p2'), pull - 0.1);
  tl.fromTo(s.$('.cluster'), { scale: 1 }, { scale: 1.05, duration: 0.25, yoyo: true, repeat: 1, immediateRender: false }, pull + 0.4);
})();

// ---- installing ----
(() => {
  const qs = ['Community', 'Machine', 'Settings', 'Apps', 'Review'];
  const s = scene('install', `
    <div class="kicker">Installing</div>
    <div class="headline">One command, <em>five questions</em></div>
    <div class="card term"><div><span class="p">$</span> <span class="cmd"></span></div><div class="o">Opening the setup page in your browser…</div></div>
    <div class="side sq"><div class="qlist">${qs.map((q, k) => `<div class="q q${k}"><span>${k + 1}</span>${q}</div>`).join('')}</div></div>
    <div class="side ss"><div class="card route">
      <h4>${ico('code')}Two scripts</h4>
      <div class="rl"><div class="r">${ico('git')}<div><code>prepare-community-repo.sh</code><br>writes and pushes your overlay</div></div>
        <div class="r">${ico('server')}<div><code>smallworlds-init.sh</code><br>builds the node and installs the cluster</div></div>
        <div class="r">${ico('check')}runs without a screen, too</div></div></div></div>
    <div class="side sh"><div class="card route">
      <h4>${ico('cloud')}On Hetzner</h4>
      <div class="rl">${['Creates the server', 'Finds a location with capacity', 'Reserves a fixed address', 'DNS records for your apps only'].map((t) => `<div class="r">${ico('check')}${t}</div>`).join('')}</div></div></div>
    <div class="side sv"><div class="card route">
      <h4>${ico('home')}Anywhere else, over SSH</h4>
      <div class="rl">${['A server you rent from any provider', 'A machine at home', 'A firewall on the machine, when it faces the internet'].map((t) => `<div class="r">${ico('check')}${t}</div>`).join('')}</div></div></div>
    <div class="side sm"><div class="card route">
      <h4>${ico('globe')}DNS by hand</h4>
      <div class="rl"><div class="r">One record, kept by you:</div><div class="r"><code>*.riverchoir.example → your server</code></div></div></div></div>
    <div class="pins">
      <div class="file fk">${ico('box')}<div>K3s <small>v1.36.5</small></div></div>
      <div class="file fa">${ico('box')}<div>Argo CD <small>v3.5.4</small></div></div>
      <div class="file fx">${ico('box')}<div>K3s <small>changed upstream</small></div></div>
      <div class="gate">${ico('finger')}<div>SHA-256<br>checked<br>on the node</div></div>
      <div class="card nodebox">
        <h4>${ico('server')}Your node</h4>
        <div class="rl" style="margin-top:26px;display:flex;flex-direction:column;gap:14px;font:600 26px/1.2 var(--sans)">
          <div class="in1">${ico('check', 'color:#3ee08f;vertical-align:-4px;margin-right:10px')}K3s v1.36.5</div>
          <div class="in2">${ico('check', 'color:#3ee08f;vertical-align:-4px;margin-right:10px')}Argo CD v3.5.4</div>
        </div>
        <div style="margin-top:30px;font:500 21px/1.35 var(--sans);color:var(--mute)">the same on every path:<br>Hetzner, rented server, home, offline</div>
      </div>
      <div class="verdict vx" style="background:var(--coral);left:836px;top:772px">${ico('lock')}</div>
    </div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const W = shotWin(s, { left: 840, top: 270, width: 960, height: 700, url: '127.0.0.1 · Set up your community cloud', dir: 'shots' });
  tl.set(W.el, { autoAlpha: 0 }, 0);
  const one = cue('install', 'one').start;
  rise(s.$('.term'), one - 0.1);
  type(s.$('.cmd'), './smallworlds-setup', one + 0.3, 1.0);
  fade(s.$('.term .o'), one + 1.6);

  // The wizard: the five panels, then two of its checks.
  const wz = cue('install', 'wizard').start;
  tl.fromTo(W.el, { autoAlpha: 0, y: 70 }, { autoAlpha: 1, y: 0, duration: 0.8 }, wz);
  const panelTop = (n) => { const p = W.box(n, '.panel:not([hidden])'); return [p[0], 90, p[2], 430]; };
  const panels = ['wizard-1-community', 'wizard-2-hetzner', 'wizard-3-repository', 'wizard-4-apps', 'wizard-5-plan'];
  W.show(panels[0], wz, panelTop(panels[0]), 0.01);
  const five = word('install', 'wizard', 'five');
  fade(s.$('.sq'), wz + 0.6);
  panels.forEach((p, k) => {
    const at = five - 1.6 + k * 0.45;
    if (k) W.show(p, at, panelTop(p), 0.3);
    tl.to(s.$(`.q${k}`), { borderColor: C.teal, backgroundColor: 'rgba(41,223,197,.16)', duration: 0.25 }, at);
    tl.to(s.$(`.q${k} span`), { backgroundColor: C.teal, color: '#052032', duration: 0.25 }, at);
  });
  const chk = word('install', 'wizard', 'checks');
  const H = 'wizard-2-hetzner', G = 'wizard-3-repository';
  // The three kinds of machine (the panel's later choices are about storage).
  const machines = (n) => W.join(W.box(n, '[data-panel="where"] .choice', 0), W.box(n, '[data-panel="where"] .choice', 2));
  W.show(H, chk, W.box(H, '#check-hetzner'), 0.35);
  W.mark(H, W.box(H, '#check-hetzner'), chk + 0.4, cue('install', 'scripts').start);
  const real = word('install', 'wizard', 'real');
  W.show(G, real, W.join(W.box(G, '#check-git'), [329, 600, 622, 60]), 0.35);
  W.mark(G, W.box(G, '#check-git'), real + 0.4, cue('install', 'scripts').start);
  hide(s.$('.sq'), cue('install', 'scripts').start - 0.3);

  // Two scripts: the plan page names the exact commands.
  const sc = cue('install', 'scripts').start;
  const P = 'wizard-5-plan';
  W.show(P, sc, W.box(P, '.commands'), 0.35);
  W.mark(P, W.box(P, '.commands'), sc + 0.5, cue('install', 'hetzner').start);
  fade(s.$('.ss'), sc);
  s.$$('.ss .r').forEach((r, k) => fade(r, sc + 0.4 + k * 0.5));
  hide(s.$('.ss'), cue('install', 'hetzner').start - 0.3);

  // On Hetzner: the machine choice, the capacity check, the addresses.
  const hz = cue('install', 'hetzner').start;
  W.show(H, hz, machines(H), 0.35);
  W.mark(H, W.box(H, '[data-panel="where"] .choice', 0), hz + 0.4, word('install', 'hetzner', 'capacity') - 0.6);
  fade(s.$('.sh'), hz);
  ['creates', 'capacity', 'fixed', 'DNS'].forEach((w, k) => {
    const at = word('install', 'hetzner', w) - 0.2;
    tl.fromTo(s.$$('.sh .r')[k], { autoAlpha: 0.25 }, { autoAlpha: 1, duration: 0.3 }, at);
    tl.set(s.$$('.sh .r')[k], { autoAlpha: 0.25 }, hz);
  });
  const cap = word('install', 'hetzner', 'capacity');
  W.move(H, W.box(H, '#check-hetzner'), cap - 0.5, 0.8);
  W.mark(H, W.box(H, '#check-hetzner'), cap + 0.3, null);
  const dns = word('install', 'hetzner', 'DNS');
  W.show(P, dns - 0.2, W.box(P, '.hostname', 'all'), 0.35);
  W.mark(P, W.box(P, '.hostname', 'all'), dns + 0.3, null);
  hide(s.$('.sh'), cue('install', 'ssh').start - 0.3);

  // Anywhere else, over SSH.
  const sh = cue('install', 'ssh').start;
  const V = 'wizard-2b-vps', L = 'wizard-2c-home';
  W.show(V, sh, machines(V), 0.35);
  W.mark(V, W.box(V, '[data-panel="where"] .choice', 1), sh + 0.5, cue('install', 'manual').start);
  fade(s.$('.sv'), sh);
  s.$$('.sv .r').forEach((r, k) => fade(r, word('install', 'ssh', ['rented', 'home', 'firewall'][k]) - 0.2));
  const home = word('install', 'ssh', 'home');
  W.show(L, home - 0.1, machines(L), 0.35);
  W.mark(L, W.box(L, '[data-panel="where"] .choice', 2), home + 0.3, null);
  const fw = word('install', 'ssh', 'firewall');
  W.show(V, fw - 0.3, W.box(V, '[data-panel="where"] .choice', 1), 0.35);
  hide(s.$('.sv'), cue('install', 'manual').start - 0.3);

  // DNS by hand: one wildcard record.
  const mn = cue('install', 'manual').start;
  W.move(V, W.box(V, '#local-dns-field'), mn - 0.2, 0.9);
  W.mark(V, W.box(V, '#local-dns-field'), mn + 0.8, null);
  fade(s.$('.sm'), mn);

  // The pinned bootstrap: checked on the node.
  const pn = cue('install', 'pins').start;
  hide(W.el, pn - 0.4); hide(s.$('.sm'), pn - 0.4); hide(s.$('.term'), pn - 0.4);
  const fk = s.$('.fk'), fa = s.$('.fa'), fx = s.$('.fx');
  tl.set([fk, fa, fx], { left: 120 }, s.t0);
  tl.set(fk, { top: 400 }, s.t0); tl.set(fa, { top: 520 }, s.t0); tl.set(fx, { top: 760 }, s.t0);
  fade(s.$('.gate'), pn); fade(s.$('.nodebox'), pn + 0.2);
  tl.set([s.$('.in1'), s.$('.in2')], { autoAlpha: 0 }, s.t0);
  slide(fk, pn + 0.3, -80); slide(fa, pn + 0.5, -80);
  const same = word('install', 'pins', 'same');
  tl.to(fk, { left: 900, duration: 1.0, ease: 'power2.inOut' }, same);
  tl.to(fk, { autoAlpha: 0, duration: 0.3 }, same + 1.0);
  fade(s.$('.in1'), same + 1.1);
  tl.to(fa, { left: 900, duration: 1.0, ease: 'power2.inOut' }, same + 0.6);
  tl.to(fa, { autoAlpha: 0, duration: 0.3 }, same + 1.6);
  fade(s.$('.in2'), same + 1.7);
  tl.to(s.$('.gate'), { boxShadow: '0 0 60px rgba(41,223,197,.5)', duration: 0.4, yoyo: true, repeat: 3 }, word('install', 'pins', 'fingerprint'));
  const ch = word('install', 'pins', 'changed');
  slide(fx, ch - 0.6, -80);
  tl.to(fx, { left: 640, duration: 0.8, ease: 'power2.in' }, ch);
  tl.to(fx, { left: 540, borderColor: C.coral, duration: 0.5, ease: 'back.out(2)' }, ch + 0.8);
  pop(s.$('.vx'), ch + 0.9);
  tl.set(s.$('.vx'), { autoAlpha: 0 }, s.t0);
})();

// ---- after the install ----
(() => {
  const s = scene('after', `
    <div class="kicker">After the install</div>
    <div class="headline">Three steps, <em>in this order</em></div>
    <div class="card stepc s1" style="top:290px"><div class="num">1</div><div><b>Join the private network</b><small>the node and your own computer</small></div>
      <div class="art" style="font-size:54px;color:var(--teal)">${ico('laptop')}${ico('net')}${ico('server')}</div></div>
    <div class="card stepc s2" style="top:500px"><div class="num">2</div><div><b>Close the public ports</b><small>from then on: only through that network</small></div>
      <div class="art"><span class="port p22">${ico('lock')}22 SSH</span><span class="port p6443">${ico('lock')}6443 K8s</span></div></div>
    <div class="card stepc s3" style="top:710px"><div class="num">3</div><div><b>Invite your members</b><small>episode 2</small></div>
      <div class="art">${qrSvg(110, 9)}</div></div>
    ${nextCard(2)}`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const D = 'wizard-7-done';
  const W = shotWin(s, { left: 120, top: 280, width: 720, height: 700, url: '127.0.0.1 · Your cloud is up', dir: 'shots' });
  const t3 = cue('after', 'three').start;
  tl.fromTo(W.el, { autoAlpha: 0, y: 60 }, { autoAlpha: 1, y: 0, duration: 0.7 }, s.t0 + 0.3);
  W.show(D, s.t0 + 0.3, [296, 112, 688, 620], 0.01);
  W.move(D, W.box(D, '#credentials'), t3 + 1.2, 1.6);
  W.mark(D, W.box(D, '#credentials'), t3 + 2.6, null);
  slide(s.$('.s1'), cue('after', 'join').start - 0.1, 80);
  tl.fromTo(s.$$('.s1 .art .ico'), { autoAlpha: 0, y: 20 }, { autoAlpha: 1, y: 0, stagger: 0.25, duration: 0.4 }, cue('after', 'join').start + 0.4);
  const cl = cue('after', 'close').start;
  slide(s.$('.s2'), cl - 0.1, 80);
  s.$$('.port').forEach((p, k) => {
    tl.to(p, { borderColor: C.ok, color: '#c8f7dc', duration: 0.4 }, word('after', 'close', 'ports') + 0.2 + k * 0.3);
    tl.fromTo(p.querySelector('.ico'), { rotation: -25, scale: 1.4 }, { rotation: 0, scale: 1, duration: 0.4, ease: 'back.out(2)' }, word('after', 'close', 'ports') + 0.2 + k * 0.3);
  });
  slide(s.$('.s3'), cue('after', 'invite').start - 0.1, 80);
  const nx = cue('after', 'next').start;
  tl.to([W.el, ...s.$$('.stepc')], { autoAlpha: 0.15, duration: 0.5 }, nx - 0.2);
  pop(s.$('.nextcard'), nx);
})();
