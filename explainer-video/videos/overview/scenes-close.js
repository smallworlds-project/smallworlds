// Scene 8 "close": a young project that grows, one person per world, help welcome,
// the operator series, then the tagline.
(() => {
  const eps = ['How it is built and installed', 'Members, data and safety', 'Updates you decide on', 'A community without internet'];
  const worlds = [[90, 120, 54, '#ff6554'], [640, 60, 42, '#ffd34e'], [700, 560, 60, '#9a62f5'], [40, 600, 38, '#3ee08f'], [380, 700, 46, '#13d5f5'], [560, 300, 30, '#29dfc5']];
  const e = scene('close', `
    <div class="stA">
      <div class="abs lgw" style="left:140px;top:230px;width:740px;height:740px">
        <div class="abs" style="left:110px;top:110px">${logoSvg(520, 'logo-close1')}</div>
        ${worlds.map(([x, y, r, c]) => `<div class="abs sw" style="left:${x}px;top:${y}px;width:${r}px;height:${r}px;border-radius:50%;background:${c};box-shadow:0 0 30px ${c}"></div>`).join('')}
      </div>
      <div class="abs" style="left:980px;top:250px;width:820px">
        <div class="chip proto" style="font-size:28px;padding:14px 24px;color:var(--sun);border-color:rgba(255,211,78,.6)">${ico('box')} Still a prototype · growing fast</div>
        <div class="card op" style="position:relative;margin-top:28px;padding:26px 30px;display:flex;gap:24px;align-items:center">
          <div style="position:relative;width:100px;height:100px;border-radius:50%;background:var(--teal);color:#071d3b;display:grid;place-items:center;font-size:56px;flex:none">${ico('user')}
            <div class="abs" style="right:-10px;bottom:-6px;width:46px;height:46px;border-radius:50%;background:var(--sun);display:grid;place-items:center;font-size:26px">${ico('tool')}</div></div>
          <div><b style="font:800 30px/1.15 var(--display)">One person looks after each world</b><div class="mute" style="font:500 22px/1.35 var(--sans);margin-top:8px">and the tools keep that job light</div></div>
        </div>
        <div style="display:flex;gap:16px;margin-top:28px">
          <div class="chip os" style="font-size:26px;padding:13px 22px;color:var(--teal);border-color:rgba(41,223,197,.6)">${ico('code')} Open source</div>
          <div class="chip hw" style="font-size:26px;padding:13px 22px;color:#cdbcf7;border-color:rgba(154,98,245,.7)">${ico('heart')} Everyone welcome to help</div>
        </div>
        <div class="card series" style="position:relative;margin-top:28px;width:820px">
          <small>Next · for operators</small><h4>Operating a SmallWorlds cluster</h4>
          <ol>${eps.map((t) => `<li>${t}</li>`).join('')}</ol>
        </div>
      </div>
    </div>
    <div class="stB">
      <div class="abs" style="left:0;right:0;top:110px;display:flex;justify-content:center"><div class="lg">${logoSvg(320, 'logo-close2')}</div></div>
      <div class="abs wordmark wm" style="left:0;right:0;top:450px;text-align:center;font-size:132px">Small<b>Worlds</b></div>
      <div class="abs tagline tg" style="left:0;right:0;top:640px;text-align:center;font-size:56px;color:#fff">Every community in <em>control</em> of its digital world.</div>
      <div class="abs url mono" style="left:0;right:0;top:770px;text-align:center;font-size:32px;color:var(--mute)">github.com/smallworlds-project/smallworlds</div>
    </div>`);

  const T = (p) => cue('close', p).start;
  const L = e.$('#logo-close1');
  tl.fromTo(L.querySelector('.core'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.8, ease: 'back.out(1.8)' }, e.t0 + 0.15);
  fade(L.querySelector('.halo'), e.t0 + 0.2, { duration: 1 });
  draw(L.querySelector('.orbit'), e.t0 + 0.25, 1.2);
  tl.fromTo(L.querySelectorAll('.w'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.5, stagger: 0.15, ease: 'back.out(2.4)' }, e.t0 + 0.5);
  tl.fromTo(e.$('.lgw'), { rotation: -6 }, { rotation: 6, duration: T('tagline') - e.t0, ease: 'none' }, e.t0);
  pop(e.$('.proto'), word('close', 'prototype', 'prototype') - 0.2);
  pop(e.$$('.sw'), word('close', 'prototype', 'growing') - 0.2, { stagger: 0.18, duration: 0.5 });
  slide(e.$('.op'), T('person') - 0.1, 70);
  pop(e.$('.os'), word('close', 'help', 'open source') - 0.2);
  pop(e.$('.hw'), word('close', 'help', 'welcome') - 0.3);
  slide(e.$('.series'), T('series') - 0.1, 70);
  fade(e.$$('.series li'), word('close', 'series', 'operator series') - 0.2, { stagger: 0.25 });
  // the tagline
  const tg = T('tagline');
  tl.to(e.$('.stA'), { autoAlpha: 0, scale: 0.97, duration: 0.45, ease: 'power2.in' }, tg - 0.6);
  gsap.set(e.$('.stB'), { autoAlpha: 0 }); tl.to(e.$('.stB'), { autoAlpha: 1, duration: 0.01 }, tg - 0.15);
  const L2 = e.$('#logo-close2');
  tl.fromTo(L2.querySelector('.core'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.8, ease: 'back.out(1.8)' }, tg - 0.1);
  fade(L2.querySelector('.halo'), tg, { duration: 1 });
  tl.fromTo(L2.querySelector('.halo'), { scale: 0.9, transformOrigin: '50% 50%' }, { scale: 1.3, duration: 2, yoyo: true, repeat: 2, ease: 'sine.inOut' }, tg);
  draw(L2.querySelector('.orbit'), tg, 1.2);
  tl.fromTo(L2.querySelectorAll('.w'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.5, stagger: 0.15, ease: 'back.out(2.4)' }, tg + 0.3);
  tl.fromTo(e.$('.lg'), { rotation: -10 }, { rotation: 8, duration: e.t1 - tg, ease: 'none' }, tg);
  rise(e.$('.wm'), tg);
  rise(e.$('.tg'), sent('close', 'tagline', 1) - 0.2, { duration: 0.9 });
  fade(e.$('.url'), sent('close', 'tagline', 1) + 1.2);
})();
