// Episode 4, first half: the sting and why, the three tools, and how a
// community runs offline. Stylized; the commands are the handbook's
// (doc/local-deployment.md, "Without internet").

// ---- intro ----
(() => {
  const s = scene('intro', `
    <div class="sting"><div class="logo">${logoSvg(130, 'logo-ep4')}</div>
      <div class="series">Operating a <em>SmallWorlds</em> cluster</div>
      <div class="sub">A series for operators</div></div>
    ${episodeTiles(600)}
    <div class="kicker">Without internet</div>
    <div class="headline">Kept at home, <em>even offline</em></div>
    <div class="card home"><h4>${ico('home')}One network at home</h4>
      <div class="devs"><div class="dev node">${ico('server')}the node</div><div class="dev">${ico('laptop')}laptop</div><div class="dev">${ico('phone')}phones</div></div>
      <div class="apps4">${[['photo', 'photos'], ['folder', 'files'], ['video', 'calls']].map(([i, t]) => `<span class="chip">${ico(i)}${t}</span>`).join('')}</div></div>
    <div class="net">${ico('globe')}internet<span class="x">✕</span></div>
    <div class="again"><span class="chip">${ico('sync')}set up again, without it</span></div>`);
  seriesIntro(s, 4, { four: s.t0 + 0.9, words: [], this: cue('intro', 'this').start + 0.4 });
  const wy = cue('intro', 'why').start;
  hide([s.$('.sting'), s.$('.eps')], wy - 0.4);
  fade(s.$('.kicker'), wy); rise(s.$('.headline'), wy + 0.1);
  rise(s.$('.home'), word('intro', 'why', 'network') - 0.5);
  s.$$('.dev').forEach((d, k) => pop(d, word('intro', 'why', 'network') + k * 0.15));
  s.$$('.apps4 .chip').forEach((c, k) => pop(c, word('intro', 'why', 'photos') + k * 0.3));
  fade(s.$('.net'), word('intro', 'why', 'internet') - 0.3);
  tl.set(s.$('.net .x'), { autoAlpha: 0 }, s.t0);
  tl.fromTo(s.$('.net .x'), { autoAlpha: 0, scale: 1.6 }, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)', immediateRender: false }, word('intro', 'why', 'gone') - 0.1);
  tl.to(s.$('.net'), { autoAlpha: 0.5, duration: 0.4 }, word('intro', 'why', 'gone') + 0.4);
  pop(s.$('.again .chip'), word('intro', 'why', 'set everything') - 0.1);
})();

