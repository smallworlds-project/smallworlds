// Episode 3, first half: the sting, the merge queue and Ring 0. Stylized,
// except the verdicts, which are the public Ring 0 board's (capture/ring0_board.sh).

// ---- intro ----
(() => {
  const s = scene('intro', `
    <div class="sting"><div class="logo">${logoSvg(130, 'logo-ep3')}</div>
      <div class="series">Operating a <em>SmallWorlds</em> cluster</div>
      <div class="sub">A series for operators</div></div>
    ${episodeTiles(600)}`);
  seriesIntro(s, 3, { four: s.t0 + 0.9, words: [], this: cue('intro', 'this').start + 0.4 });
})();

// ---- the queue ----
(() => {
  // Real pull requests from the Ring 0 board; the last one is a major.
  const prs = [['215', 'stalwart → 1.2.2'], ['216', 'kube-prometheus-stack → 94.3.0'], ['211', 'homepage → 2.9.1'],
    ['212', 'garage chart → 1.1.0'], ['85', 'collabora → 26']];
  const top = (k) => 300 + k * 86, slot = (k) => 350 + k * 80;
  const s = scene('queue', `
    <div class="kicker">The queue</div>
    <div class="headline">New versions, <em>one at a time</em></div>
    <div class="card bot"><h4>${ico('tool')}Renovate</h4><small>watches every image and chart the platform uses</small></div>
    <div class="card qbox"><h4>${ico('list')}Merge queue</h4><div class="lbl" style="margin-top:10px">minor updates and patches</div></div>
    <div class="mainline"><span class="lbl">main</span>${[0, 1, 2, 3].map((k) => `<i style="left:${40 + k * 150}px"></i>`).join('')}</div>
    ${prs.map(([n, t], k) => `<div class="pr p${k}" style="top:${top(k)}px">${ico('git')}<span class="n">#${n}</span>${t}${k === 4 ? '<span class="maj">major</span>' : ''}</div>`).join('')}
    <div class="later" style="left:640px;top:${top(4) + 80}px">majors wait: more about them later</div>
    <div class="chip one" style="position:absolute;left:330px;top:900px">${ico('check', 'color:var(--ok)')}one update, one verdict</div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const rn = cue('queue', 'renovate').start;
  slide(s.$('.bot'), word('queue', 'renovate', 'Renovate') - 0.4, -60);
  fade(s.$('.mainline'), rn);
  s.$$('.pr').forEach((p, k) => slide(p, word('queue', 'renovate', 'pull request') - 0.2 + k * 0.22, -40));
  // Minor updates and patches move into the queue; the major stays out.
  const q = cue('queue', 'queue').start;
  rise(s.$('.qbox'), q - 0.2);
  [0, 1, 2, 3].forEach((k) => tl.to(s.$(`.p${k}`), { x: 620, y: slot(k) - top(k), duration: 0.8, ease: 'power2.inOut' }, word('queue', 'queue', 'join') + k * 0.15));
  tl.to(s.$('.p4'), { autoAlpha: 0.4, duration: 0.5 }, word('queue', 'queue', 'join') + 0.6);
  fade(s.$('.later'), word('queue', 'queue', 'join') + 0.8);
  // Merged one at a time: the head of the queue goes onto main, the rest move up.
  const one = word('queue', 'queue', 'one at a time');
  tl.to(s.$('.p0'), { x: 1160 - 640, y: 827 - top(0), duration: 1.0, ease: 'power2.inOut' }, one - 0.3);
  [1, 2, 3].forEach((k) => tl.to(s.$(`.p${k}`), { y: slot(k - 1) - top(k), duration: 0.6, ease: 'power2.inOut' }, one + 0.5 + k * 0.08));
  pop(s.$('.one'), word('queue', 'queue', 'verdict') - 0.2);
})();

// ---- Ring 0 ----
(() => {
  const apps = ['folder', 'photo', 'video', 'pencil', 'git', 'mail', 'doc', 'home', 'people', 'key', 'chart', 'db'];
  const rows = [['db', 'Back up the databases it may change'], ['sync', 'Sync everything'], ['clock', 'Let the node settle'],
    ['globe', 'Test every address, from inside'], ['key', 'End-to-end tests, with real sign-ins'], ['box', 'Check the example data'],
    ['bell', 'Five quiet minutes, no critical alert']];
  const s = scene('ring0', `
    <div class="kicker">Ring 0</div>
    <div class="headline">Every update, <em>tried first</em></div>
    <div class="card canary"><h4>${ico('server')}Ring 0 · the canary cluster</h4>
      <div class="sub">follows main</div>
      <div class="grid">${apps.map((i) => `<span>${ico(i)}</span>`).join('')}</div>
      <div class="data">${['photos', 'files', 'calendars', 'repositories', 'members'].map((d) => `<span class="chip">${ico('box')}${d}</span>`).join('')}</div>
    </div>
    <div class="pr incoming">${ico('git')}<span class="n">#215</span>stalwart → 1.2.2</div>
    <div class="card checks"><h4>${ico('list')}Then it verifies</h4><div class="sub">the Canary Follower, on every commit</div>
      ${rows.map(([i, t], k) => `<div class="row r${k}"><span class="tk">${ico('check')}</span>${ico(i)}${t}</div>`).join('')}</div>
    <div class="status st-ok" style="top:330px"><span class="dot" style="background:var(--ok)">${ico('check', 'stroke-width:3')}</span><div>verified<small>ring0/verified · success</small></div></div>
    <div class="status st-bad" style="top:480px"><span class="dot" style="background:var(--coral)">✕</span><div>rejected<small>ring0/verified · failure</small></div></div>
    <div class="flowcard f-rej" style="left:120px;top:320px">${ico('git', 'color:var(--coral)')}<div>A rejected update</div></div>
    <div class="arrow a1" style="left:560px;top:358px;width:170px"></div>
    <div class="flowcard f-rev" style="left:760px;top:320px">${ico('undo', 'color:var(--ok)')}<div>Reverted at once<small>main is as it was before</small></div></div>
    <div class="flowcard f-db" style="left:120px;top:580px">${ico('db', 'color:var(--sun)')}<div>It touched a database</div></div>
    <div class="arrow a2" style="left:600px;top:618px;width:130px"></div>
    <div class="flowcard f-back" style="left:760px;top:580px">${ico('history', 'color:var(--sun)')}<div>The way back: the backup</div></div>
    <div class="arrow a3" style="left:1250px;top:618px;width:110px"></div>
    <div class="flowcard f-inc" style="left:1390px;top:580px">${ico('bell', 'color:var(--coral)')}<div>An incident</div></div>
    <div class="bigstat"><b>about <i class="n" style="font-style:normal">40</i></b><span>updates a day can pass this way</span></div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const ca = cue('ring0', 'canary').start;
  rise(s.$('.canary'), word('ring0', 'canary', 'canary') - 0.4);
  s.$$('.canary .grid span').forEach((e, k) => pop(e, word('ring0', 'canary', 'every application') + k * 0.06));
  s.$$('.canary .data .chip').forEach((e, k) => pop(e, word('ring0', 'canary', 'example data') + k * 0.1));
  // The follower merges one update, then verifies it.
  const mg = cue('ring0', 'merge').start;
  slide(s.$('.incoming'), mg - 0.2, -60);
  tl.to(s.$('.incoming'), { y: -70, x: 260, scale: 0.9, duration: 0.8, ease: 'power2.inOut' }, word('ring0', 'merge', 'merges'));
  tl.to(s.$('.incoming'), { autoAlpha: 0, duration: 0.4 }, word('ring0', 'merge', 'verifies'));
  tl.to(s.$('.canary'), { boxShadow: '0 0 0 2px rgba(41,223,197,.9), 0 0 60px rgba(41,223,197,.35)', duration: 0.4 }, word('ring0', 'merge', 'merges') + 0.6);
  rise(s.$('.checks'), word('ring0', 'merge', 'verifies') - 0.2);
  s.$$('.checks .row').forEach((r) => tl.set(r, { autoAlpha: 0.3 }, s.t0));
  const at = [word('ring0', 'steps1', 'backs'), word('ring0', 'steps1', 'syncs'), word('ring0', 'steps1', 'settle'), word('ring0', 'steps1', 'tests every'),
    word('ring0', 'steps2', 'end-to-end'), word('ring0', 'steps2', 'checks'), word('ring0', 'steps2', 'five')];
  s.$$('.checks .row').forEach((r, k) => {
    tl.to(r, { autoAlpha: 1, duration: 0.3 }, at[k] - 0.1);
    tl.fromTo(r.querySelector('.tk'), { scale: 0 }, { scale: 1, duration: 0.4, ease: 'back.out(2.5)' }, at[k] + 0.2);
  });

  // The verdict: a status on the commit, as the Ring 0 board shows it.
  const vd = cue('ring0', 'verdict').start;
  hide([s.$('.canary'), s.$('.checks')], vd - 0.4);
  const W = shotWin(s, { left: 120, top: 270, width: 1120, height: 720, url: 'Ring 0 Board · public, read-only', dir: 'shots' });
  const B = 'ring0-0-board';
  tl.set(W.el, { autoAlpha: 0 }, s.t0);
  tl.fromTo(W.el, { autoAlpha: 0, y: 50 }, { autoAlpha: 1, y: 0, duration: 0.7 }, vd - 0.2);
  W.show(B, vd - 0.2, W.join(W.box(B, '#commits li', 0), W.box(B, '#commits li', 2)), 0.01);
  W.mark(B, W.box(B, '#commits li', 0), word('ring0', 'verdict', 'verified') - 0.2, null);
  slide(s.$('.st-ok'), word('ring0', 'verdict', 'verified') - 0.2, 60);
  slide(s.$('.st-bad'), word('ring0', 'verdict', 'rejected') - 0.2, 60);

  // Rejected: reverted, unless a database was touched.
  const rv = cue('ring0', 'revert').start;
  hide([W.el, s.$('.st-ok'), s.$('.st-bad')], rv - 0.4);
  slide(s.$('.f-rej'), rv - 0.1, -60);
  tl.fromTo(s.$('.a1'), { scaleX: 0 }, { scaleX: 1, duration: 0.5 }, word('ring0', 'revert', 'reverted') - 0.2);
  slide(s.$('.f-rev'), word('ring0', 'revert', 'reverted'), -40);
  slide(s.$('.f-db'), word('ring0', 'revert', 'unless') - 0.1, -60);
  tl.fromTo(s.$('.a2'), { scaleX: 0 }, { scaleX: 1, duration: 0.5 }, word('ring0', 'revert', 'way back') - 0.3);
  slide(s.$('.f-back'), word('ring0', 'revert', 'way back') - 0.1, -40);
  tl.fromTo(s.$('.a3'), { scaleX: 0 }, { scaleX: 1, duration: 0.5 }, word('ring0', 'revert', 'incident') - 0.5);
  pop(s.$('.f-inc'), word('ring0', 'revert', 'incident') - 0.2);

  const fo = cue('ring0', 'forty').start;
  hide(s.$$('.flowcard, .arrow'), fo - 0.4);
  rise(s.$('.bigstat'), fo - 0.1);
  count(s.$('.bigstat .n'), 40, fo + 0.2, 1.4);
})();
