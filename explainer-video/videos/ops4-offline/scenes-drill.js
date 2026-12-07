// Episode 4, second half: the drill (doc/local-deployment.md, drilled
// 2026-12-03 on a VM with no route out) and the close of the series.

// ---- the drill ----
(() => {
  const s = scene('drill', `
    <div class="kicker">The drill</div>
    <div class="headline">Drilled, <em>with no route out</em></div>
    <div class="card stat4 i" style="left:120px"><b><i class="n">23</i><small>min</small></b><span>install from the stick</span>
      <small class="s">to 21 Applications Synced and Healthy</small></div>
    <div class="card stat4 r" style="left:1080px"><b><i class="n">7</i><small>min</small></b><span>restore the data</span>
      <small class="s">a 1.2 GB export</small></div>
    <div class="card member"><div class="face">I<span class="pk">${ico('finger')}</span></div>
      <div><b>A member signed in with the passkey they already had</b><small>every file, photo, album, share, calendar entry and contact read back unchanged</small></div>
      <div class="okc">${ico('check', 'stroke-width:3')}</div></div>
    <div class="rings4"><span class="chip" style="opacity:.5">Ring 0 → Ring 1 → Ring 2</span>${ico('wifioff', 'font-size:32px;color:var(--sun)')}
      <span>new versions arrive with</span><span class="chip" style="color:var(--sun);border-color:rgba(255,211,78,.6)">${ico('box')}the next bundle</span></div>`);
  fade(s.$('.kicker'), s.t0 + 0.1); rise(s.$('.headline'), s.t0 + 0.2);
  const ti = cue('drill', 'times').start;
  rise(s.$('.i'), word('drill', 'times', 'install') - 0.3);
  count(s.$('.i .n'), 23, word('drill', 'times', 'install'), 1.2);
  rise(s.$('.r'), word('drill', 'times', 'restoring') - 0.3);
  count(s.$('.r .n'), 7, word('drill', 'times', 'restoring'), 1.0);
  const pk = cue('drill', 'passkeys').start;
  rise(s.$('.member'), pk - 0.1);
  tl.fromTo(s.$('.member .pk'), { scale: 0 }, { scale: 1, duration: 0.4, ease: 'back.out(2.5)' }, word('drill', 'passkeys', 'passkeys') - 0.2);
  pop(s.$('.member .okc'), word('drill', 'passkeys', 'already'));
  const rg = cue('drill', 'rings').start;
  fade(s.$('.rings4'), rg);
  s.$$('.rings4 > *').forEach((e, k) => fade(e, (k < 2 ? word('drill', 'rings', 'leaves') : word('drill', 'rings', 'new versions')) + k * 0.15));
})();

// ---- close of the series ----
(() => {
  const s = scene('close', `
    <div class="stA">
      <div class="abs" style="left:0;right:0;top:120px;text-align:center;font:700 64px/1.1 var(--display)">SmallWorlds, <em style="font-style:normal;color:var(--teal)">from underneath</em></div>
      ${episodeTiles(300)}
      <div class="abs chips4" style="left:0;right:0;top:620px;display:flex;justify-content:center;gap:20px">
        <div class="chip proto" style="font-size:26px;padding:13px 22px;color:var(--sun);border-color:rgba(255,211,78,.6)">${ico('tool')} Still a prototype</div>
        <div class="chip os" style="font-size:26px;padding:13px 22px;color:var(--teal);border-color:rgba(41,223,197,.6)">${ico('code')} Open source</div>
        <div class="chip op" style="font-size:26px;padding:13px 22px;color:#cdbcf7;border-color:rgba(154,98,245,.7)">${ico('heart')} Better with every operator</div>
      </div>
      <div class="card repo4" style="left:460px;top:760px;width:1000px;padding:30px 36px;display:flex;align-items:center;gap:24px">
        ${ico('git', 'font-size:50px;color:var(--teal)')}<div><div class="mono" style="font-size:32px">github.com/smallworlds-project/smallworlds</div>
        <div class="hb" style="margin-top:10px;font:500 23px/1.3 var(--sans);color:var(--mute)">doc/ · the technical handbook</div></div></div>
    </div>
    <div class="stB">
      <div class="abs" style="left:0;right:0;top:110px;display:flex;justify-content:center"><div class="lg">${logoSvg(320, 'logo-ep4-close')}</div></div>
      <div class="abs wordmark wm" style="left:0;right:0;top:450px;text-align:center;font-size:132px">Small<b>Worlds</b></div>
      <div class="abs tagline tg" style="left:0;right:0;top:640px;text-align:center;font-size:56px;color:#fff">Every community in <em>control</em> of its digital world.</div>
      <div class="abs url mono" style="left:0;right:0;top:770px;text-align:center;font-size:32px;color:var(--mute)">github.com/smallworlds-project/smallworlds</div>
    </div>`);
  const T = (p) => cue('close', p).start;
  rise(s.$('.stA > .abs'), s.t0 + 0.1);
  s.$$('.ep').forEach((t, k) => rise(t, s.t0 + 0.4 + k * 0.12));
  tl.to(s.$$('.ep'), { borderColor: 'rgba(41,223,197,.6)', duration: 0.5 }, word('close', 'that', 'underneath') - 0.2);
  pop(s.$('.proto'), word('close', 'proto', 'prototype') - 0.3);
  pop(s.$('.os'), word('close', 'proto', 'open source') - 0.3);
  pop(s.$('.op'), word('close', 'proto', 'every operator') - 0.2);
  rise(s.$('.repo4'), word('close', 'repo', 'repository') - 0.4);
  fade(s.$('.repo4 .hb'), word('close', 'repo', 'handbook') - 0.3);
  // the tagline, as at the end of the overview
  const tg = T('tagline');
  tl.to(s.$('.stA'), { autoAlpha: 0, scale: 0.97, duration: 0.45, ease: 'power2.in' }, tg - 0.6);
  gsap.set(s.$('.stB'), { autoAlpha: 0 }); tl.to(s.$('.stB'), { autoAlpha: 1, duration: 0.01 }, tg - 0.15);
  const L = s.$('#logo-ep4-close');
  tl.fromTo(L.querySelector('.core'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.8, ease: 'back.out(1.8)' }, tg - 0.1);
  fade(L.querySelector('.halo'), tg, { duration: 1 });
  draw(L.querySelector('.orbit'), tg, 1.2);
  tl.fromTo(L.querySelectorAll('.w'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.5, stagger: 0.15, ease: 'back.out(2.4)' }, tg + 0.3);
  tl.fromTo(s.$('.lg'), { rotation: -10 }, { rotation: 8, duration: s.t1 - tg, ease: 'none' }, tg);
  rise(s.$('.wm'), tg);
  rise(s.$('.tg'), sent('close', 'tagline', 1) - 0.2, { duration: 0.9 });
  fade(s.$('.url'), sent('close', 'tagline', 1) + 1.2);
})();
