// Scene 4 "where": the guided setup, then the places a small world can live,
// ending with the two sticks for a home without internet.
(() => {
  const apps = ['Files', 'Photos', 'Calls', 'Whiteboard', 'Mail', 'Code'];
  const steps = ['Check every answer', 'Create your settings', 'Prepare the server', 'Install the platform', 'Start your apps'];
  const s = scene('where', `
    <div class="kicker">Where it runs</div>
    <div class="headline">One guided setup, <em>many places</em></div>

    <div class="stage1">
      <div class="win" style="left:120px;top:290px;width:800px;height:650px">
        <div class="bar"><i></i><i></i><i></i><span>127.0.0.1 · Set up your small world</span></div>
        <div class="form">
          <div class="wtabs">${['Domain', 'Email', 'Where', 'Token', 'Apps'].map((t, k) => `<span class="wt wt${k}">${k + 1} ${t}</span>`).join('')}</div>
          <label>Domain</label>
          <div class="field"><span class="dom"></span><span class="caret"></span></div>
          <label>Where</label>
          <div class="opts"><div class="opt o1">${ico('cloud')}Rented server</div><div class="opt o2">${ico('home')}At home</div></div>
          <label>Applications</label>
          <div class="apps">${apps.map((a) => `<span class="tick"><u>${ico('check')}</u>${a}</span>`).join('')}</div>
          <div class="btn">Install</div>
        </div>
      </div>
      <div class="card steps" style="left:1000px;top:290px;width:800px;height:340px">
        ${steps.map((t) => `<div class="step"><span class="dot">${ico('check')}</span>${t}</div>`).join('')}
        <div style="height:8px;border-radius:4px;background:rgba(255,255,255,.12);margin-top:14px;overflow:hidden"><div class="prog" style="height:100%;background:linear-gradient(90deg,var(--teal),var(--cyan));transform-origin:0 50%"></div></div>
      </div>
      <div class="card timer" style="left:1000px;top:670px;width:800px;height:270px">${ico('clock')}
        <div><b><span class="mins">0</span> min</b><small>about twenty minutes, start to finish</small>
          <div class="chip running" style="margin-top:16px;color:var(--ok);border-color:rgba(62,224,143,.6)">${ico('check')} Your world is running</div></div>
      </div>
    </div>

    <div class="stage2">
      <div class="card where-card wc1" style="left:120px">${ico('cloud')}<h4>A rented server</h4><p>from a cloud provider</p>
        <div class="provs">${['Hetzner', 'OVH', 'Contabo', '… and many others'].map((p, k) => `<span class="chip pv pv${k}">${p}</span>`).join('')}</div>
        <div class="price">${ico('tag')}<div>≈ €20 / month<small>for a server like that</small></div></div>
      </div>
      <div class="card where-card wc2" style="left:700px">${ico('home')}<h4>A computer at home</h4><p>on hardware you already have</p>
        <div class="abs pc" style="left:150px;top:300px;width:220px;height:280px;border-radius:24px;border:3px solid rgba(255,255,255,.25);background:linear-gradient(180deg,#1d3560,#10223f);display:grid;place-items:center">
          <div style="font-size:120px;color:var(--teal);display:grid">${ico('server')}</div>
          <div class="abs led" style="left:24px;bottom:24px;width:16px;height:16px;border-radius:50%;background:var(--ok);box-shadow:0 0 14px var(--ok)"></div></div>
      </div>
      <div class="card where-card wc3" style="left:1280px">${ico('wifioff')}<h4>Entirely on its own</h4><p>at home, without any internet</p>
        <div class="abs" style="left:262px;top:300px;font-size:170px;color:#cfe0fb;display:grid" >${ico('laptop')}</div>
        <div class="stick st1" style="left:34px;top:330px"><div class="body" style="background:var(--teal)">${ico('box')}Software</div><div class="plug"></div></div>
        <div class="stick st2" style="left:34px;top:420px"><div class="body" style="background:var(--sun)">${ico('db')}Your data</div><div class="plug"></div></div>
        <div class="stick st3" style="left:34px;top:530px"><div class="body" style="background:var(--violet);color:#fff">${ico('sync')}Next version</div><div class="plug"></div></div>
        <div class="abs offorb" style="left:380px;top:236px;width:96px;height:96px;border-radius:50%;background:radial-gradient(circle at 36% 30%, #8ff3ff, #13d5f5 55%, #0a8fc4);box-shadow:0 0 60px rgba(19,213,245,.6)"></div>
      </div>
    </div>`);

  rise(s.$('.headline'), s.t0 + 0.2); fade(s.$('.kicker'), s.t0 + 0.1);
  const T = (p) => cue('where', p).start;
  // ---- the guided setup ----
  const c = T('setup');
  tl.fromTo(s.$('.stage1 .win'), { autoAlpha: 0, y: 80, rotationX: 14, transformPerspective: 1600 }, { autoAlpha: 1, y: 0, rotationX: 0, duration: 0.9 }, c);
  s.$$('.wt').forEach((w, k) => tl.to(w, { color: '#052032', backgroundColor: C.teal, borderColor: C.teal, duration: 0.2 }, word('where', 'setup', 'guided') + k * 0.35));
  tl.fromTo(s.$('.caret'), { opacity: 1 }, { opacity: 0, duration: 0.01, repeat: 30, repeatDelay: 0.45, yoyo: true }, s.t0);
  const tw = T('twenty');
  {
    const ticks = s.$$('.tick');
    ticks.forEach((t, k) => {
      const at = word('where', 'twenty', 'apps') - 0.3 + k * 0.15;
      tl.to(t, { borderColor: 'rgba(41,223,197,.7)', backgroundColor: 'rgba(41,223,197,.12)', duration: 0.2 }, at);
      tl.to(t.querySelector('u'), { backgroundColor: C.teal, borderColor: C.teal, duration: 0.2 }, at);
      tl.fromTo(t.querySelector('.ico'), { scale: 0 }, { scale: 1, duration: 0.3, ease: 'back.out(3)' }, at);
    });
  }
  type(s.$('.dom'), 'riverchoir.example', word('where', 'twenty', 'domain') - 0.2, 0.9);
  tl.to(s.$('.o1'), { borderColor: C.teal, backgroundColor: 'rgba(41,223,197,.16)', scale: 1.03, duration: 0.3 }, word('where', 'twenty', 'domain') + 0.8);
  const go = word('where', 'twenty', 'twenty') - 0.4;
  tl.fromTo(s.$('.btn'), { scale: 1 }, { scale: 0.94, duration: 0.12, yoyo: true, repeat: 1, ease: 'power2.inOut', immediateRender: false }, go);
  tl.fromTo(s.$('.btn'), { boxShadow: '0 0 0 0 rgba(41,223,197,.7)' }, { boxShadow: '0 0 0 34px rgba(41,223,197,0)', duration: 0.8, immediateRender: false }, go + 0.05);
  slide(s.$('.steps'), go + 0.1, 80);
  slide(s.$('.timer'), go + 0.3, 80);
  const end = cue('where', 'twenty').end;
  tl.fromTo(s.$('.prog'), { scaleX: 0 }, { scaleX: 1, duration: end - go - 0.2, ease: 'power1.inOut' }, go + 0.3);
  count(s.$('.mins'), 20, go + 0.3, end - go - 0.2);
  s.$$('.step').forEach((st, k) => {
    const at = go + 0.5 + k * (end - go - 0.6) / 5;
    fade(st, go + 0.2 + k * 0.08);
    tl.to(st.querySelector('.dot'), { backgroundColor: C.teal, borderColor: C.teal, duration: 0.2 }, at);
    tl.fromTo(st.querySelector('.ico'), { scale: 0 }, { scale: 1, duration: 0.3, ease: 'back.out(3)' }, at);
  });
  pop(s.$('.running'), word('where', 'twenty', 'running') - 0.2);

  // ---- the places ----
  const tc = T('cloud');
  tl.to(s.$('.stage1'), { autoAlpha: 0, y: -40, duration: 0.45, ease: 'power2.in' }, tc - 0.5);
  gsap.set(s.$('.stage2'), { autoAlpha: 0 });
  tl.to(s.$('.stage2'), { autoAlpha: 1, duration: 0.01 }, tc - 0.1);
  // all three places at once, dimmed; each brightens when it is spoken about
  tl.fromTo(s.$$('.where-card'), { autoAlpha: 0, y: 44 }, { autoAlpha: 0.35, y: 0, duration: 0.7, stagger: 0.12 }, tc - 0.1);
  tl.to(s.$('.wc1'), { autoAlpha: 1, borderColor: 'rgba(41,223,197,.6)', duration: 0.4 }, tc + 0.6);
  s.$$('.pv').forEach((p, k) => pop(p, word('where', 'providers', ['Hetzner', 'OVH', 'Contabo', 'many'][k]) - 0.1, { duration: 0.45 }));
  pop(s.$('.price'), word('where', 'price', 'twenty') - 0.3);
  tl.to(s.$('.wc1'), { autoAlpha: 0.55, borderColor: 'rgba(255,255,255,.14)', duration: 0.4 }, T('home') - 0.2);
  tl.to(s.$('.wc2'), { autoAlpha: 1, borderColor: 'rgba(41,223,197,.6)', duration: 0.4 }, T('home') - 0.1);
  tl.fromTo(s.$('.led'), { opacity: 1 }, { opacity: 0.25, duration: 0.5, yoyo: true, repeat: 9, ease: 'sine.inOut', immediateRender: false }, T('home') + 0.5);
  tl.to(s.$('.wc2'), { autoAlpha: 0.55, borderColor: 'rgba(255,255,255,.14)', duration: 0.4 }, T('offline') - 0.2);
  tl.to(s.$('.wc3'), { autoAlpha: 1, borderColor: 'rgba(41,223,197,.6)', duration: 0.4 }, T('offline') - 0.1);
  tl.fromTo(s.$('.wc3 > .ico'), { color: '#29dfc5' }, { color: '#ff9d90', duration: 0.4 }, word('where', 'offline', 'without'));
  // sticks plug in, the world lights up inside the house
  const plug = (el, at, y) => tl.fromTo(el, { autoAlpha: 0, x: -60 }, { autoAlpha: 1, x: 0, duration: 0.7, ease: 'power3.out' }, at);
  plug(s.$('.st1'), sent('where', 'sticks', 0) + 0.1);
  plug(s.$('.st2'), sent('where', 'sticks', 1) + 0.1);
  tl.fromTo(s.$('.offorb'), { autoAlpha: 0, scale: 0 }, { autoAlpha: 1, scale: 1, duration: 0.7, ease: 'back.out(2)' }, sent('where', 'sticks', 1) + 1.0);
  plug(s.$('.st3'), word('where', 'next', 'next') - 0.2);
  tl.fromTo(s.$('.offorb'), { scale: 1 }, { scale: 1.25, duration: 0.3, yoyo: true, repeat: 1, immediateRender: false }, word('where', 'next', 'stick'));
})();
