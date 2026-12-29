// Episode 2, second half: data and backups, the network, and the pointer to
// episode 3. Stylized: these are concepts, not screens.

// ---- data and backups ----
(() => {
  const days = ['Thu', 'Fri', 'Sat', 'Sun', 'Mon', 'Tue', 'Wed'];
  const s = scene('data', `
    <div class="kicker">Data and backups</div>
    <div class="headline">Kept, copied, <em>and tried out</em></div>
    <div class="card week">
      <h4>${ico('db')}Every application database</h4>
      <div class="legend"><span><i style="background:var(--sun)"></i>full backup, every night</span><span><i style="background:var(--cyan)"></i>every change in between</span></div>
      <div class="days">${days.map((d, k) => `<div class="d" style="left:${k * (100 / 7)}%;width:${100 / 7}%">${d}</div><div class="base" style="left:${k * (100 / 7) + 2}%"></div>`).join('')}
        <div class="wal"></div><div class="scrub"><span>restore to Tue 14:37</span></div></div>
    </div>
    <div class="lower">
      <div class="src s0" style="top:650px">${ico('layers')}Cluster resources</div>
      <div class="src s1" style="top:740px">${ico('folder')}File volumes</div>
      <div class="src s2" style="top:830px">${ico('box')}Buckets</div>
      <div class="card dest d1" style="left:760px;top:650px">${ico('db', '').replace('class="ico"', 'class="ico big"')}<h4>The backup store</h4><small>a separate store, every night</small></div>
      <div class="card dest d2" style="left:1420px;top:650px">${ico('cloud').replace('class="ico"', 'class="ico big"')}<h4>A second place</h4><small>at a storage provider you choose, set up once by you</small></div>
      <svg class="abs" style="left:0;top:0;overflow:visible" width="1920" height="1080">
        ${[687, 777, 867].map((y, k) => `<path class="ar a${k}" d="M520 ${y} C 640 ${y}, 640 770, 752 770" fill="none" stroke="rgba(255,211,78,.75)" stroke-width="4" stroke-dasharray="10 9"/>`).join('')}
        <path class="ar2" d="M1140 770 L1412 770" fill="none" stroke="rgba(19,213,245,.8)" stroke-width="5" stroke-dasharray="12 10"/>
      </svg>
      <div class="secretchip rep" style="left:1170px;top:730px;color:var(--cyan)">replicator</div>
    </div>
    <div class="nas">
      <div class="card dest n1" style="left:120px;top:650px">${ico('cloud').replace('class="ico"', 'class="ico big"')}<h4>Your storage provider</h4><small>the live files and database backups</small></div>
      <div class="card dest n2" style="left:1420px;top:650px">${ico('home').replace('class="ico"', 'class="ico big"')}<h4>Your NAS at home</h4><small>encrypted, with every earlier version</small></div>
      <svg class="abs" style="left:0;top:0;overflow:visible" width="1920" height="1080"><path class="np" d="M508 770 L1412 770" fill="none" stroke="rgba(41,223,197,.8)" stroke-width="5" stroke-dasharray="12 10"/></svg>
      <div class="secretchip nc1" style="left:790px;top:715px;color:var(--teal)">the NAS pulls, every day</div>
      <div class="secretchip nc2" style="left:790px;top:800px;color:#ffd0c9">no way in from the cluster</div>
    </div>
    <div class="upd">
      <div class="gatecard uc" style="left:120px;top:330px">${ico('sync', 'color:var(--violet)')}Photos 2.3 → 2.4</div>
      <div class="gatecard g1" style="left:760px;top:320px;height:84px">${ico('db', 'color:var(--sun)')}<span class="gl">Backup first</span></div>
      <div class="gatecard ap" style="left:1460px;top:330px">${ico('photo', 'color:var(--cyan)')}Photos</div>
      <div class="verdict v1" style="left:1104px;top:338px;background:var(--ok)">${ico('check')}</div>
      <div class="verdict v2" style="left:1104px;top:338px;background:var(--coral)">${ico('clock')}</div>
      <div class="secretchip wait" style="left:760px;top:420px;color:#ffd0c9">backup failed: the update waits</div>
    </div>
    <div class="pods">
      <div class="card dest home" style="left:1420px;top:520px;height:200px">${ico('home').replace('class="ico"', 'class="ico big"')}<h4>At home</h4><small>append-only: pulls, never deletes</small></div>
      <div class="gatecard pd" style="left:120px;top:560px">${ico('user', 'color:var(--teal)')}A member's own photos</div>
      <svg class="abs" style="left:0;top:0;overflow:visible" width="1920" height="1080"><path class="pp" d="M520 595 C 900 595, 1100 615, 1412 615" fill="none" stroke="rgba(41,223,197,.8)" stroke-width="5" stroke-dasharray="12 10"/></svg>
    </div>
    <div class="term2 drill" style="left:120px;top:770px;width:1680px">
      <div><span class="p">$</span> ./admin-tools/restore-drill.sh all</div>
      <div class="ok r1">✓ Photos and Files: databases and files deleted, restored from the backup store</div>
      <div class="ok r2">✓ every user's bytes and metadata checked in both apps</div>
    </div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const wal = cue('data', 'wal').start;
  rise(s.$('.week'), wal - 0.2);
  fade(s.$('.legend'), wal + 0.6);
  s.$$('.base').forEach((b, k) => pop(b, word('data', 'wal', 'full') + k * 0.12));
  tl.fromTo(s.$('.wal'), { scaleX: 0 }, { scaleX: 1, duration: 2.4, ease: 'none' }, word('data', 'wal', 'change'));
  const any = word('data', 'wal', 'any moment');
  tl.fromTo(s.$('.scrub'), { autoAlpha: 0, left: '99%' }, { autoAlpha: 1, left: '78%', duration: 1.4, ease: 'power2.inOut' }, any - 0.3);
  // Nightly copies to the backup store, then on to a second place.
  const ni = cue('data', 'nightly').start;
  s.$$('.src').forEach((e, k) => slide(e, ni + k * 0.5, -60));
  rise(s.$('.d1'), word('data', 'nightly', 'separate') - 0.3);
  s.$$('.ar').forEach((a, k) => { fade(a, ni + 0.4 + k * 0.5); flow(a, ni + 0.4, cue('data', 'preupdate').start, 40); });
  const of = cue('data', 'offsite').start;
  rise(s.$('.d2'), word('data', 'offsite', 'second') - 0.2);
  fade(s.$('.ar2'), of + 0.3); flow(s.$('.ar2'), of + 0.3, cue('data', 'preupdate').start, 40);
  fade(s.$('.rep'), word('data', 'offsite', 'replicator'));
  // The Operator's own NAS (doc/storage-and-backup.md §10) pulls from the provider.
  const na = cue('data', 'nas').start;
  hide(s.$('.lower'), na - 0.35);
  rise(s.$('.n1'), na); rise(s.$('.n2'), word('data', 'nas', 'your own') - 0.2);
  fade(s.$('.np'), word('data', 'nas', 'pull') - 0.2); flow(s.$('.np'), word('data', 'nas', 'pull') - 0.2, cue('data', 'preupdate').start, 40);
  fade(s.$('.nc1'), word('data', 'nas', 'pull')); fade(s.$('.nc2'), word('data', 'nasown', 'cluster') - 0.2);
  const pu = cue('data', 'preupdate').start;
  hide([s.$('.week'), s.$('.nas')], pu - 0.4);
  // Before an update: a backup, then the update passes; a failed backup holds it.
  const uc = s.$('.uc');
  pop(uc, pu); pop(s.$('.g1'), pu + 0.3); pop(s.$('.ap'), pu + 0.5);
  const fresh = word('data', 'preupdate', 'fresh');
  tl.to(uc, { x: 300, duration: 0.8, ease: 'power2.inOut' }, pu + 0.6);
  tl.to(s.$('.g1'), { borderColor: C.sun, boxShadow: '0 0 40px rgba(255,211,78,.4)', duration: 0.3 }, fresh);
  pop(s.$('.v1'), fresh + 0.4);
  tl.to(uc, { x: 1080, duration: 0.8, ease: 'power2.inOut' }, fresh + 0.7);
  tl.to(uc, { autoAlpha: 0, duration: 0.25 }, fresh + 1.5);
  tl.to(s.$('.ap'), { borderColor: C.ok, duration: 0.3 }, fresh + 1.5);
  const fails = sent('data', 'preupdate', 1);
  hide(s.$('.v1'), fails - 0.3);
  tl.set(uc, { x: 0, autoAlpha: 1 }, fails - 0.25);
  tl.to(uc, { x: 300, duration: 0.8, ease: 'power2.inOut' }, fails);
  tl.to(s.$('.g1'), { borderColor: C.coral, boxShadow: '0 0 40px rgba(255,101,84,.4)', duration: 0.3 }, fails + 0.5);
  pop(s.$('.v2'), fails + 0.6);
  fade(s.$('.wait'), fails + 0.8);
  tl.to(uc, { x: 280, duration: 0.2, yoyo: true, repeat: 3 }, fails + 0.9);
  // Pods, and the drill.
  const po = cue('data', 'pods').start;
  pop(s.$('.pd'), po); rise(s.$('.home'), word('data', 'pods', 'device') - 0.3);
  fade(s.$('.pp'), po + 0.6); flow(s.$('.pp'), po + 0.6, s.t1, 50);
  const dr = cue('data', 'drilled').start;
  rise(s.$('.drill'), dr - 0.1);
  fade(s.$('.r1'), word('data', 'drilled', 'throwaway'));
  fade(s.$('.r2'), word('data', 'drilled', 'script'));
})();

// ---- the network ----
(() => {
  const s = scene('net', `
    <div class="kicker">The network</div>
    <div class="headline">Who can <em>reach what</em></div>
    <div class="card who2 wg" style="top:380px">${ico('link', 'color:var(--sun)')}<div><b>Guests</b><small>a share link, a call</small></div></div>
    <div class="card who2 wm" style="top:550px">${ico('people', 'color:var(--teal)')}<div><b>Members</b><small>their own devices</small></div></div>
    <div class="card who2 wo" style="top:720px">${ico('laptop', 'color:var(--violet)')}<div><b>You, the operator</b><small>your own computer</small></div></div>
    <div class="toggle tg" style="left:440px;top:530px"><i></i></div>
    <div class="gw gm" style="top:593px">${ico('net')}member<br>gateway</div>
    <div class="gw go" style="top:763px">${ico('net')}private<br>gateway</div>
    <div class="card traefik"><h4>${ico('shield')}Traefik</h4>
      <div class="door dp" style="top:80px"><b>${ico('globe', 'color:var(--sun)')}public</b><small>:443 · for guests</small></div>
      <div class="door dm" style="top:250px"><b>${ico('people', 'color:var(--teal)')}members</b><small>:9444 · members only</small></div>
      <div class="door do" style="top:420px"><b>${ico('lock', 'color:var(--violet)')}operators</b><small>:9443 · operators only</small></div>
    </div>
    <svg class="abs" style="left:0;top:0;overflow:visible" width="1920" height="1080">
      <path class="ln lg" d="M540 455 L806 455" fill="none" stroke="#ffd34e" stroke-width="5" stroke-dasharray="12 10"/>
      <path class="ln lm" d="M540 625 L570 625 M740 625 L806 625" fill="none" stroke="#29dfc5" stroke-width="5" stroke-dasharray="12 10"/>
      <path class="ln lo" d="M540 795 L570 795 M740 795 L806 795" fill="none" stroke="#9a62f5" stroke-width="5" stroke-dasharray="12 10"/>
    </svg>
    <div class="appside ag" style="top:380px">${['Shared albums and files', 'Calls with guests'].map((t) => `<span class="chip" style="margin:0 10px 12px 0">${ico('link')}${t}</span>`).join('')}</div>
    <div class="card pairs hs"><h4>${ico('net', 'color:var(--violet);vertical-align:-6px;margin-right:10px')}Your private network</h4>
      <div class="r">${ico('server', 'color:var(--violet)')}Headscale, its control server, runs in the cluster</div>
      <div class="r">${ico('laptop', 'color:var(--violet)')}your computer and the node join it</div></div>
    <div class="card pairs mn"><h4>${ico('people', 'color:var(--teal);vertical-align:-6px;margin-right:10px')}The Member Network</h4>
      <div class="r">${ico('check', 'color:var(--ok)')}a second, separate network, for members' devices</div>
      <div class="r">${ico('link', 'color:var(--sun)')}share links and calls stay public</div></div>
    <div class="card pairs pr"><h4>Every operator interface, twice</h4>
      <div class="r">${ico('check', 'color:var(--ok)')}one route through the private network</div>
      <div class="r">${ico('check', 'color:var(--ok)')}one for the home network only</div>
      <div class="r" style="color:#ffd0c9">${ico('eyeoff', 'color:var(--coral)')}none on the internet</div></div>
    <div class="edge ed" style="top:680px">${[['spark', 'rate limits at the edge'], ['shield', 'security headers'], ['db', 'each database answers only its app'], ['lock', 'a firewall on the node']].map(([i, t]) => `<span class="chip">${ico(i)}${t}</span>`).join('')}</div>
    <div class="notdone"><h4>Handbook · Not done yet</h4><p>Behavioural IP banning (CrowdSec or similar)</p><p>Pod security contexts</p><p>Default-deny network policies everywhere</p><p>A pending-reboot alert</p></div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const de = cue('net', 'decides').start;
  [s.$('.wg'), s.$('.wm'), s.$('.wo')].forEach((w, k) => slide(w, de + 0.3 + k * 0.25, -60));
  const th = cue('net', 'three').start;
  rise(s.$('.traefik'), th - 0.1);
  s.$$('.door').forEach((d, k) => pop(d, word('net', 'three', 'three') + k * 0.25));
  const glow = (d, c, at) => tl.fromTo(d, { borderColor: 'rgba(255,255,255,.14)' }, { borderColor: c, boxShadow: `0 0 36px ${c}55`, duration: 0.4, immediateRender: false }, at);
  const pu = cue('net', 'public').start;
  fade(s.$('.lg'), pu); flow(s.$('.lg'), pu, s.t1, 40); glow(s.$('.dp'), '#ffd34e', pu + 0.2);
  fade(s.$('.ag'), pu + 0.4);
  const op = cue('net', 'operators').start;
  hide(s.$('.ag'), op - 0.3);
  pop(s.$('.go'), word('net', 'operators', 'gateway') - 0.4);
  fade(s.$('.lo'), word('net', 'operators', 'gateway')); flow(s.$('.lo'), word('net', 'operators', 'gateway'), s.t1, 40);
  glow(s.$('.do'), '#9a62f5', word('net', 'operators', 'gateway') + 0.3);
  rise(s.$('.hs'), word('net', 'operators', 'Tailscale') - 0.4);
  const mb = cue('net', 'members').start;
  hide(s.$('.hs'), mb - 0.3);
  fade(s.$('.tg'), mb);
  tl.to(s.$('.tg'), { backgroundColor: C.teal, duration: 0.3 }, mb + 0.7);
  tl.to(s.$('.tg i'), { x: 34, duration: 0.3 }, mb + 0.7);
  pop(s.$('.gm'), mb + 1.1);
  fade(s.$('.lm'), mb + 1.4); flow(s.$('.lm'), mb + 1.4, s.t1, 40);
  glow(s.$('.dm'), '#29dfc5', mb + 1.6);
  rise(s.$('.mn'), word('net', 'members', 'second') - 0.3);
  const pa = cue('net', 'pairs').start;
  hide(s.$('.mn'), pa - 0.3);
  rise(s.$('.pr'), pa);
  s.$$('.pr .r').forEach((r, k) => fade(r, word('net', 'pairs', ['private', 'home', 'internet'][k]) - 0.2));
  const ed = cue('net', 'edge').start;
  s.$$('.ed .chip').forEach((c, k) => pop(c, word('net', 'edge', ['rate', 'headers', 'databases', 'firewall'][k]) - 0.2));
  const on = cue('net', 'open').start;
  hide([s.$('.pr'), s.$('.ed')], on - 0.3);
  tl.fromTo(s.$('.notdone'), { autoAlpha: 0, rotation: -4, y: 40 }, { autoAlpha: 1, rotation: -1.5, y: 0, duration: 0.7 }, on);
})();

// ---- next episode ----
(() => {
  const s = scene('outro', `${nextCard(3)}`);
  pop(s.$('.nextcard'), cue('outro', 'next').start - 0.2);
})();
