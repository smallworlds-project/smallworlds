// Scene 3 "day": Lena's family (phone, invitation, photos, grandma's link),
// then the choir (files and budget, a call with a guest, whiteboard, mail, dashboard).
(() => {
  const FAM = 'ourfamily.example', CHOIR = 'riverchoir.example';
  const homeApps = [['photo', '#ff6554', 'Photos'], ['folder', '#13d5f5', 'Files'], ['video', '#3ee08f', 'Calls'],
    ['pencil', '#9a62f5', 'Whiteboard'], ['mail', '#29dfc5', 'Mail'], ['calendar', '#ffd34e', 'Calendar']];
  const APPS = [
    { id: 'files', name: 'Files', sub: 'Nextcloud + Office', icon: 'folder', col: '#13d5f5', url: `files.${CHOIR}` },
    { id: 'call', name: 'Calls', sub: 'Jitsi Meet', icon: 'video', col: '#3ee08f', url: `meet.${CHOIR}` },
    { id: 'board', name: 'Whiteboard', sub: 'Excalidraw', icon: 'pencil', col: '#9a62f5', url: `whiteboard.${CHOIR}` },
    { id: 'mail', name: 'Mail', sub: 'Stalwart · optional', icon: 'mail', col: '#29dfc5', url: `mail.${CHOIR}` },
    { id: 'photos', name: 'Photos', sub: 'Immich', icon: 'photo', col: '#ff6554', url: `photos.${CHOIR}` },
    { id: 'code', name: 'Code', sub: 'Forgejo', icon: 'code', col: '#ffd34e', url: `git.${CHOIR}` },
  ];
  const people = [['M', 'Mira', '#13d5f5'], ['B', 'Ben', '#ffd34e'], ['S', 'Samir', '#9a62f5'], ['J', 'Jo', '#ff6554']];
  const files = [['folder', 'Sheet music', '24 files', '#13d5f5'], ['folder', 'Rehearsal recordings', '9 files', '#13d5f5'],
    ['table', 'Budget 2027.ods', 'now', '#3ee08f'], ['doc', 'Concert poster.odt', 'yesterday', '#ffd34e']];
  const budget = [['Hall rent', '1,200', '1,200'], ['Sheet music', '300', '180'], ['Concert poster', '150', '95'], ['Piano tuning', '120', '—']];
  const mails = [['B', 'Ben', 'Rehearsal moved to 7 pm', 'now', '#ffd34e'], ['S', 'Samir', 'Photos from the spring concert', '09:14', '#9a62f5'],
    ['J', 'Jo', 'Thanks for having me on Thursday', 'yesterday', '#ff6554'], ['C', 'Committee', 'Agenda for the general meeting', 'Monday', '#3ee08f']];

  const s = scene('day', `
    <div class="kicker">Everyday</div>
    <div class="headline">A day in <em>a small world</em></div>
    <div class="who chip w-fam" style="color:var(--coral);border-color:rgba(255,101,84,.55);font-size:20px">${ico('heart')} Lena's family · ${FAM}</div>
    <div class="who chip w-choir" style="color:var(--sun);border-color:rgba(255,211,78,.55);font-size:20px">${ico('music')} The choir · ${CHOIR}</div>

    <div class="famA">
      <div class="phone" style="left:160px;top:300px"><div class="notch"></div><div class="screen">
        <div class="scr s-scan" style="background:#06101f">
          <h5 style="text-align:center">Scan invitation</h5>
          <div class="scanframe"><div style="position:absolute;inset:14px">${qrSvg(184, 11)}</div><div class="scanline"></div></div>
          <div class="sub" style="position:absolute;left:0;right:0;top:420px;text-align:center">Point the camera at the code</div>
        </div>
        <div class="scr s-pass" style="background:linear-gradient(180deg,#123a6b,#0c1f3f)">
          <h5>Welcome, Lena</h5><div class="sub">join.${FAM}</div>
          <div class="sheetup"><h5>Create a passkey</h5><p>for ${FAM}<br>No password to remember.</p>
            <div class="fp">${ico('finger')}<div class="abs fpulse" style="inset:-6px;border-radius:50%;border:3px solid #13d5f5"></div></div>
            <div class="ok">${ico('check')} Passkey saved</div></div>
        </div>
        <div class="scr s-home">
          <h5>${FAM}</h5><div class="sub">Signed in with your passkey</div>
          <div class="agrid">${homeApps.map(([n, c, l]) => `<div class="ha"><i style="background:${c}">${ico(n)}</i>${l}</div>`).join('')}</div>
        </div>
        <div class="scr s-photos">
          <h5>Photos</h5><div class="sub"><span class="pcount">0</span> new photos backed up</div>
          <div class="pgrid">${Array.from({ length: 12 }, (_, k) => `<div class="ph">${photoTile(k, 100, 92)}<b>${ico('check')}</b></div>`).join('')}</div>
        </div>
      </div></div>

      <div class="invite" style="left:760px;top:330px">
        <small>Invitation</small><h4>You're invited to our family's small world</h4>
        <p>Scan the code with your phone. It takes a minute.</p>
        <div style="display:flex;align-items:center;gap:28px;margin-top:26px">${qrSvg(210, 11)}
          <div style="font:600 21px/1.5 var(--mono);color:#4a5568">For: Lena<br>${FAM}<br>valid 7 days</div></div>
      </div>

      <svg class="abs" width="1920" height="1080" style="left:0;top:0"><g fill="none" stroke-linecap="round">
        <path class="upflow" stroke="#ff9d90" stroke-width="10" stroke-dasharray="0 30" d="M520 640 C 760 640 900 600 1180 600"/>
      </g></svg>
      <div class="orb fam-orb" style="left:1220px;top:470px">${ico('home')}</div>
      <div class="orblab fam-lab" style="left:1140px;top:760px">The family's own server<small>${FAM}</small></div>

      <div class="win gran" style="left:760px;top:300px;width:1040px;height:640px">
        <div class="bar"><i></i><i></i><i></i><span>photos.${FAM}/share/…</span></div>
        <div class="view" style="padding:30px 36px">
          <div style="display:flex;align-items:baseline;gap:18px"><b style="font:800 40px/1 var(--display)">Summer holidays</b><span class="mute" style="font:500 22px/1 var(--sans)">shared by Lena · 48 photos</span></div>
          <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:26px">
            ${Array.from({ length: 8 }, (_, k) => `<div class="gph" style="height:190px;border-radius:12px;overflow:hidden">${photoTile(k + 3, 232, 190)}</div>`).join('')}</div>
        </div>
        <div class="toast noacc" style="right:30px;bottom:28px">${ico('check')} Opened by grandma · no account needed</div>
      </div>
      <div class="chip linkchip" style="position:absolute;left:300px;top:640px;color:var(--teal);border-color:var(--teal);background:#0f2a4f">${ico('link')} Album link</div>
    </div>

    <div class="choirB">
      <div class="card rail" style="left:120px;top:290px;height:690px">
        <h4>Your dashboard</h4>
        ${APPS.map((a) => `<div class="app a-${a.id}"><div class="hl"></div><i style="background:${a.col}">${ico(a.icon)}</i><div><b>${a.name}</b><small>${a.sub}</small></div></div>`).join('')}
        <div class="chip sso" style="margin:18px 0 0 10px;color:var(--teal);border-color:rgba(41,223,197,.5);font-size:20px">${ico('key')} One sign-in for everything</div>
      </div>
      <div class="win cwin" style="left:600px;top:290px;width:1200px;height:690px">
        <div class="bar"><i></i><i></i><i></i><div class="urls"><span class="u-dash">dashboard.${CHOIR}</span><span class="u-sheet">office.${CHOIR} · Budget 2027.ods</span>${APPS.map((a) => `<span class="u-${a.id}">${a.url}</span>`).join('')}</div></div>
        <div class="view v-files">
          <div class="frow mute" style="height:66px;font-size:22px">All files › Choir</div>
          ${files.map((f) => `<div class="frow"><span style="color:${f[3]};display:grid">${ico(f[0])}</span>${f[1]}<em>${f[2]}</em></div>`).join('')}
          <div class="abs fsel" style="left:14px;right:14px;top:230px;height:82px;border-radius:14px;border:2px solid var(--ok);background:rgba(62,224,143,.08)"></div>
        </div>
        <div class="view v-sheet" style="padding:30px 40px">
          <table class="grid"><tr><th style="width:44%">Item</th><th>Planned €</th><th>Spent €</th></tr>
            ${budget.map((b, k) => `<tr><td>${b[0]}</td><td class="n">${b[1]}</td><td class="n c${k}">${b[2]}</td></tr>`).join('')}
            <tr class="tot"><td>Total</td><td class="n">1,770</td><td class="n tot2">1,475</td></tr></table>
          <div class="selbox sm" style="border-color:#13d5f5"></div><div class="cursor cm" style="background:#13d5f5">Mira</div>
          <div class="selbox sb" style="border-color:#ffd34e"></div><div class="cursor cb" style="background:#ffd34e">Ben</div>
        </div>
        <div class="view v-call">
          ${people.map((p, k) => `<div class="vt vt${k}" style="left:${28 + (k % 2) * 584}px;top:${22 + Math.floor(k / 2) * 268}px;width:560px;height:252px;background:linear-gradient(135deg,#17335f,#0c1f3f)">
            <div class="face" style="background:${p[2]}">${p[0]}</div><span>${p[1]}${k === 3 ? ' · guest' : ''}</span><div class="abs speak" style="inset:0;border-radius:18px;border:4px solid var(--ok)"></div></div>`).join('')}
          <div class="chip guestchip" style="position:absolute;left:636px;top:300px;background:#10294f;color:var(--teal);border-color:var(--teal);font-size:20px">${ico('link')} Joined with a link</div>
        </div>
        <div class="view v-board" style="background:#f6f3ea">
          <svg width="1200" height="636" viewBox="0 0 1200 636" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path class="ink" pathLength="1" stroke-dasharray="1" stroke="#1c2333" stroke-width="5" d="M300 70 C 500 60 700 62 900 70 C 906 120 904 150 900 190 C 700 196 500 196 300 190 C 294 150 296 110 300 70Z"/>
            <path class="ink" pathLength="1" stroke-dasharray="1" stroke="#9a62f5" stroke-width="5" d="M250 300 C 300 280 380 282 430 300 C 434 330 432 360 430 390 C 380 398 300 398 250 390 C 246 360 246 330 250 300Z M490 300 C 540 280 620 282 670 300 C 674 330 672 360 670 390 C 620 398 540 398 490 390 C 486 360 486 330 490 300Z M730 300 C 780 280 860 282 910 300 C 914 330 912 360 910 390 C 860 398 780 398 730 390 C 726 360 726 330 730 300Z"/>
            <path class="ink" pathLength="1" stroke-dasharray="1" stroke="#ff6554" stroke-width="5" d="M1040 210 C 1100 210 1110 290 1040 300 C 980 298 975 212 1040 210Z"/>
            <path class="ink" pathLength="1" stroke-dasharray="1" stroke="#1c2333" stroke-width="5" d="M600 600 C 600 540 602 500 600 450 M574 476 L600 448 L626 476"/>
            <g fill="#1c2333" stroke="none" font-family="Inter Display, Inter" font-weight="700" font-size="40" font-style="italic" text-anchor="middle">
              <text class="lbl" x="600" y="144">Stage</text><text class="lbl" x="340" y="356" font-size="30">Sopranos</text><text class="lbl" x="580" y="356" font-size="30">Altos</text>
              <text class="lbl" x="820" y="356" font-size="30">Men</text><text class="lbl" x="1040" y="350" font-size="30" fill="#c0392b">Piano</text><text class="lbl" x="700" y="560" font-size="30">Audience</text></g>
          </svg>
          <div class="cursor k1" style="left:0;top:0;background:#9a62f5;color:#fff">Noah</div>
          <div class="cursor k2" style="left:0;top:0;background:#ff6554;color:#fff">Ella</div>
        </div>
        <div class="view v-mail">
          <div class="frow mute" style="height:66px;font-size:22px">Inbox · mira@${CHOIR}</div>
          ${mails.map((m, k) => `<div class="mrow m${k}"><i style="background:${m[4]}">${m[0]}</i><div><b>${m[1]}</b><small>${m[2]}</small></div><em>${m[3]}</em></div>`).join('')}
        </div>
        <div class="view v-dash">
          ${APPS.map((a, k) => `<div class="dtile" style="left:${50 + (k % 3) * 380}px;top:${120 + Math.floor(k / 3) * 196}px"><i style="background:${a.col}">${ico(a.icon)}</i><div><b>${a.name}</b><small>RUNNING</small></div></div>`).join('')}
        </div>
      </div>
    </div>`);

  rise(s.$('.headline'), s.t0 + 0.2); fade(s.$('.kicker'), s.t0 + 0.1);
  const T = (p) => cue('day', p).start;

  // ---- Part A: Lena's family ----
  fade(s.$('.w-fam'), s.t0 + 0.5);
  gsap.set(s.$$('.scr:not(.s-scan)'), { autoAlpha: 0 });
  gsap.set([s.$('.gran'), s.$('.linkchip'), s.$('.fam-orb'), s.$('.fam-lab'), s.$('.upflow')], { autoAlpha: 0 });
  tl.fromTo(s.$('.phone'), { autoAlpha: 0, y: 80 }, { autoAlpha: 1, y: 0, duration: 0.8 }, s.t0 + 0.3);
  tl.fromTo(s.$('.invite'), { autoAlpha: 0, y: 60, rotation: 5 }, { autoAlpha: 1, y: 0, rotation: -2, duration: 0.7, ease: 'back.out(1.4)' }, word('day', 'invite', 'invitation') - 0.3);
  // scanning
  tl.fromTo(s.$('.scanline'), { top: 0 }, { top: 212, duration: 0.9, yoyo: true, repeat: 3, ease: 'sine.inOut' }, word('day', 'passkey', 'scans') - 0.4);
  tl.to(s.$('.scanframe'), { borderColor: C.ok, duration: 0.2 }, word('day', 'passkey', 'code'));
  const scr = (from, to, at) => { tl.to(s.$(from), { autoAlpha: 0, duration: 0.3 }, at); tl.fromTo(s.$(to), { autoAlpha: 0, x: 40 }, { autoAlpha: 1, x: 0, duration: 0.4 }, at + 0.1); };
  scr('.s-scan', '.s-pass', word('day', 'passkey', 'phone') - 0.2);
  tl.fromTo(s.$('.sheetup'), { yPercent: 100 }, { yPercent: 0, duration: 0.5, ease: 'power3.out' }, word('day', 'passkey', 'phone'));
  tl.fromTo(s.$('.fpulse'), { scale: 1, opacity: 0.9 }, { scale: 1.45, opacity: 0, duration: 0.8, repeat: 1, ease: 'power2.out' }, word('day', 'passkey', 'creates'));
  pop(s.$('.sheetup .ok'), cue('day', 'passkey').end - 0.1, { duration: 0.4 });
  tl.to(s.$('.invite'), { autoAlpha: 0, y: 40, duration: 0.4 }, T('signin'));
  // one sign-in opens every app
  scr('.s-pass', '.s-home', T('signin') - 0.1);
  pop(s.$$('.ha'), word('day', 'signin', 'opens'), { stagger: 0.12, duration: 0.4 });
  // backup
  const tb = T('backup');
  scr('.s-home', '.s-photos', tb - 0.1);
  pop(s.$('.fam-orb'), tb + 0.3, { duration: 0.7 }); fade(s.$('.fam-lab'), tb + 0.6);
  fade(s.$('.upflow'), tb + 0.5); flow(s.$('.upflow'), tb + 0.5, T('grandma') + 0.6, 120);
  tl.fromTo(s.$$('.pgrid b'), { scale: 0 }, { scale: 1, duration: 0.25, stagger: 0.18, ease: 'back.out(3)' }, tb + 0.6);
  count(s.$('.pcount'), 128, tb + 0.6, 2.6);
  tl.fromTo(s.$('.fam-orb'), { boxShadow: '0 0 90px rgba(19,213,245,.55)' }, { boxShadow: '0 0 140px rgba(19,213,245,.9)', duration: 0.6, yoyo: true, repeat: 3, immediateRender: false }, tb + 1);
  // grandma's link
  tl.to([s.$('.fam-orb'), s.$('.fam-lab'), s.$('.upflow')], { autoAlpha: 0, duration: 0.4 }, word('day', 'grandma', 'link') - 0.2);
  tl.fromTo(s.$('.linkchip'), { autoAlpha: 0, x: 0, y: 0, scale: 0.6 }, { autoAlpha: 1, scale: 1, duration: 0.35 }, word('day', 'grandma', 'link') - 0.2);
  tl.to(s.$('.linkchip'), { x: 700, y: -320, duration: 0.8, ease: 'power2.inOut' }, word('day', 'grandma', 'link') + 0.25);
  tl.fromTo(s.$('.gran'), { autoAlpha: 0, y: 60, scale: 0.96 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.6 }, word('day', 'grandma', 'grandma', 1) - 0.3);
  tl.to(s.$('.linkchip'), { autoAlpha: 0, duration: 0.2 }, word('day', 'grandma', 'grandma', 1) - 0.1);
  pop(s.$$('.gph'), word('day', 'grandma', 'grandma', 1), { stagger: 0.06, duration: 0.4 });
  pop(s.$('.noacc'), word('day', 'grandma', 'opens'));

  // ---- Part B: the choir ----
  const tf = T('files');
  tl.to(s.$('.famA'), { autoAlpha: 0, x: -80, duration: 0.45, ease: 'power2.in' }, tf - 0.6);
  tl.to(s.$('.w-fam'), { autoAlpha: 0, duration: 0.3 }, tf - 0.6);
  fade(s.$('.w-choir'), tf - 0.2);
  gsap.set(s.$('.choirB'), { autoAlpha: 0 });
  tl.to(s.$('.choirB'), { autoAlpha: 1, duration: 0.01 }, tf - 0.3);
  slide(s.$('.rail'), tf - 0.3, -80);
  tl.fromTo(s.$('.cwin'), { autoAlpha: 0, y: 80, rotationX: 12, transformPerspective: 1800 }, { autoAlpha: 1, y: 0, rotationX: 0, duration: 0.8 }, tf - 0.25);
  fade(s.$$('.rail .app'), tf, { stagger: 0.06 });
  gsap.set(s.$$('.cwin .view'), { autoAlpha: 0 });
  gsap.set(s.$$('.urls span'), { autoAlpha: 0 });
  gsap.set(s.$$('.hl'), { autoAlpha: 0 });
  let prev = null;
  const show = (view, url, app, at) => {
    if (prev) { tl.to(s.$('.v-' + prev[0]), { autoAlpha: 0, x: -70, duration: 0.28, ease: 'power2.in' }, at - 0.05); tl.to(s.$('.u-' + prev[1]), { autoAlpha: 0, duration: 0.2 }, at); }
    tl.fromTo(s.$('.v-' + view), { autoAlpha: 0, x: 90 }, { autoAlpha: 1, x: 0, duration: 0.45 }, at + 0.2);
    tl.to(s.$('.u-' + url), { autoAlpha: 1, duration: 0.2 }, at + 0.2);
    if (app) {
      if (prev && prev[2] && prev[2] !== app) tl.to(s.$(`.a-${prev[2]} .hl`), { autoAlpha: 0, duration: 0.25 }, at);
      tl.to(s.$(`.a-${app} .hl`), { autoAlpha: 1, duration: 0.25 }, at);
      tl.fromTo(s.$(`.a-${app} i`), { scale: 1 }, { scale: 1.2, duration: 0.2, yoyo: true, repeat: 1, immediateRender: false }, at);
    } else if (prev && prev[2]) tl.to(s.$(`.a-${prev[2]} .hl`), { autoAlpha: 0, duration: 0.25 }, at);
    prev = [view, url, app];
  };
  // files, then the budget opened together
  show('files', 'files', 'files', tf - 0.2);
  slide(s.$$('.v-files .frow'), tf + 0.3, 40, { stagger: 0.08, duration: 0.4 });
  tl.fromTo(s.$$('.v-files .frow')[1], { color: '#eef4ff' }, { color: C.teal, duration: 0.3, yoyo: true, repeat: 1 }, word('day', 'files', 'sheet music'));
  fade(s.$('.fsel'), word('day', 'files', 'budget') - 0.4, { duration: 0.25 });
  const tsheet = word('day', 'files', 'together') - 0.3;
  show('sheet', 'sheet', 'files', tsheet);
  // cursors: Mira on "Piano tuning / spent", Ben on the total
  const cell = (row, col) => ({ x: 40 + [0, 0.44, 0.72][col] * 1120, y: 30 + 62 * (row + 1), w: [0.44, 0.28, 0.28][col] * 1120 });
  const cm = cell(3, 2), cb = cell(4, 2);
  tl.fromTo(s.$('.sm'), { autoAlpha: 0, left: cell(1, 2).x, top: cell(1, 2).y, width: cm.w, height: 62 }, { autoAlpha: 1, duration: 0.2 }, tsheet + 0.5);
  tl.to(s.$('.sm'), { left: cm.x, top: cm.y, duration: 0.5, ease: 'power2.inOut' }, tsheet + 0.9);
  tl.fromTo(s.$('.cm'), { autoAlpha: 0, left: cell(1, 2).x + cm.w - 30, top: cell(1, 2).y + 44 }, { autoAlpha: 1, duration: 0.2 }, tsheet + 0.5);
  tl.to(s.$('.cm'), { left: cm.x + cm.w - 30, top: cm.y + 44, duration: 0.5, ease: 'power2.inOut' }, tsheet + 0.9);
  tl.fromTo(s.$('.sb'), { autoAlpha: 0, left: cell(0, 1).x, top: cell(0, 1).y, width: cell(0, 1).w, height: 62 }, { autoAlpha: 1, duration: 0.2 }, tsheet + 0.7);
  tl.to(s.$('.sb'), { left: cb.x, top: cb.y, width: cb.w, duration: 0.6, ease: 'power2.inOut' }, tsheet + 1.5);
  tl.fromTo(s.$('.cb'), { autoAlpha: 0, left: cell(0, 1).x + 40, top: cell(0, 1).y + 44 }, { autoAlpha: 1, duration: 0.2 }, tsheet + 0.7);
  tl.to(s.$('.cb'), { left: cb.x + 40, top: cb.y + 44, duration: 0.6, ease: 'power2.inOut' }, tsheet + 1.5);
  // Mira enters the piano tuning; the total follows. A tiny counter makes it seekable both ways.
  const c3 = s.$('.c3'), tot = s.$('.tot2'), edit = { v: 0 };
  tl.fromTo(edit, { v: 0 }, { v: 1, duration: 0.01, onUpdate: () => { const on = edit.v > 0.5; c3.textContent = on ? '120' : '—'; tot.textContent = on ? '1,595' : '1,475'; } }, tsheet + 1.4);
  tl.fromTo([c3, tot], { backgroundColor: 'rgba(62,224,143,0)' }, { backgroundColor: 'rgba(62,224,143,.35)', duration: 0.3, yoyo: true, repeat: 1 }, tsheet + 1.4);
  // the call, with a guest
  const tc = T('call');
  show('call', 'call', 'call', tc);
  pop(s.$$('.vt:not(.vt3)'), tc + 0.3, { stagger: 0.1, duration: 0.45 });
  pop(s.$('.vt3'), word('day', 'call', 'guest') - 0.1, { duration: 0.5 });
  pop(s.$('.guestchip'), word('day', 'call', 'link') - 0.2);
  s.$$('.speak').forEach((r, k) => { gsap.set(r, { autoAlpha: 0 }); const on = tc + 0.8 + [0, 1.3, 99, 3.6][k]; if (on < 300) { tl.to(r, { autoAlpha: 1, duration: 0.15 }, on); tl.to(r, { autoAlpha: 0, duration: 0.15 }, on + 1.1); } });
  // the whiteboard
  const tw = T('board');
  show('board', 'board', 'board', tw);
  const inks = s.$$('.ink'), lbls = s.$$('.lbl');
  gsap.set(lbls, { autoAlpha: 0 });
  [0.4, 1.1, 2.0, 2.5].forEach((dt, k) => draw(inks[k], tw + dt, 0.7));
  [0.9, 1.6, 1.8, 2.0, 2.4, 2.9].forEach((dt, k) => fade(lbls[k], tw + dt, { duration: 0.25 }));
  tl.fromTo(s.$('.k1'), { x: 260, y: 220 }, { x: 900, y: 150, duration: 0.7, ease: 'power2.inOut' }, tw + 0.4);
  tl.to(s.$('.k1'), { x: 420, y: 420, duration: 0.8, ease: 'power2.inOut' }, tw + 1.2);
  tl.to(s.$('.k1'), { x: 900, y: 420, duration: 0.7, ease: 'power2.inOut' }, tw + 2.0);
  tl.fromTo(s.$('.k2'), { x: 1150, y: 120 }, { x: 1090, y: 300, duration: 0.8, ease: 'power2.inOut' }, tw + 1.6);
  tl.to(s.$('.k2'), { x: 640, y: 600, duration: 0.7, ease: 'power2.inOut' }, tw + 2.5);
  // mail at the community's own name
  const tm = T('mail');
  show('mail', 'mail', 'mail', tm);
  slide(s.$$('.v-mail .mrow:not(.m0)'), tm + 0.3, 40, { stagger: 0.08, duration: 0.4 });
  tl.fromTo(s.$('.m0'), { autoAlpha: 0, height: 0, backgroundColor: 'rgba(41,223,197,.3)' }, { autoAlpha: 1, height: 96, duration: 0.45, ease: 'back.out(1.4)' }, tm + 1.0);
  tl.to(s.$('.m0'), { backgroundColor: 'rgba(41,223,197,.08)', duration: 0.8 }, tm + 1.5);
  tl.fromTo(s.$('.v-mail .frow'), { color: '#93a8c9' }, { color: C.teal, duration: 0.4 }, word('day', 'mail', 'own name') - 0.2);
  // the dashboard
  const td = T('dash');
  show('dash', 'dash', null, td);
  pop(s.$$('.dtile'), td + 0.3, { stagger: 0.09, duration: 0.5 });
  pop(s.$('.sso'), word('day', 'dash', 'one sign-in') - 0.1);
  tl.to(s.$$('.hl'), { autoAlpha: 1, duration: 0.2, stagger: 0.12 }, word('day', 'dash', 'all your apps') - 0.2);
})();
