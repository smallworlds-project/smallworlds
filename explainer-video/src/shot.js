// Real screenshots in a browser window, with a camera that frames parts of them.
//
// The images and the boxes of their parts come from capture/*.mjs: window.SHOTS
// holds, per image, its page size and the boxes [x, y, w, h] (CSS pixels of the
// page) of the selectors the capture recorded. Framing by box means a
// recaptured screen still lands on the right part.
//
//   const w = shotWin(s, { left, top, width, height, url, dir: 'shots' });   // or phone: true
//   w.show('wizard-2-hetzner', at, w.box('wizard-2-hetzner', '#check-hetzner'));
//   w.move('wizard-2-hetzner', rect, at, dur);  w.mark('wizard-2-hetzner', rect, at, until);
function shotWin(s, { left, top, width, height, url, dir, phone = false }) {
  const el = document.createElement('div');
  el.className = phone ? 'shotwin phone' : 'win shotwin';
  el.style.cssText = `left:${left}px;top:${top}px;width:${width}px;height:${height}px`;
  el.innerHTML = phone ? '<div class="view"></div>' : `<div class="bar"><i></i><i></i><i></i><span>${url}</span></div><div class="view"></div>`;
  s.el.appendChild(el);
  const view = el.querySelector('.view');
  // A phone is a bezel around the screen; a browser window has its address bar.
  const vw = phone ? width - 24 : width, vh = phone ? height - 24 : height - 54;
  const layers = {};
  const info = (name) => {
    const i = window.SHOTS && window.SHOTS[name];
    if (!i) throw new Error(`no captured image ${name}`);
    return i;
  };
  const layer = (name) => {
    if (!layers[name]) {
      const [w, h] = info(name).size;
      const l = document.createElement('div');
      l.className = 'layer';
      l.style.cssText = `width:${w}px;height:${h}px`;
      l.innerHTML = `<img src="${dir}/${name}.png" style="width:${w}px;height:${h}px" alt="">`;
      view.appendChild(l);
      tl.set(l, { autoAlpha: 0 }, 0);
      layers[name] = l;
    }
    return layers[name];
  };
  // The box of a recorded part; several parts or boxes are joined.
  const box = (name, q, k = 0) => {
    const all = info(name).spots[q];
    if (!all) throw new Error(`no part ${q} in ${name}`);
    return k === 'all' ? join(...all) : all[k];
  };
  const join = (...rs) => {
    const x = Math.min(...rs.map((r) => r[0])), y = Math.min(...rs.map((r) => r[1]));
    return [x, y, Math.max(...rs.map((r) => r[0] + r[2])) - x, Math.max(...rs.map((r) => r[1] + r[3])) - y];
  };
  // The camera that fits a box (plus padding) into the window, centred, and
  // never shows past the page's left, right or top edge.
  const cam = (name, r, pad = 28) => {
    const [pw, ph] = info(name).size;
    const [x, y, w, h] = r;
    const sc = Math.min(vw / (w + 2 * pad), vh / (h + 2 * pad), 2.6);
    let tx = vw / 2 - (x + w / 2) * sc, ty = vh / 2 - (y + h / 2) * sc;
    tx = Math.min(0, Math.max(vw - pw * sc, tx));
    ty = Math.min(0, Math.max(Math.min(0, vh - ph * sc), ty));
    return { x: tx, y: ty, scale: sc };
  };
  let current = null;
  return {
    el, box, join,
    // Cut (or cross-fade) to an image, already framed on a box.
    show(name, at, r, fadeIn = 0.45, pad = 28) {
      const l = layer(name);
      tl.set(l, { ...cam(name, r || [0, 0, ...info(name).size], pad) }, at);
      tl.to(l, { autoAlpha: 1, duration: fadeIn, ease: 'power1.out' }, at);
      if (current && current !== l) tl.to(current, { autoAlpha: 0, duration: fadeIn, ease: 'power1.in' }, at + 0.05);
      current = l;
    },
    // Glide the camera to a box.
    move(name, r, at, dur = 1.1) {
      tl.to(layer(name), { ...cam(name, r), duration: dur, ease: 'power2.inOut' }, at);
    },
    // A glowing frame around a box, from at until until.
    mark(name, r, at, until, pad = 8) {
      const m = document.createElement('div');
      m.className = 'mark';
      m.style.cssText = `left:${r[0] - pad}px;top:${r[1] - pad}px;width:${r[2] + 2 * pad}px;height:${r[3] + 2 * pad}px`;
      layer(name).appendChild(m);
      tl.fromTo(m, { autoAlpha: 0, scale: 1.06 }, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, at);
      if (until) tl.to(m, { autoAlpha: 0, duration: 0.3 }, until);
      return m;
    },
  };
}
