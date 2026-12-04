// Episode 3, second half: the steward, the Update Desk (captured by
// capture/update_desk.sh) and day to day (the Operator Board, captured by
// capture/operator_board.sh), then the pointer to episode 4.

// ---- the steward ----
(() => {
  const s = scene('steward', `
    <div class="kicker">The steward</div>
    <div class="headline">When Ring 0 <em>cannot move on</em></div>
    <div class="flowcard r0" style="left:120px;top:300px">${ico('server', 'color:#ffb648')}<div>Ring 0<small class="amber">cannot move on by itself</small></div></div>
    <div class="flowcard inc" style="left:120px;top:460px">${ico('doc', 'color:var(--coral)')}<div>An incident<small>with its evidence</small></div></div>
    <div class="arrow a1" style="left:510px;top:505px;width:170px"></div>
    <div class="card stw"><h4>${ico('spark')}The steward</h4><small>an AI agent that runs in a GitHub workflow</small>
      <div class="r r1">${ico('check', 'color:var(--ok)')}may look at Ring 0</div>
      <div class="r r2">${ico('eyeoff', 'color:var(--coral)')}never at its secrets</div>
      <div class="r r3">${ico('git', 'color:var(--cyan)')}fixes forward, by pull request</div></div>
    <div class="flowcard pull" style="left:1330px;top:300px">${ico('git', 'color:var(--violet)')}<div>Pull request<small>labelled steward</small></div></div>
    <div class="flowcard own" style="left:1330px;top:470px">${ico('lock', 'color:var(--sun)')}<div>Tests and canary<small>a change waits for the owner</small></div></div>
    <div class="tries"><i>1</i><i>2</i><i>3</i><span class="arrow a2" style="position:relative;display:inline-block;width:90px;margin:0 12px"></span>
      <span class="who" style="display:inline-flex;align-items:center;gap:12px">${ico('user', 'font-size:40px;color:var(--teal)')}a person takes over</span></div>
    <div class="pr pmaj" style="left:700px;top:790px">${ico('git')}<span class="n">#85</span>collabora → 26<span class="maj">major</span></div>
    <div class="later idle" style="left:1250px;top:812px">one at a time, while the queue is idle</div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const st = cue('steward', 'stuck').start;
  slide(s.$('.r0'), st, -60);
  slide(s.$('.inc'), word('steward', 'stuck', 'incident') - 0.3, -60);
  tl.fromTo(s.$('.a1'), { scaleX: 0 }, { scaleX: 1, duration: 0.5 }, word('steward', 'stuck', 'steward') - 0.4);
  rise(s.$('.stw'), word('steward', 'stuck', 'steward') - 0.2);
  s.$$('.stw .r').forEach((r) => tl.set(r, { autoAlpha: 0 }, s.t0));
  fade(s.$('.stw .r1'), word('steward', 'what', 'look'));
  fade(s.$('.stw .r2'), word('steward', 'what', 'secrets') - 0.2);
  fade(s.$('.stw .r3'), word('steward', 'what', 'fixes'));
  slide(s.$('.pull'), word('steward', 'what', 'pull requests') - 0.2, 60);
  slide(s.$('.own'), word('steward', 'judge', 'tests') - 0.3, 60);
  tl.fromTo(s.$('.own'), { borderColor: 'rgba(255,255,255,.14)' }, { borderColor: 'rgba(255,211,78,.9)', duration: 0.4, immediateRender: false }, word('steward', 'judge', 'owner'));
  const th = cue('steward', 'three').start;
  fade(s.$('.tries'), th - 0.2);
  s.$$('.tries i').forEach((i, k) => pop(i, th + 0.1 + k * 0.35));
  tl.fromTo(s.$('.tries .a2'), { scaleX: 0 }, { scaleX: 1, duration: 0.4 }, word('steward', 'three', 'hands') - 0.2);
  pop(s.$('.tries .who'), word('steward', 'three', 'person') - 0.3);
  slide(s.$('.pmaj'), cue('steward', 'majors').start, -60);
  fade(s.$('.idle'), word('steward', 'majors', 'one at a time'));

  // All of it on the public Ring 0 board.
  const bd = cue('steward', 'board').start;
  hide(s.$$('.flowcard, .arrow, .stw, .tries, .pr, .later'), bd - 0.4);
  const W = shotWin(s, { left: 400, top: 270, width: 1120, height: 720, url: 'Ring 0 Board · public, read-only', dir: 'shots' });
  const B = 'ring0-0-board';
  tl.set(W.el, { autoAlpha: 0 }, s.t0);
  tl.fromTo(W.el, { autoAlpha: 0, y: 50 }, { autoAlpha: 1, y: 0, duration: 0.7 }, bd - 0.2);
  W.show(B, bd - 0.2, W.join(W.box(B, 'header'), W.box(B, '#banner')), 0.01);
  W.move(B, W.join(W.box(B, '#h-apps'), W.box(B, '#cards-apps')), bd + 0.9, 2.4);
})();

// ---- Ring 2: the Update Desk ----
(() => {
  const steps = [['Commit to your overlay', 'commits'], ['Push', 'pushes'], ["Move the cluster's pin", 'pin'], ['Follow the rollout', 'healthy']];
  const s = scene('desk', `
    <div class="kicker">Ring 2</div>
    <div class="headline">Your cluster, <em>your timing</em></div>
    <div class="ring rg0" style="left:160px;top:300px;border-color:rgba(41,223,197,.7)"><div><b>Ring 0</b><small>verifies<br>every update</small></div></div>
    <div class="arrow ra" style="left:540px;top:478px;width:290px"></div>
    <div class="gate" style="left:842px;top:443px">${ico('lock')}</div>
    <div class="ring rg2" style="left:1400px;top:300px;border-color:rgba(255,211,78,.7)"><div><b>Ring 2</b><small>your cluster</small></div></div>
    <div class="term3 cmd" style="left:120px;top:800px">${ico('laptop', 'color:var(--teal);vertical-align:-4px;margin-right:14px')}<span class="p">$</span> ./smallworlds-update --overlay riverchoir-config --kubeconfig riverchoir.yaml</div>
    <div class="card keeps steps4"><h4>One button at a time</h4>
      ${steps.map(([t], k) => `<div class="r b${k}"><span class="tk" style="width:34px;height:34px;border-radius:50%;display:grid;place-items:center;background:var(--ok);flex:none">${ico('check', 'color:#052032;font-size:22px;stroke-width:3')}</span>${t}</div>`).join('')}</div>
    <div class="card keeps state"><h4>Read, never remembered</h4>
      <div class="r">${ico('git')}your overlay checkout</div>
      <div class="r">${ico('server')}your cluster</div>
      <div class="none">The Desk keeps no state of its own.</div></div>
    <div class="flowcard rel" style="left:120px;top:400px">${ico('check', 'color:var(--ok)')}<div>main, verified on Ring 0</div></div>
    <div class="track"><div class="fill"></div><span class="h" style="left:0">0 h</span><span class="h" style="right:0">72 h</span></div>
    <div class="tagcard">${ico('tag')}v2.1.0</div>
    <div class="card policy"><h4>${ico('clock')}Your Follow Policy</h4><small>decides when your cluster is offered the release</small></div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const r2 = cue('desk', 'ring2').start;
  pop(s.$('.rg0'), r2 - 0.2);
  pop(s.$('.rg2'), word('desk', 'ring2', 'Ring Two') - 0.2);
  tl.fromTo(s.$('.ra'), { scaleX: 0 }, { scaleX: 1, duration: 0.6 }, word('desk', 'ring2', 'none'));
  pop(s.$('.gate'), word('desk', 'ring2', 'reaches') + 0.2);
  const lo = cue('desk', 'local').start;
  rise(s.$('.cmd'), lo);

  // The real Desk: what it shows, then one button after the other.
  const sh = cue('desk', 'shows').start;
  hide(s.$$('.ring, .ra, .gate, .cmd'), sh - 0.5);
  const W = shotWin(s, { left: 120, top: 270, width: 1080, height: 740, url: 'localhost · Update Desk', dir: 'shots' });
  tl.set(W.el, { autoAlpha: 0 }, s.t0);
  tl.fromTo(W.el, { autoAlpha: 0, y: 50 }, { autoAlpha: 1, y: 0, duration: 0.7 }, sh - 0.4);
  const D0 = 'desk-0-path', D1 = 'desk-1-plan';
  W.show(D0, sh - 0.4, W.join(W.box(D0, '#summary'), W.box(D0, '#units')), 0.01);
  W.move(D0, W.join(W.box(D0, '.batch-head', 0), W.box(D0, '.batch-head', 1)), word('desk', 'shows', 'verified') - 0.2, 1.0);
  W.mark(D0, W.box(D0, 'details.step', 0), word('desk', 'shows', 'manual') - 0.3, null);
  W.show(D1, word('desk', 'shows', 'needs') - 0.1, W.box(D1, '.box', 0), 0.4);
  W.mark(D1, W.box(D1, '.box', 0), word('desk', 'shows', 'needs') + 0.4, null);

  const bt = cue('desk', 'buttons').start;
  const shots = ['desk-2-written', 'desk-3-committed', 'desk-4-pushed', 'desk-5-following'];
  const when = [bt - 0.2, ...steps.slice(0, 3).map(([, w]) => word('desk', 'buttons', w))];
  shots.forEach((n, k) => {
    W.show(n, when[k], W.box(n, '#progress-section'), 0.3);
    if (W.box(n, '#progress-section') && window.SHOTS[n].spots['[data-act]'] && k < 3)
      W.mark(n, W.box(n, '[data-act]', 0), when[k] + 0.4, null);
  });
  const D6 = 'desk-6-done', ok = word('desk', 'buttons', 'healthy') - 0.3;
  W.show(D6, ok, W.join(W.box(D6, '#stages'), W.box(D6, '.box', 0)), 0.3);
  W.mark(D6, W.box(D6, '.box', 0), ok + 0.4, null);
  rise(s.$('.steps4'), bt);
  s.$$('.steps4 .r').forEach((r, k) => {
    tl.set(r, { autoAlpha: 0.35 }, s.t0);
    const at = k === 3 ? ok : when[k + 1];
    tl.to(r, { autoAlpha: 1, duration: 0.3 }, at);
    tl.fromTo(r.querySelector('.tk'), { scale: 0 }, { scale: 1, duration: 0.4, ease: 'back.out(2.5)' }, at + 0.1);
  });

  // No state of its own.
  const sa = cue('desk', 'state').start;
  hide(s.$('.steps4'), sa - 0.3);
  rise(s.$('.state'), sa);
  fade(s.$('.state .none'), sa + 0.2);
  s.$$('.state .r').forEach((r, k) => fade(r, word('desk', 'state', 'read from') + k * 0.5));

  // Or releases: 72 hours verified, then a tag, offered by the Follow Policy.
  const rl = cue('desk', 'releases').start;
  hide([W.el, s.$('.state')], rl - 0.4);
  slide(s.$('.rel'), rl, -60);
  fade(s.$('.track'), rl + 0.3);
  tl.fromTo(s.$('.track .fill'), { scaleX: 0 }, { scaleX: 1, duration: 2.2, ease: 'none' }, word('desk', 'releases', 'seventy-two') - 0.4);
  pop(s.$('.tagcard'), word('desk', 'releases', 'Ring Zero') - 0.2);
  rise(s.$('.policy'), word('desk', 'releases', 'Follow Policy') - 0.3);
})();

// ---- day to day ----
(() => {
  const chapters = ['Architecture', 'Installation', 'Local deployment', 'GitOps', 'Networking', 'Hardening', 'Keycloak',
    'Member invitations', 'Storage and backup', 'Pod archive', 'Alerting', 'Updates and releases', 'Operations', 'Development'];
  const s = scene('day2', `
    <div class="kicker">Day to day</div>
    <div class="headline">One page, <em>and your phone</em></div>
    <div class="phonebox"><div class="clock">07:42</div><div class="date">Saturday</div>
      <div class="notif"><div class="nfrom"><i></i>ntfy · now</div><b>CNPGBackupStale · forgejo</b><p>No recent base backup for CNPG cluster in forgejo</p></div></div>
    <div class="card beat">${ico('heart')}<div><b>A heartbeat, every five minutes</b><small class="miss">to a service outside: a missed beat, and it tells you</small></div>
      <svg width="420" height="70" style="margin-left:auto"><path class="ecg" d="M0 35 H120 L140 10 L160 60 L180 35 H300 L320 10 L340 60 L360 35 H420" fill="none" stroke="var(--coral)" stroke-width="4" stroke-dasharray="14 8"/></svg></div>
    <div class="card handbook"><h4>${ico('doc')}The technical handbook</h4><div class="sub">doc/ · fourteen chapters, the platform as built</div>
      <div class="chs">${chapters.map((c) => `<span class="chip">${c}</span>`).join('')}</div></div>
    ${nextCard(4)}`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const bd = cue('day2', 'board').start;
  const W = shotWin(s, { left: 120, top: 270, width: 1240, height: 580, url: 'ops.riverchoir.example · Operator Board', dir: 'shots' });
  const G = 'ops-0-green', R = 'ops-1-red';
  tl.set(W.el, { autoAlpha: 0 }, s.t0);
  tl.fromTo(W.el, { autoAlpha: 0, y: 50 }, { autoAlpha: 1, y: 0, duration: 0.7 }, bd - 0.2);
  W.show(G, bd - 0.2, W.join(W.box(G, 'header'), W.box(G, '.tile', 2)), 0.01);
  W.mark(G, W.box(G, '#banner'), word('day2', 'board', 'well') - 0.3, null);
  const red = word('day2', 'board', 'red');
  W.show(R, red - 0.2, W.join(W.box(R, '#banner'), W.box(R, '.tile', 0)), 0.4);
  W.mark(R, W.box(R, '#reasons li', 0), word('day2', 'board', 'real alert') - 0.2, null);

  const al = cue('day2', 'alerts').start;
  rise(s.$('.phonebox'), al - 0.3);
  tl.fromTo(s.$('.notif'), { autoAlpha: 0, y: -60 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'back.out(1.6)' }, word('day2', 'alerts', 'push'));
  const hb = word('day2', 'alerts', 'heartbeat');
  rise(s.$('.beat'), hb - 0.4);
  flow(s.$('.ecg'), hb, s.t1, 60);
  tl.set(s.$('.miss'), { autoAlpha: 0 }, s.t0);
  fade(s.$('.miss'), word('day2', 'alerts', 'silent') - 0.4);

  const hk = cue('day2', 'handbook').start;
  hide([W.el, s.$('.phonebox'), s.$('.beat')], hk - 0.4);
  rise(s.$('.handbook'), hk - 0.1);
  s.$$('.handbook .chip').forEach((c, k) => fade(c, hk + 0.3 + k * 0.05));
  const nx = cue('day2', 'next').start;
  hide(s.$('.handbook'), nx - 0.4);
  pop(s.$('.nextcard'), nx - 0.2);
})();
