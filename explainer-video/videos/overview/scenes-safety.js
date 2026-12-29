// Scene 7 "safety": three protections on the left, then three doors on the right:
// the operator's (private network), the members' (Member Network), the guests'.
(() => {
  const dbs = [['photo', '#ff6554'], ['folder', '#13d5f5'], ['mail', '#29dfc5'], ['code', '#ffd34e'], ['key', '#cdbcf7']];
  const s = scene('safety', `
    <div class="kicker">Safe and private</div>
    <div class="headline">Safe by design, <em>private by choice</em></div>

    <div class="card prot p1" style="top:290px;height:200px"><div class="big" style="background:rgba(41,223,197,.16);color:var(--teal)">${ico('finger')}</div>
      <div><h4>Passkeys only</h4><p>no passwords to steal</p><span class="pw">password: ••••••••<span class="strike"></span></span></div></div>
    <div class="card prot p2" style="top:510px;height:200px"><div class="big" style="background:rgba(19,213,245,.16);color:var(--cyan)">${ico('db')}</div>
      <div><h4>A database per app</h4><p>backed up every day, by itself</p><div class="dbrow">${dbs.map(([n, c]) => `<i style="background:${c}">${ico(n)}</i>`).join('')}</div></div></div>
    <div class="card prot p3" style="top:730px;height:200px"><div class="big" style="background:rgba(255,211,78,.16);color:var(--sun)">${ico('cloud')}</div>
      <div><h4>A second copy</h4><p>in another place, if your operator<br>sets one up</p></div></div>

    <svg class="abs" width="1920" height="1080" style="left:0;top:0"><g fill="none" stroke-linecap="round">
      <path class="ln l-net" stroke="#ff6554" stroke-width="6" stroke-dasharray="4 14" d="M1090 390 H1200"/>
      <path class="ln l-op" stroke="#29dfc5" stroke-width="10" stroke-dasharray="0 26" d="M1090 390 H1290"/>
      <path class="ln l-mem" stroke="#13d5f5" stroke-width="10" stroke-dasharray="0 26" d="M1090 590 H1290"/>
      <path class="ln l-gst" stroke="#ffd34e" stroke-width="10" stroke-dasharray="0 26" d="M1090 790 H1290"/>
    </g></svg>

    <div class="lane ln-op" style="top:320px">
      <div class="who w-net" style="color:var(--coral)">${ico('globe')}<div style="color:var(--text)">The internet<small>cannot see the admin side</small></div></div>
      <div class="who w-op" style="color:var(--teal)">${ico('laptop')}<div style="color:var(--text)">Operator's laptop<small>through a private network</small></div></div>
      <div class="abs eyeoff" style="left:440px;top:42px;font-size:56px;color:var(--coral);display:grid">${ico('eyeoff')}</div>
      <div class="door" style="border-color:var(--teal);color:var(--teal)">${ico('lock')}<span class="st" style="background:var(--teal)">${ico('check')}</span></div>
      <div class="what">Admin side<small>settings, updates, monitoring</small></div>
      <div class="dname" style="color:var(--teal)">Operator</div>
    </div>
    <div class="lane ln-mem" style="top:520px">
      <div class="who w-mem" style="color:var(--cyan)">${ico('phone')}<div style="color:var(--text)">Members' devices<small>Tailscale app + passkey</small></div></div>
      <div class="toggle tg" style="left:290px;top:-40px"><span class="sw"><b></b></span>Member network</div>
      <div class="door" style="border-color:var(--cyan);color:var(--cyan)">${ico('people')}<span class="st" style="background:var(--cyan)">${ico('check')}</span></div>
      <div class="what">Member apps<small>photos, files, calls, mail …</small></div>
      <div class="dname" style="color:var(--cyan)">Members</div>
    </div>
    <div class="lane ln-gst" style="top:720px">
      <div class="who w-gst" style="color:var(--sun)">${ico('user')}<div style="color:var(--text)">Guests<small>nothing to install</small></div></div>
      <div class="door" style="border-color:var(--sun);color:var(--sun)">${ico('link')}<span class="st" style="background:var(--sun)">${ico('check')}</span></div>
      <div class="what">Share links and calls<small>what members choose to share</small></div>
      <div class="dname" style="color:var(--sun)">Guests</div>
    </div>`);

  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const T = (p) => cue('safety', p).start;
  // ---- protections ----
  slide(s.$('.p1'), T('passkeys') - 0.1, -70);
  tl.fromTo(s.$('.p1 .big'), { boxShadow: '0 0 0 0 rgba(41,223,197,.7)' }, { boxShadow: '0 0 0 22px rgba(41,223,197,0)', duration: 0.8, immediateRender: false }, word('safety', 'passkeys', 'passkeys'));
  tl.fromTo(s.$('.strike'), { scaleX: 0 }, { scaleX: 1, duration: 0.35, ease: 'power2.out' }, word('safety', 'passkeys', 'no passwords'));
  slide(s.$('.p2'), T('backups') - 0.1, -70);
  pop(s.$$('.dbrow i'), word('safety', 'backups', 'own database') - 0.2, { stagger: 0.1, duration: 0.4 });
  tl.to(s.$$('.dbrow i'), { y: -8, duration: 0.2, yoyo: true, repeat: 1, stagger: 0.08 }, word('safety', 'backups', 'every day'));
  slide(s.$('.p3'), T('second') - 0.1, -70);
  // ---- doors ----
  gsap.set(s.$$('.lane > *'), { autoAlpha: 0 });
  gsap.set(s.$$('.ln'), { autoAlpha: 0 });
  gsap.set(s.$$('.st'), { scale: 0 });
  const th = T('hidden');
  tl.to(s.$$('.prot'), { autoAlpha: 0.45, duration: 0.5 }, th - 0.3);
  const lane = (cls, at) => { tl.to(s.$$(`${cls} .door, ${cls} .what`), { autoAlpha: 1, duration: 0.4, stagger: 0.12 }, at); tl.fromTo(s.$(`${cls} .door`), { scale: 0.7 }, { scale: 1, duration: 0.5, ease: 'back.out(2)' }, at); };
  lane('.ln-op', th - 0.1);
  slide(s.$('.w-net'), word('safety', 'hidden', 'internet') - 0.3, -40);
  tl.to(s.$('.l-net'), { autoAlpha: 1, duration: 0.3 }, word('safety', 'hidden', 'internet'));
  flow(s.$('.l-net'), word('safety', 'hidden', 'internet'), T('private') + 0.5, 40);
  pop(s.$('.eyeoff'), word('safety', 'hidden', 'cannot') + 0.1);
  const tp = T('private');
  tl.to([s.$('.w-net'), s.$('.l-net'), s.$('.eyeoff')], { autoAlpha: 0, duration: 0.35 }, word('safety', 'private', 'operator') - 0.4);
  slide(s.$('.w-op'), word('safety', 'private', 'operator') - 0.1, -40);
  tl.to(s.$('.l-op'), { autoAlpha: 1, duration: 0.3 }, word('safety', 'private', 'private network') - 0.2);
  flow(s.$('.l-op'), word('safety', 'private', 'private network') - 0.2, s.t1, 70);
  tl.to(s.$('.ln-op .st'), { scale: 1, duration: 0.35, ease: 'back.out(3)' }, word('safety', 'private', 'private network') + 0.5);
  // members
  const ts = T('switch');
  lane('.ln-mem', ts - 0.1);
  tl.to(s.$('.tg'), { autoAlpha: 1, duration: 0.3 }, word('safety', 'switch', 'one switch') - 0.2);
  tl.to(s.$('.tg .sw'), { backgroundColor: C.ok, duration: 0.25 }, word('safety', 'switch', 'one switch') + 0.5);
  tl.to(s.$('.tg .sw b'), { x: 26, duration: 0.25, ease: 'power2.out' }, word('safety', 'switch', 'one switch') + 0.5);
  tl.to(s.$('.tg'), { borderColor: C.ok, duration: 0.25 }, word('safety', 'switch', 'one switch') + 0.5);
  const tt = T('tailscale');
  slide(s.$('.w-mem'), tt - 0.1, -40);
  tl.to(s.$('.l-mem'), { autoAlpha: 1, duration: 0.3 }, word('safety', 'tailscale', 'Tailscale'));
  flow(s.$('.l-mem'), word('safety', 'tailscale', 'Tailscale'), s.t1, 70);
  tl.to(s.$('.ln-mem .st'), { scale: 1, duration: 0.35, ease: 'back.out(3)' }, word('safety', 'tailscale', 'passkey'));
  // guests
  const tg = T('guests');
  lane('.ln-gst', tg - 0.2);
  slide(s.$('.w-gst'), tg, -40);
  tl.to(s.$('.l-gst'), { autoAlpha: 1, duration: 0.3 }, word('safety', 'guests', 'share links'));
  flow(s.$('.l-gst'), word('safety', 'guests', 'share links'), s.t1, 70);
  tl.to(s.$('.ln-gst .st'), { scale: 1, duration: 0.35, ease: 'back.out(3)' }, word('safety', 'guests', 'join calls'));
  // three doors
  hide(s.$('.toggle'), T('doors') - 0.2); // it would cover the word "Operator"
  [['guests', '.ln-gst', 'rgba(255,211,78,.8)'], ['members', '.ln-mem', 'rgba(19,213,245,.8)'], ['operator', '.ln-op', 'rgba(41,223,197,.8)']].forEach(([w, l, col]) => {
    const at = word('safety', 'doors', w) - 0.15;
    tl.to(s.$(`${l} .dname`), { autoAlpha: 1, duration: 0.3 }, at);
    tl.fromTo(s.$(`${l} .door`), { boxShadow: '0 0 0 rgba(0,0,0,0)' }, { boxShadow: `0 0 60px ${col}`, duration: 0.35, yoyo: true, repeat: 1, immediateRender: false }, at);
  });
})();
