// What every YouTube Short shares: the captions burnt into the picture (most people
// watch without sound), the brand line and the end card. Load it after the scenes.

// The closing scene "end": logo, name, tagline and where to look.
function endCard(line = 'Watch the full tour on this channel') {
  const e = scene('end', `
    <div class="ctr" style="top:250px"><div class="lg">${logoSvg(430, 'logo-end')}</div></div>
    <div class="endmark abs" style="left:0;width:1080px;top:730px">Small<b>Worlds</b></div>
    <div class="abs tg" style="left:110px;width:860px;top:915px;text-align:center;font:600 52px/1.22 var(--display);color:#cfe0fb">Every community in <span style="color:var(--teal)">control</span> of its digital world.</div>
    <div class="ctr more" style="top:1095px"><div class="bigchip" style="font-size:36px;padding:22px 32px;color:var(--sun)">${ico('video')}<span style="color:#fff">${line}</span></div></div>
    <div class="abs proto" style="left:0;width:1080px;top:1225px;text-align:center;font:600 38px/1.45 var(--sans);color:#fff">Your server. Your rules. Your responsibility.<br><span style="font-size:32px;font-weight:500;color:var(--mute)">Open source · a young project</span></div>`);
  const t = e.t0, L = e.$('#logo-end');
  tl.fromTo(L.querySelector('.core'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.6, ease: 'back.out(1.8)' }, t);
  draw(L.querySelector('.orbit'), t + 0.1, 1);
  tl.fromTo(L.querySelectorAll('.w'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.45, stagger: 0.12, ease: 'back.out(2.4)' }, t + 0.35);
  tl.fromTo(e.$('.lg'), { rotation: -10 }, { rotation: 8, duration: e.t1 - t, ease: 'none' }, t);
  rise(e.$('.endmark'), t + 0.2);
  rise(e.$('.tg'), sent('end', 'tagline', 1) - 0.2);
  pop(e.$('.more'), word('end', 'tagline', 'control'));
  fade(e.$('.proto'), word('end', 'tagline', 'digital'));
}

// The closing scene of a Short that asks people to try it: the two commands.
// `at` is the time at which the commands type themselves in.
function tryCard(at) {
  const e = scene('end', `
    <div class="ctr" style="top:215px"><div class="lg">${logoSvg(300, 'logo-end')}</div></div>
    <div class="endmark abs" style="left:0;width:1080px;top:545px;font-size:126px">Small<b>Worlds</b></div>
    <div class="abs term" style="left:70px;top:745px;width:940px"><div class="tbar"><i></i><i></i><i></i></div>
      <p><u>$</u> <span class="c1"></span></p><p><u>$</u> <span class="c2"></span></p></div>
    <div class="ctr gh" style="top:1075px"><div class="bigchip mono" style="font-size:32px;padding:22px 30px;color:var(--teal);background:#04122b">${ico('git')}<span style="color:#fff">github.com/smallworlds-project/smallworlds</span></div></div>
    <div class="abs proto" style="left:0;width:1080px;top:1210px;text-align:center;font:600 38px/1.45 var(--sans);color:#fff">Your server. Your rules. Your responsibility.<br><span style="font-size:32px;font-weight:500;color:var(--mute)">Open source · a young project</span></div>`);
  const t = e.t0, L = e.$('#logo-end');
  tl.fromTo(L.querySelector('.core'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.5, ease: 'back.out(1.8)' }, t);
  draw(L.querySelector('.orbit'), t + 0.1, 0.8);
  tl.fromTo(L.querySelectorAll('.w'), { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.4, stagger: 0.1, ease: 'back.out(2.4)' }, t + 0.3);
  tl.fromTo(e.$('.lg'), { rotation: -10 }, { rotation: 8, duration: e.t1 - t, ease: 'none' }, t);
  rise(e.$('.endmark'), t + 0.15, { duration: 0.5 });
  rise(e.$('.term'), t + 0.45, { duration: 0.5 });
  type(e.$('.c1'), 'git clone …/smallworlds', t + 0.8, 0.8);
  type(e.$('.c2'), './smallworlds-setup', t + 1.75, 0.7);
  pop(e.$('.gh'), t + 2.2); fade(e.$('.proto'), t + 2.5);
}

