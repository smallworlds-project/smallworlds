// Scene 1 "problem" and scene 2 "idea".
(() => {
  // ---------- 1. The problem ----------
  const s = scene('problem', `
    <div class="kicker">Why</div>
    <div class="headline">Who owns your<br><em style="color:var(--coral)">digital life</em>?</div>
    <svg class="abs" width="1920" height="1080" style="left:0;top:0">
      <g fill="none" stroke-linecap="round" stroke-width="9" stroke-dasharray="0 30">
        <path class="stream" stroke="#13d5f5" d="M540 462 C 800 462 900 560 1150 600"/>
        <path class="stream" stroke="#ffd34e" d="M540 624 C 800 624 900 650 1150 660"/>
        <path class="stream" stroke="#9a62f5" d="M540 786 C 800 786 900 740 1150 720"/>
        <path class="detour" stroke="#ff9d90" d="M330 838 C 520 420, 1060 230, 1330 330 C 1120 330, 900 520, 830 838"/>
      </g>
    </svg>
    <div class="card item abs" style="left:140px;top:400px;color:var(--cyan)">${ico('photo')}<div style="color:var(--text)">Photos<small>Memories</small></div></div>
    <div class="card item abs" style="left:140px;top:562px;color:var(--sun)">${ico('folder')}<div style="color:var(--text)">Files<small>Documents</small></div></div>
    <div class="card item abs" style="left:140px;top:724px;color:var(--violet)">${ico('chat')}<div style="color:var(--text)">Conversations<small>Messages</small></div></div>
    <div class="abs city" style="left:1120px;top:300px;width:680px;height:620px">
      <div class="tower" style="left:0;width:190px;height:400px"></div>
      <div class="tower" style="left:215px;width:250px;height:600px"></div>
      <div class="tower" style="left:490px;width:190px;height:470px"></div>
      <div class="abs redglow" style="left:-60px;right:-60px;bottom:-40px;height:320px;background:radial-gradient(ellipse at 50% 100%, rgba(255,101,84,.55), transparent 68%)"></div>
      <div class="abs chip citylab" style="left:195px;top:-74px;width:290px;justify-content:center;border-color:rgba(255,101,84,.6);color:#ffc1b9">A few corporations</div>
    </div>
    <div class="agb abs" style="left:1245px;top:520px">
      <h4>Terms of service</h4><p style="width:100%"></p><p style="width:92%"></p><p class="chg" style="width:97%"></p><p class="chg" style="width:70%"></p><p style="width:86%"></p>
      <div class="stamp" style="right:-46px;top:96px">Changed overnight</div>
    </div>
    <div class="abs person p-you" style="left:250px;top:850px"><div class="face" style="background:var(--cyan)">${ico('user')}</div><span>You</span></div>
    <div class="abs person p-gran" style="left:750px;top:850px"><div class="face" style="background:var(--sun)">${ico('heart')}</div><span>Grandma</span></div>`);
  rise(s.$('.headline'), cue('problem', 'slogan').start - 0.3);
  fade(s.$('.kicker'), 0.15);
  tl.fromTo(s.$$('.tower'), { yPercent: 100 }, { yPercent: 0, duration: 1.1, stagger: 0.12, ease: 'power4.out' }, 0.3);
  s.$$('.item').forEach((it, k) => slide(it, word('problem', 'ours', ['photos', 'files', 'conversations'][k]) - 0.3, -60));
  const cs = cue('problem', 'servers').start;
  fade(s.$$('.stream'), cs + 0.4, { stagger: 0.15 });
  flow(s.$$('.stream'), cs + 0.4, s.t1, 110);
  fade(s.$('.redglow'), cs + 1.2, { duration: 1.6 });
  pop(s.$('.citylab'), word('problem', 'servers', 'corporations') - 0.4);
  tl.to(s.$$('.item'), { opacity: 0.55, x: 26, duration: 1.2, stagger: 0.1, ease: 'power1.inOut' }, cs + 2.4);
  const ct = cue('problem', 'terms').start;
  tl.fromTo(s.$('.agb'), { autoAlpha: 0, y: 60, rotation: 4 }, { autoAlpha: 1, y: 0, rotation: -2.5, duration: 0.7, ease: 'back.out(1.4)' }, ct - 0.1);
  const ov = word('problem', 'terms', 'overnight');
  tl.to(s.$$('.agb .chg'), { backgroundColor: '#ff6554', duration: 0.3, stagger: 0.12 }, ov - 0.5);
  tl.fromTo(s.$('.stamp'), { autoAlpha: 0, scale: 2.4, rotation: -4 }, { autoAlpha: 1, scale: 1, rotation: -11, duration: 0.32, ease: 'power4.in' }, ov);
  tl.fromTo(s.$('.agb'), { x: 0 }, { x: 7, duration: 0.05, yoyo: true, repeat: 5, ease: 'none', immediateRender: false }, ov + 0.32);
  // The people closest to us: a message from you to grandma detours through the towers.
  const cc = cue('problem', 'closest').start;
  tl.to(s.$$('.item'), { autoAlpha: 0.18, duration: 0.6 }, cc - 0.2);
  tl.to(s.$('.agb'), { autoAlpha: 0.3, duration: 0.6 }, cc - 0.2);
  pop(s.$('.p-you'), cc + 0.1); pop(s.$('.p-gran'), word('problem', 'closest', 'closest') - 0.2);
  fade(s.$('.detour'), word('problem', 'closest', 'passes'));
  flow(s.$('.detour'), word('problem', 'closest', 'passes'), s.t1, 130);
  tl.fromTo(s.$$('.tower')[1], { boxShadow: '0 0 0 rgba(255,101,84,0)' }, { boxShadow: '0 0 60px rgba(255,101,84,.6)', duration: 0.6, yoyo: true, repeat: 1 }, word('problem', 'closest', 'hands') - 0.3);

  // ---------- 2. The idea ----------
  const apps = [['photo', '#ff6554'], ['folder', '#13d5f5'], ['video', '#3ee08f'], ['pencil', '#9a62f5'], ['mail', '#29dfc5'], ['calendar', '#ffd34e']];
  const i = scene('idea', `
    <div class="abs logo-wrap" style="left:150px;top:190px;width:700px;height:700px">${logoSvg(700, 'logo1')}
      <div class="wlabel" style="left:44px;top:42px;background:var(--coral)">Family</div>
      <div class="wlabel" style="left:600px;top:176px;background:var(--sun)">Club</div>
      <div class="wlabel" style="left:100px;top:634px;background:var(--violet);color:#fff">Neighbourhood</div>
    </div>
    <div class="abs" style="left:900px;top:236px;width:920px">
      <div class="wordmark">Small<b>Worlds</b></div>
      <div class="tagline" style="margin-top:30px">Every community<br>in <em>control</em> of its digital world.</div>
      <div style="display:flex;gap:16px;margin-top:44px">
        <div class="chip ch1" style="font-size:26px;padding:13px 22px;color:var(--teal);border-color:rgba(41,223,197,.6)">${ico('code')} Open source</div>
        <div class="chip ch2" style="font-size:26px;padding:13px 22px;color:var(--sun);border-color:rgba(255,211,78,.6)">${ico('check')} No ads</div>
        <div class="chip ch3" style="font-size:26px;padding:13px 22px;color:#cdbcf7;border-color:rgba(154,98,245,.7)">${ico('heart')} Your own terms</div>
      </div>
      <div class="ownrow" style="display:flex;align-items:center;gap:14px;margin-top:46px">
        ${apps.map(([n, c]) => `<div class="oapp" style="width:72px;height:72px;border-radius:20px;background:${c};color:#071d3b;display:grid;place-items:center;font-size:38px">${ico(n)}</div>`).join('')}
        <svg class="ownarrow" width="70" height="30" viewBox="0 0 70 30" fill="none" stroke="#93a8c9" stroke-width="3" stroke-linecap="round"><path d="M6 15h52M48 6l10 9-10 9"/></svg>
        <div class="card ownsrv" style="position:relative;display:flex;align-items:center;gap:14px;padding:16px 22px;border-radius:20px;font:700 26px/1.1 var(--display)"><span style="font-size:40px;color:var(--teal);display:grid">${ico('server')}</span>Your server</div>
      </div>
    </div>`);
  const L = i.$('#logo1');
  tl.fromTo(L.querySelector('.core'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.9, ease: 'back.out(1.8)' }, i.t0 + 0.15);
  fade(L.querySelector('.halo'), i.t0 + 0.2, { duration: 1 });
  tl.fromTo(L.querySelector('.halo'), { scale: 0.9, transformOrigin: '50% 50%' }, { scale: 1.25, duration: 2.2, yoyo: true, repeat: 3, ease: 'sine.inOut' }, i.t0 + 0.2);
  draw(L.querySelector('.orbit'), i.t0 + 0.35, 1.5);
  tl.fromTo(L.querySelectorAll('.w'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.6, stagger: 0.22, ease: 'back.out(2.4)' }, i.t0 + 0.75);
  tl.fromTo(i.$('.logo-wrap'), { rotation: -8 }, { rotation: 3, duration: i.t1 - i.t0, ease: 'sine.inOut' }, i.t0);
  tl.fromTo(i.$$('.wlabel'), { rotation: 8 }, { rotation: -3, duration: i.t1 - i.t0, ease: 'sine.inOut' }, i.t0);
  slide(i.$('.wordmark'), cue('idea', 'hands').start - 0.1, 70, { duration: 0.9 });
  rise(i.$('.tagline'), cue('idea', 'every').start - 0.1);
  const labs = i.$$('.wlabel'), ws = L.querySelectorAll('.w');
  ['family', 'club', 'neighbourhood'].forEach((w, k) => {
    const at = word('idea', 'every', w) - 0.1;
    pop(labs[k], at, { duration: 0.5 });
    tl.fromTo(ws[k], { scale: 1 }, { scale: 1.35, duration: 0.25, yoyo: true, repeat: 1, ease: 'power2.out', immediateRender: false, transformOrigin: '50% 50%' }, at);
  });
  ['.ch1', '.ch2', '.ch3'].forEach((c, k) => pop(i.$(c), sent('idea', 'open', k) - 0.05));
  const ca = cue('idea', 'apps');
  pop(i.$$('.oapp'), ca.start, { stagger: 0.09, duration: 0.45 });
  fade(i.$('.ownarrow'), word('idea', 'apps', 'server') - 0.5);
  pop(i.$('.ownsrv'), word('idea', 'apps', 'server') - 0.2);
  tl.fromTo(i.$('.ownsrv'), { boxShadow: '0 0 0 0 rgba(41,223,197,.7)' }, { boxShadow: '0 0 0 26px rgba(41,223,197,0)', duration: 0.9, immediateRender: false }, word('idea', 'apps', 'belongs'));
})();