// ---- three tools ----
(() => {
  const usb = (cls, label, sub, colour, left, top) => `<div class="usb ${cls}" style="left:${left}px;top:${top}px"><div class="plug"></div><div class="body" style="background:${colour}">${label}<small>${sub}</small></div></div>`;
  const s = scene('tools', `
    <div class="kicker">Three tools</div>
    <div class="headline">Made online, <em>used offline</em></div>
    <div class="sidelbl on" style="left:120px;color:var(--cyan)">${ico('globe', 'vertical-align:-3px')} while online</div>
    <div class="sidelbl off" style="left:1290px;color:var(--sun)">${ico('wifioff', 'vertical-align:-3px')} after</div>
    <div class="split"></div>
    <div class="card tool t1" style="left:120px"><h4>${ico('box')}Offline Bundle</h4><div class="sub">every file any install downloads</div>
      <div class="chs">${[['git', 'the base'], ['server', 'K3s, Argo CD'], ['layers', 'every Helm chart'], ['box', 'every image'], ['folder', "Nextcloud's apps"], ['photo', "Gallery's models"]]
        .map(([i, t]) => `<span class="chip">${ico(i)}${t}</span>`).join('')}</div>
      <div class="gb">≈ <i class="n" style="font-style:normal">11</i> GB<small>all applications</small></div></div>
    <div class="card tool t2" style="left:680px;width:520px"><h4>${ico('db')}Data export</h4><div class="sub">from the running cluster</div>
      <div class="chs">${[['key', 'accounts'], ['folder', 'files'], ['photo', 'photos'], ['mail', 'mail']].map(([i, t]) => `<span class="chip">${ico(i)}${t}</span>`).join('')}</div>
      <div class="ln" style="margin-top:28px">${ico('clock')}taken in a quiet period</div>
      <div class="ln">${ico('lock')}secrets encrypted</div></div>
    <div class="card tool t3" style="left:1290px;width:510px"><h4>${ico('tool')}Offline install</h4><div class="sub">on the machine, with no internet</div>
      <div class="ln" style="margin-top:28px">${ico('check')}reads both sticks</div>
      <div class="ln">${ico('check')}checks every file</div>
      <div class="ln">${ico('check')}installs, then restores</div></div>
    <div class="cmd4 c1" style="left:120px;width:1080px"><span class="p">$</span> ./admin-tools/make-offline-stick.sh /run/media/ops/STICK --ref &lt;verified commit&gt;<br><span class="p">$</span> ./admin-tools/make-data-stick.sh /run/media/ops/DATA --kubeconfig riverchoir.yaml</div>
    <div class="cmd4 c3" style="left:1290px;width:510px"><span class="p">$</span> sudo bash STICK/install-smallworlds<br><span class="p">$</span> sudo bash DATA/restore-smallworlds</div>
    ${usb('u1', 'STICK', 'software, 16 GB+', 'var(--sun)', 350, 850)}
    ${usb('u2', 'DATA', 'encrypted', 'var(--cyan)', 860, 850)}`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const th = cue('tools', 'three').start;
  [1, 2, 3].forEach((k) => tl.set(s.$(`.t${k}`), { autoAlpha: 0 }, s.t0));
  const two = word('tools', 'three', 'Two run');
  fade(s.$('.on'), two); fade(s.$('.split'), two);
  fade(s.$('.off'), word('tools', 'three', 'one after'));
  // Outlines first, the contents as each tool is named.
  s.$$('.tool > :not(h4)').forEach((e) => tl.set(e, { autoAlpha: 0 }, s.t0));
  rise(s.$('.t1'), two - 0.1); rise(s.$('.t2'), two + 0.3); rise(s.$('.t3'), word('tools', 'three', 'one after') - 0.1);
  const bu = cue('tools', 'bundle').start;
  tl.to(s.$('.t1'), { borderColor: 'rgba(255,211,78,.8)', duration: 0.4 }, bu);
  fade(s.$('.t1 .sub'), word('tools', 'bundle', 'every file'));
  tl.to(s.$('.t1 .chs'), { autoAlpha: 1, duration: 0.01 }, bu + 0.6);
  s.$$('.t1 .chip').forEach((c, k) => pop(c, word('tools', 'bundle', 'every file') + k * 0.25));
  fade(s.$('.t1 .gb'), word('tools', 'bundle', 'eleven') - 0.3);
  count(s.$('.t1 .gb .n'), 11, word('tools', 'bundle', 'eleven') - 0.3, 0.9);
  const ex = cue('tools', 'export').start;
  tl.to(s.$('.t1'), { borderColor: 'rgba(255,255,255,.14)', duration: 0.4 }, ex);
  tl.to(s.$('.t2'), { borderColor: 'rgba(19,213,245,.8)', duration: 0.4 }, ex);
  fade(s.$('.t2 .sub'), word('tools', 'export', 'running'));
  tl.to(s.$('.t2 .chs'), { autoAlpha: 1, duration: 0.01 }, ex + 0.5);
  s.$$('.t2 .chip').forEach((c, k) => pop(c, word('tools', 'export', 'accounts') + k * 0.4));
  fade(s.$$('.t2 .ln'), word('tools', 'export', 'mail') + 0.2, { stagger: 0.3 });
  // Both onto sticks, which the offline install reads.
  const st = cue('tools', 'sticks').start;
  tl.to(s.$('.t2'), { borderColor: 'rgba(255,255,255,.14)', duration: 0.4 }, st);
  fade(s.$('.c1'), st - 0.1);
  pop(s.$('.u1'), word('tools', 'sticks', 'sticks') - 0.3);
  pop(s.$('.u2'), word('tools', 'sticks', 'sticks') - 0.1);
  const rd = word('tools', 'sticks', 'reads');
  tl.to(s.$('.u1'), { x: 1290 - 350, y: -10, duration: 0.9, ease: 'power2.inOut' }, rd - 0.4);
  tl.to(s.$('.u2'), { x: 1550 - 860, y: -10, duration: 0.9, ease: 'power2.inOut' }, rd - 0.2);
  tl.to(s.$('.t3'), { borderColor: 'rgba(41,223,197,.8)', duration: 0.4 }, rd);
  fade([s.$('.t3 .sub'), ...s.$$('.t3 .ln')], rd, { stagger: 0.2 });
  fade(s.$('.c3'), rd + 0.4);
})();

// ---- how it works offline ----
(() => {
  const s = scene('how', `
    <div class="kicker">Offline</div>
    <div class="headline">Argo CD, <em>as everywhere</em></div>
    <div class="srow r0" style="top:300px">${ico('layers')}Helm charts, beside the manifests</div>
    <div class="srow r1" style="top:396px">${ico('git')}One small pod serves the configuration</div>
    <div class="srow r2" style="top:492px">${ico('box')}One archive per image</div>
    <div class="card box4 argo" style="left:780px;top:300px;width:380px"><h4>${ico('sync')}Argo CD</h4><small>renders and syncs exactly as online</small></div>
    <div class="card box4 node" style="left:1260px;top:300px;width:540px;height:400px"><h4>${ico('server')}The node</h4>
      <div class="ln l0">${ico('check', 'color:var(--ok)')}every Application Synced and Healthy</div>
      <div class="ln l1">${ico('box', 'color:var(--cyan)')}images imported into the runtime, pinned: never cleaned away</div>
      <div class="ln l2">${ico('shield', 'color:var(--sun)')}its own certificate authority</div>
      <div class="ln l3">${ico('globe', 'color:var(--teal)')}answers for its names on the local network</div></div>
    <svg class="abs" style="left:0;top:0" width="1920" height="1080">
      <path class="ar a0" d="M684 338 C 730 338, 730 370, 774 370" fill="none" stroke="rgba(41,223,197,.8)" stroke-width="4" stroke-dasharray="10 8"/>
      <path class="ar a1" d="M684 434 C 730 434, 730 400, 774 400" fill="none" stroke="rgba(41,223,197,.8)" stroke-width="4" stroke-dasharray="10 8"/>
      <path class="ar a3" d="M1164 380 L 1254 380" fill="none" stroke="rgba(41,223,197,.8)" stroke-width="4" stroke-dasharray="10 8"/>
      <path class="ar a2" d="M684 530 C 1000 530, 1000 640, 1254 640" fill="none" stroke="rgba(19,213,245,.8)" stroke-width="4" stroke-dasharray="10 8"/>
    </svg>
    <div class="nope n1" style="left:120px;top:620px">${ico('box')}<s>a registry</s></div>
    <div class="nope n2" style="left:420px;top:620px">${ico('git')}<s>a Git server</s></div>
    <div class="card cert"><span class="ok"><b>✓</b>*.riverchoir.example</span><span class="no"><b>✕</b>any other name</span><span class="mute" style="font:500 20px/1.3 var(--sans)">a root that may vouch<br>only for the community's domain</span></div>
    <div class="card cert dns" style="top:860px">${ico('phone', 'font-size:40px;color:var(--teal)')}<span class="ok" style="color:#d9e6fb">photos.riverchoir.example → 192.168.1.20</span><span class="mute" style="font:500 20px/1.3 var(--sans)">the node answers on port 53,<br>everything else goes on as before</span></div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const sm = cue('how', 'same').start;
  rise(s.$('.argo'), sm);
  rise(s.$('.node'), word('how', 'same', 'exactly'));
  s.$$('.node .ln').forEach((l) => tl.set(l, { autoAlpha: 0 }, s.t0));
  fade(s.$('.node .l0'), word('how', 'same', 'everywhere'));
  fade(s.$('.a3'), word('how', 'same', 'everywhere')); flow(s.$('.a3'), word('how', 'same', 'everywhere'), s.t1, 30);
  const only = word('how', 'same', 'Only');
  tl.to(s.$('.argo'), { borderColor: 'rgba(41,223,197,.8)', duration: 0.4 }, only);
  const ns = cue('how', 'noserver').start;
  pop(s.$('.n1'), word('how', 'noserver', 'registry') - 0.2);
  pop(s.$('.n2'), word('how', 'noserver', 'Git') - 0.2);
  const ch = cue('how', 'charts').start;
  tl.to([s.$('.n1'), s.$('.n2')], { autoAlpha: 0.35, duration: 0.5 }, ch + 0.4);
  slide(s.$('.r0'), ch - 0.1, -60);
  fade(s.$('.a0'), ch + 0.4); flow(s.$('.a0'), ch + 0.4, s.t1, 30);
  slide(s.$('.r1'), word('how', 'charts', 'small pod') - 0.2, -60);
  fade(s.$('.a1'), word('how', 'charts', 'small pod') + 0.3); flow(s.$('.a1'), word('how', 'charts', 'small pod') + 0.3, s.t1, 30);
  const im = cue('how', 'images').start;
  hide([s.$('.n1'), s.$('.n2')], im - 0.3);
  slide(s.$('.r2'), im - 0.1, -60);
  fade(s.$('.a2'), word('how', 'images', 'imported')); flow(s.$('.a2'), word('how', 'images', 'imported'), s.t1, 30);
  fade(s.$('.node .l1'), word('how', 'images', 'pinned') - 0.3);
  const ca = cue('how', 'ca').start;
  fade(s.$('.node .l2'), word('how', 'ca', 'authority') - 0.3);
  rise(s.$('.cert'), word('how', 'ca', 'only vouch') - 0.4);
  const dn = cue('how', 'dns').start;
  fade(s.$('.node .l3'), word('how', 'dns', 'answers') - 0.3);
  rise(s.$('.dns'), word('how', 'dns', 'phones') - 0.2);
})();