// A phone showing pictures of real pages (430 CSS pixels wide), one after the other.
// show(name, at) cuts to an image, pan(name, y, at, dur) scrolls it: y in its own pixels, 0 to 1.
function phoneShots(s, { left, top, width, height, dir = 'shots', images }) {
  const el = document.createElement('div');
  el.className = 'phoneframe'; el.style.cssText = `left:${left}px;top:${top}px;width:${width}px;height:${height}px;overflow:hidden`;
  const h = height - 26, w = width - 26;
  el.innerHTML = images.map((n) => `<img class="p-${n}" src="${dir}/${n}.png" alt="" style="position:absolute;left:0;top:0;width:${w}px;visibility:hidden">`).join('');
  s.el.appendChild(el);
  const img = (n) => el.querySelector('.p-' + n);
  let cur = null;
  return { el, img,
    show(n, at, o = {}) { if (at <= 0) gsap.set(img(n), { visibility: 'visible' }); else tl.set(img(n), { visibility: 'visible', zIndex: ++this.z }, at); if (cur && o.x !== 0) tl.fromTo(img(n), { x: w }, { x: 0, duration: 0.35, ease: 'power3.out' }, at); cur = n; },
    z: 1,
    pan(n, k, at, dur, from = 0, ease = 'power1.inOut') { const i = img(n), max = () => Math.min(0, h - w * i.naturalHeight / i.naturalWidth); tl.fromTo(i, { y: () => from * max() }, { y: () => k * max(), duration: dur, ease, immediateRender: false }, at); } };
}

// Captions: a few words at a time, the spoken one highlighted. The end card shows
// its line itself, so it has none.
(() => {
  const box = document.createElement('div'); box.id = 'captions'; stage.appendChild(box);
  const MAX = 30;
  for (const c of PLAN.cues) {
    if (c.scene === 'end') continue;
    for (const s of c.sents) {
      const ws = s.text.split(' ');
      const at = []; let n = 0;
      for (const w of ws) { at.push(s.start + (s.end - s.start) * (n / s.text.length)); n += w.length + 1; }
      // Split evenly rather than leave one word alone at the end.
      const parts = Math.ceil(s.text.length / MAX), target = s.text.length / parts;
      const groups = [[]]; let len = 0;
      ws.forEach((w, i) => {
        const prev = ws[i - 1] || '';
        if (i && groups.length < parts && (len + w.length / 2 > target || (/[,:]$/.test(prev) && len > target * 0.6))) { groups.push([]); len = 0; }
        groups[groups.length - 1].push(i); len += w.length + 1;
      });
      groups.forEach((g, k) => {
        const el = document.createElement('div'); el.className = 'cap';
        el.innerHTML = `<p>${g.map((i) => `<span>${ws[i]}</span>`).join(' ')}</p>`;
        box.appendChild(el);
        const a = k ? at[g[0]] : s.start, b = groups[k + 1] ? at[groups[k + 1][0]] : s.end + 0.18;
        tl.set(el, { visibility: 'visible' }, Math.max(0, a - 0.04));
        tl.set(el, { visibility: 'hidden' }, b - 0.04);
        [...el.querySelectorAll('span')].forEach((sp, j) => {
          tl.set(sp, { color: '#ffd34e' }, at[g[j]]);
          const off = j + 1 < g.length ? at[g[j + 1]] : b;
          tl.set(sp, { color: '#ffffff' }, off);
        });
      });
    }
  }
  const brand = document.createElement('div'); brand.id = 'sbrand';
  brand.innerHTML = `${logoSvg(54, 'logo-brand')}SmallWorlds`;
  stage.appendChild(brand);
  tl.to(brand, { autoAlpha: 0, duration: 0.3 }, PLAN.scenes.end.start - 0.2);
})();
