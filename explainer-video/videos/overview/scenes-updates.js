// Scene 5 "itself" (desired state, then updates through Ring 0) and
// scene 6 "control" (the Update Desk, the record, the community on a stick).
(() => {
  // ---------- 5. It runs itself ----------
  const podIcons = ['photo', 'folder', 'video', 'pencil', 'mail', 'key', 'db', 'shield', 'chart'];
  const packets = [['photo', 'Photos app · new version'], ['shield', 'Files app · security fix'], ['layers', 'Platform · improvement'], ['pencil', 'Whiteboard · new version']];
  const samples = [['photo', '#ff6554'], ['folder', '#13d5f5'], ['user', '#ffd34e'], ['calendar', '#3ee08f'], ['mail', '#29dfc5'], ['video', '#9a62f5']];
  const s = scene('itself', `
    <div class="kicker">Runs itself</div>
    <div class="headline h1">Written down once, <em>kept that way</em></div>
    <div class="headline h2">Every update <em>proves itself first</em></div>

    <div class="stA">
      <svg class="abs" width="1920" height="1080" style="left:0;top:0"><g fill="none" stroke-linecap="round">
        <path class="wire" stroke="rgba(255,255,255,.16)" stroke-width="4" d="M720 600 H800"/><path class="wire" stroke="rgba(255,255,255,.16)" stroke-width="4" d="M1000 600 H1080"/>
        <path class="dots" stroke="#29dfc5" stroke-width="9" stroke-dasharray="0 26" d="M720 600 H800"/><path class="dots" stroke="#29dfc5" stroke-width="9" stroke-dasharray="0 26" d="M1000 600 H1080"/>
      </g></svg>
      <div class="card spec" style="left:120px;top:300px;width:600px;height:600px">
        <h4>${ico('doc')}Your world, written down</h4>
        <pre><i># riverchoir.example</i>
apps:
  photos:     <b>on</b>
  files:      <b>on</b>
  calls:      <b>on</b>
  whiteboard: <b>on</b>
  mail:       <b>on</b>
backups:      <b>daily</b></pre>
      </div>
      <div class="abs syncer" style="left:800px;top:500px;width:200px;height:200px">
        <div class="abs sring" style="inset:0;border-radius:50%;border:3px dashed rgba(41,223,197,.7)"></div>
        <div class="abs" style="inset:20px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#2a8f8a,#0c3f55);border:2px solid var(--teal);display:grid;place-items:center;box-shadow:0 0 70px rgba(41,223,197,.45)">
          <div class="spin" style="font-size:74px;color:#eafffb;display:grid">${ico('sync')}</div></div>
        <div class="abs" style="left:-80px;right:-80px;top:216px;text-align:center;font:600 22px/1.3 var(--sans);color:var(--mute)">compares, all the time</div>
      </div>
      <div class="card srv" style="left:1080px;top:300px;width:720px;height:600px">
        <div style="padding:26px 30px 0;display:flex;align-items:center;gap:14px;font:700 30px/1 var(--display)"><span style="color:var(--teal);font-size:36px;display:grid">${ico('server')}</span>Your server</div>
        ${podIcons.map((p, k) => `<div class="pod pd${k}" style="left:${150 + (k % 3) * 160}px;top:${110 + Math.floor(k / 3) * 140}px">${ico(p)}</div>`).join('')}
        <div class="abs" style="left:0;right:0;bottom:26px;display:flex;justify-content:center"><div class="chip asw" style="color:var(--ok);border-color:rgba(62,224,143,.6)">${ico('check')} Exactly as written</div></div>
      </div>
    </div>

    <div class="stB">
      <div class="abs mute colhead" style="left:120px;top:290px;font:600 20px/1 var(--mono);letter-spacing:.16em;text-transform:uppercase">New versions</div>
      ${packets.map(([i, l], k) => `<div class="packet pk${k}" style="left:120px;top:${340 + k * 84}px">${ico(i)}${l}<span class="mark mk-ok" style="background:var(--ok)">${ico('check')}</span><span class="mark mk-no" style="background:var(--coral);position:absolute;right:-14px;top:-14px">${ico('undo')}</span></div>`).join('')}
      <div class="ring0" style="left:770px;top:300px">
        <div class="orbit">${samples.map(([n, c], k) => { const a = (k / samples.length) * 6.2832; return `<div class="sample" style="background:${c};left:${190 + 214 * Math.cos(a) - 25}px;top:${190 + 214 * Math.sin(a) - 25}px">${ico(n)}</div>`; }).join('')}</div>
        <div style="margin-top:-120px"><b>Ring 0</b><small>a test world<br>full of example data</small></div>
      </div>
      <div class="checks" style="left:670px;top:740px">
        ${[['Installed', 'box'], ['Tested', 'list'], ['Watched', 'clock']].map(([l]) => `<div class="chip ck"><u>${ico('check')}</u>${l}</div>`).join('')}
      </div>
      <div class="steward" style="left:700px;top:830px">${ico('spark')}<div>AI steward<small>repairs, and the same tests judge it</small></div></div>
      <div class="abs mute colhead2" style="left:1400px;top:290px;font:600 20px/1 var(--mono);letter-spacing:.16em;text-transform:uppercase">Offered to communities</div>
      <div class="mini-orb mo0" style="left:1400px;top:330px"></div><div class="mini-orb mo1" style="left:1530px;top:330px"></div><div class="mini-orb mo2" style="left:1660px;top:330px"></div>
    </div>`);

  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.h1'), s.t0 + 0.2);
  const T = (p) => cue('itself', p).start;
  // ---- A: the desired state ----
  const tw = T('written');
  slide(s.$('.spec'), tw, -80);
  fade(s.$$('.spec pre'), word('itself', 'written', 'written') - 0.2, { duration: 0.6 });
  slide(s.$('.srv'), tw + 0.6, 80);
  pop(s.$$('.pod'), tw + 0.9, { stagger: 0.06, duration: 0.45 });
  pop(s.$('.syncer'), word('itself', 'written', 'one place') - 0.2, { duration: 0.6 });
  fade(s.$$('.wire'), word('itself', 'written', 'one place'));
  fade(s.$$('.dots'), word('itself', 'written', 'one place')); flow(s.$$('.dots'), word('itself', 'written', 'one place'), T('updates'), 110);
  tl.fromTo(s.$('.sring'), { rotation: 0 }, { rotation: 140, duration: T('updates') - tw, ease: 'none' }, tw);
  tl.fromTo(s.$('.spin'), { rotation: 0 }, { rotation: 900, duration: T('updates') - tw, ease: 'none' }, tw);
  const td = T('drift'), dr = word('itself', 'drift', 'drifts');
  tl.to(s.$$('.pod'), { color: C.ok, borderColor: 'rgba(62,224,143,.7)', backgroundColor: 'rgba(62,224,143,.12)', duration: 0.3, stagger: 0.05 }, td + 0.1);
  pop(s.$('.asw'), word('itself', 'drift', 'exactly'));
  tl.to(s.$('.pd4'), { x: 70, y: 40, rotation: 18, color: C.coral, borderColor: C.coral, backgroundColor: 'rgba(255,101,84,.15)', duration: 0.5, ease: 'power2.out' }, dr - 1.6);
  tl.to(s.$('.pd4'), { x: 0, y: 0, rotation: 0, color: C.ok, borderColor: 'rgba(62,224,143,.7)', backgroundColor: 'rgba(62,224,143,.12)', duration: 0.6, ease: 'back.out(2)' }, dr + 0.2);
  tl.fromTo(s.$('.syncer'), { scale: 1 }, { scale: 1.12, duration: 0.25, yoyo: true, repeat: 1, immediateRender: false }, dr);

  // ---- B: updates through Ring 0 ----
  const tu = T('updates');
  tl.to(s.$('.stA'), { autoAlpha: 0, y: -40, duration: 0.45, ease: 'power2.in' }, tu - 0.5);
  tl.to(s.$('.h1'), { autoAlpha: 0, duration: 0.3 }, tu - 0.5);
  rise(s.$('.h2'), tu - 0.2);
  gsap.set(s.$('.stB'), { autoAlpha: 0 }); tl.to(s.$('.stB'), { autoAlpha: 1, duration: 0.01 }, tu - 0.2);
  gsap.set(s.$$('.mark'), { autoAlpha: 0, scale: 0 });
  fade(s.$('.colhead'), tu);
  slide(s.$$('.packet'), tu + 0.1, -60, { stagger: 0.15 });
  const tr = T('ring0');
  tl.fromTo(s.$('.ring0'), { autoAlpha: 0, scale: 0.6 }, { autoAlpha: 1, scale: 1, duration: 0.8, ease: 'back.out(1.6)' }, word('itself', 'ring0', 'test world') - 0.3);
  pop(s.$$('.sample'), word('itself', 'ring0', 'example data') - 0.2, { stagger: 0.08, duration: 0.4 });
  tl.fromTo(s.$('.ring0 .orbit'), { rotation: 0 }, { rotation: 100, duration: s.t1 - tr, ease: 'none' }, tr);
  tl.fromTo(s.$$('.sample'), { rotation: 0 }, { rotation: -100, duration: s.t1 - tr, ease: 'none' }, tr);
  fade(s.$('.colhead2'), word('itself', 'ring0', 'Ring Zero'));
  pop(s.$$('.mini-orb'), word('itself', 'ring0', 'Ring Zero') + 0.1, { stagger: 0.12 });
  // the first update goes in and is checked
  const into = (k, at) => tl.to(s.$('.pk' + k), { left: 770, top: 540, duration: 0.7, ease: 'power2.inOut' }, at);
  const out = (k, at, slot) => {
    tl.to(s.$(`.pk${k} .mk-ok`), { autoAlpha: 1, scale: 1, duration: 0.3, ease: 'back.out(3)' }, at - 0.3);
    tl.to(s.$('.pk' + k), { left: 1400, top: 470 + slot * 80, duration: 0.8, ease: 'power2.inOut' }, at);
  };
  const tt = T('tested');
  into(0, tt - 0.4);
  ['installed', 'tested', 'watched'].forEach((w, k) => {
    const at = word('itself', 'tested', w) - 0.1, c = s.$$('.ck')[k];
    pop(c, at - 0.2, { duration: 0.4 });
    tl.to(c, { borderColor: 'rgba(62,224,143,.7)', color: C.ok, duration: 0.2 }, at);
    tl.to(c.querySelector('u'), { backgroundColor: C.ok, borderColor: C.ok, duration: 0.2 }, at);
  });
  const off = word('itself', 'tested', 'offered');
  out(0, off - 0.2, 0);
  tl.to(s.$$('.mini-orb'), { boxShadow: '0 0 70px rgba(19,213,245,.95)', duration: 0.3, yoyo: true, repeat: 1 }, off + 0.5);
  into(1, off + 0.3); out(1, off + 1.2, 1);
  into(2, off + 1.0); out(2, off + 1.9, 2);
  // the failing one is taken back
  const tb = T('back');
  into(3, tb);
  tl.to(s.$('.pk3'), { borderColor: C.coral, backgroundColor: 'rgba(255,101,84,.2)', duration: 0.3 }, word('itself', 'back', 'fails') - 0.1);
  tl.fromTo(s.$('.pk3'), { x: 0 }, { x: 8, duration: 0.05, yoyo: true, repeat: 5, ease: 'none', immediateRender: false }, word('itself', 'back', 'fails'));
  tl.to(s.$('.pk3'), { left: 120, top: 340, duration: 0.8, ease: 'power2.inOut' }, word('itself', 'back', 'takes it back') - 0.2);
  tl.to(s.$('.pk3 .mk-no'), { autoAlpha: 1, scale: 1, duration: 0.3, ease: 'back.out(3)' }, word('itself', 'back', 'takes it back') + 0.4);
  // the steward repairs; the same checks judge the repair
  const ts = T('steward');
  tl.fromTo(s.$('.steward'), { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.5, ease: 'back.out(1.6)' }, word('itself', 'steward', 'AI steward') - 0.3);
  tl.to(s.$('.pk3 .mk-no'), { autoAlpha: 0, scale: 0, duration: 0.2 }, word('itself', 'steward', 'repairs') - 0.1);
  tl.to(s.$('.pk3'), { borderColor: 'rgba(154,98,245,.9)', backgroundColor: 'rgba(154,98,245,.22)', duration: 0.3 }, word('itself', 'steward', 'repairs'));
  into(3, word('itself', 'steward', 'repairs') + 0.3);
  tl.to(s.$$('.ck'), { scale: 1.1, duration: 0.2, yoyo: true, repeat: 1, stagger: 0.25, immediateRender: false }, word('itself', 'steward', 'same tests'));
  tl.to(s.$('.pk3'), { borderColor: 'rgba(62,224,143,.8)', backgroundColor: '#10294f', duration: 0.3 }, word('itself', 'steward', 'judge'));
  out(3, cue('itself', 'steward').end + 0.1, 3);

  // ---------- 6. You stay in control ----------
  const desk = [['photo', 'Photos app · new version'], ['shield', 'Files app · security fix'], ['layers', 'Platform · improvement']];
  const hist = [['4 Dec', 'Photos app updated, by Mira'], ['28 Nov', 'Files app security fix, by Mira'], ['21 Nov', 'Platform improvement, by Ben'], ['14 Nov', 'Calendar switched on, by Mira']];
  const data = [['photo', '#ff6554', 'Photos', 0], ['layers', '#ff9d90', 'Albums', 0], ['folder', '#13d5f5', 'Files', 1], ['calendar', '#ffd34e', 'Calendars', 1],
    ['people', '#3ee08f', 'Contacts', 1], ['mail', '#29dfc5', 'Mail', 2], ['user', '#cdbcf7', 'Accounts', 2]];
  const c = scene('control', `
    <div class="kicker">You decide</div>
    <div class="headline h1">Your community <em>decides</em></div>
    <div class="headline h2">Your whole world <em>fits on a stick</em></div>

    <div class="stA">
      <svg class="abs" width="1920" height="1080" style="left:0;top:0"><g fill="none" stroke-linecap="round">
        <path class="road" stroke="rgba(255,255,255,.16)" stroke-width="5" d="M420 400 H1500"/>
        <path class="travel" stroke="#29dfc5" stroke-width="14" pathLength="100" stroke-dasharray="0.1 199.9" d="M420 400 H1500"/>
      </g></svg>
      <div class="abs r0" style="left:200px;top:300px;width:220px;height:200px;display:grid;place-items:center;text-align:center">
        <div style="width:170px;height:170px;border-radius:50%;border:3px solid var(--teal);background:radial-gradient(circle at 40% 35%, rgba(41,223,197,.28), rgba(10,40,70,.85) 70%);display:grid;place-items:center">
          <div><b style="font:800 40px/1 var(--display)">Ring 0</b><div style="font:600 18px/1.2 var(--mono);color:var(--ok);margin-top:8px">verified ✓</div></div></div></div>
      <div class="gate" style="left:900px;top:300px"><div class="bar1"></div><div class="lockb"><span class="lk1" style="display:grid">${ico('lock')}</span></div></div>
      <div class="abs gatelab mute" style="left:820px;top:512px;width:280px;text-align:center;font:600 21px/1.3 var(--sans)">opens when you decide</div>
      <div class="orb yourw" style="left:1500px;top:290px;width:220px;height:220px;font-size:80px">${ico('music')}</div>
      <div class="orblab yourlab" style="left:1400px;top:520px">riverchoir.example</div>
      <div class="win dwin" style="left:120px;top:580px;width:1000px;height:380px">
        <div class="bar"><i></i><i></i><i></i><span>127.0.0.1 · Update Desk</span></div>
        ${desk.map(([i, l]) => `<div class="deskrow">${ico(i)}${l}<em>${ico('check')} verified on Ring 0</em></div>`).join('')}
        <div class="deskbtns">${['Commit', 'Push', 'Switch', 'Follow'].map((b, k) => `<span class="db db${k}">${k + 1} · ${b}</span>`).join('')}</div>
      </div>
      <div class="card hcard" style="left:1180px;top:580px;width:620px;height:380px">
        <div style="padding:22px 26px 10px;display:flex;align-items:center;gap:12px;font:700 26px/1 var(--display)"><span style="color:var(--sun);font-size:30px;display:grid">${ico('history')}</span>Every change, recorded</div>
        ${hist.map(([d, t]) => `<div class="hrow"><time>${d}</time><b>${t}</b></div>`).join('')}
      </div>
    </div>

    <div class="stB">
      <div class="card abs mach1" style="left:160px;top:560px;width:320px;height:220px;display:grid;place-items:center;font-size:110px;color:#cfe0fb">${ico('server')}</div>
      <div class="abs mute" style="left:160px;top:800px;width:320px;text-align:center;font:600 22px/1 var(--sans)">this machine</div>
      <div class="orb w1" style="left:210px;top:300px;width:220px;height:220px;font-size:80px">${ico('music')}</div>
      <div class="card abs mach2" style="left:1440px;top:560px;width:320px;height:220px;display:grid;place-items:center;font-size:110px;color:#cfe0fb">${ico('laptop')}</div>
      <div class="abs mute m2lab" style="left:1440px;top:800px;width:320px;text-align:center;font:600 22px/1 var(--sans)">another machine</div>
      <div class="orb w2" style="left:1490px;top:300px;width:220px;height:220px;font-size:80px">${ico('music')}</div>
      <div class="stick bigstick" style="left:770px;top:620px"><div class="body" style="width:360px;height:96px;font-size:30px;white-space:nowrap;background:var(--sun)">${ico('db')}Your community</div><div class="plug" style="width:44px;height:50px"></div></div>
      ${data.map(([i, col, l], k) => `<div class="dataicon di${k}" style="left:${330 + k * 175}px;top:300px"><i style="background:${col}">${ico(i)}</i>${l}</div>`).join('')}
    </div>`);

  fade(c.$('.kicker'), c.t0 + 0.1); rise(c.$('.h1'), c.t0 + 0.2);
  const U = (p) => cue('control', p).start;
  // ---- A: the decision, the desk, the record ----
  const cd = U('decides');
  pop(c.$('.r0'), cd); fade(c.$('.road'), cd + 0.2);
  pop(c.$('.yourw'), cd + 0.4); fade(c.$('.yourlab'), cd + 0.6);
  tl.fromTo(c.$('.gate'), { autoAlpha: 0, y: -40 }, { autoAlpha: 1, y: 0, duration: 0.5, ease: 'bounce.out' }, word('control', 'decides', 'decides') - 0.2);
  fade(c.$('.gatelab'), word('control', 'decides', 'decides') + 0.2);
  const ck = U('desk');
  tl.fromTo(c.$('.dwin'), { autoAlpha: 0, y: 70 }, { autoAlpha: 1, y: 0, duration: 0.7 }, ck - 0.1);
  slide(c.$$('.deskrow'), word('control', 'desk', 'verified') - 0.6, 40, { stagger: 0.15, duration: 0.4 });
  fade(c.$$('.db'), ck + 0.6, { stagger: 0.08 });
  const cb = U('button'), cbe = cue('control', 'button').end;
  c.$$('.db').forEach((b, k) => tl.to(b, { color: '#052032', backgroundColor: C.teal, borderColor: C.teal, duration: 0.2 }, cb + 0.2 + k * (cbe - cb - 1.4) / 3));
  const open = cbe - 1.0;
  tl.to(c.$('.lk1'), { autoAlpha: 0, duration: 0.2 }, open - 0.2);
  tl.to(c.$('.gate'), { y: -110, autoAlpha: 0.2, duration: 0.6, ease: 'power2.inOut' }, open);
  gsap.set(c.$('.travel'), { autoAlpha: 0 });
  tl.to(c.$('.travel'), { autoAlpha: 1, duration: 0.1 }, open + 0.05);
  tl.fromTo(c.$('.travel'), { strokeDashoffset: 0 }, { strokeDashoffset: -100, duration: 1.3, ease: 'power1.inOut' }, open + 0.1);
  tl.fromTo(c.$('.yourw'), { boxShadow: '0 0 90px rgba(19,213,245,.55)' }, { boxShadow: '0 0 160px rgba(62,224,143,.95)', duration: 0.5, yoyo: true, repeat: 1, immediateRender: false }, open + 1.3);
  const cr = U('recorded');
  slide(c.$('.hcard'), cr - 0.2, 80);
  slide(c.$$('.hrow'), cr + 0.3, 30, { stagger: 0.18, duration: 0.4 });

  // ---- B: the community fits on a stick ----
  const cs = U('stick');
  tl.to(c.$('.stA'), { autoAlpha: 0, y: -40, duration: 0.45, ease: 'power2.in' }, cs - 0.5);
  tl.to(c.$('.h1'), { autoAlpha: 0, duration: 0.3 }, cs - 0.5);
  rise(c.$('.h2'), cs - 0.2);
  gsap.set(c.$('.stB'), { autoAlpha: 0 }); tl.to(c.$('.stB'), { autoAlpha: 1, duration: 0.01 }, cs - 0.2);
  gsap.set([c.$('.mach2'), c.$('.m2lab'), c.$('.w2')], { autoAlpha: 0 });
  pop(c.$('.mach1'), cs - 0.1); pop(c.$('.w1'), cs + 0.1);
  tl.fromTo(c.$('.bigstick'), { autoAlpha: 0, y: 60 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'back.out(1.6)' }, word('control', 'stick', 'stick') - 0.3);
  // each kind of data leaves the world and drops into the stick as it is named
  const named = ['Photos', 'albums', 'Files', 'calendars', 'contacts', 'Mail', "account"];
  c.$$('.dataicon').forEach((d, k) => {
    const at = word('control', 'data', named[k]) - 0.15;
    tl.fromTo(d, { autoAlpha: 0, scale: 0.4, left: 270, top: 360 }, { autoAlpha: 1, scale: 1, left: 330 + k * 175, top: 300, duration: 0.55, ease: 'back.out(1.5)' }, at);
    tl.to(d, { left: 870, top: 600, scale: 0.3, autoAlpha: 0, duration: 0.6, ease: 'power2.in' }, cue('control', 'data').end + 0.1 + k * 0.08);
  });
  tl.to(c.$('.w1'), { scale: 0.6, autoAlpha: 0.35, duration: 0.8 }, cue('control', 'data').end + 0.1);
  tl.fromTo(c.$('.bigstick .body'), { boxShadow: '0 0 0 rgba(255,211,78,0)' }, { boxShadow: '0 0 60px rgba(255,211,78,.8)', duration: 0.4, yoyo: true, repeat: 1, immediateRender: false }, cue('control', 'data').end + 0.7);
  // and moves to another machine
  const cm = U('move');
  pop(c.$('.mach2'), cm - 0.1); fade(c.$('.m2lab'), cm + 0.1);
  tl.to(c.$('.bigstick'), { x: 260, y: 0, duration: 1.0, ease: 'power2.inOut' }, word('control', 'move', 'another') - 0.3);
  tl.fromTo(c.$('.w2'), { autoAlpha: 0, scale: 0 }, { autoAlpha: 1, scale: 1, duration: 0.8, ease: 'back.out(1.8)' }, word('control', 'move', 'machine') + 0.4);
  tl.to(c.$$('.dataicon'), { autoAlpha: 1, scale: 0.8, top: (k) => [350, 235, 151, 120, 151, 235, 350][k], left: (k) => [1310, 1341, 1425, 1540, 1655, 1739, 1770][k], duration: 0.7, stagger: 0.07, ease: 'back.out(1.4)' }, word('control', 'move', 'machine') + 0.6);
})();
