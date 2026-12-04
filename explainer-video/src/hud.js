// The chapter bar at the bottom, the brand top right, and the fades at start and end.
// Each video sets window.CHAPTERS = [[label, firstScene, lastScene], ...] and
// window.BRAND_FROM (the scene from which the brand shows; it hides for the last scene
// unless window.HUD_TO_END is set).
(() => {
  const S = PLAN.scenes, names = Object.keys(S), last = names[names.length - 1];
  const chapters = (window.CHAPTERS || []).map(([label, a, b]) => [label, S[a].start, S[b].end]);
  const hud = document.createElement('div'); hud.id = 'hud';
  hud.innerHTML = chapters.map((c) => `<div class="seg"><span>${c[0]}</span><div class="track"><div class="fill"></div></div></div>`).join('');
  const brand = document.createElement('div'); brand.id = 'brand';
  brand.innerHTML = `${logoSvg(44, 'logo-brand')}SmallWorlds`;
  const black = document.createElement('div'); black.id = 'fade';
  stage.append(hud, brand, black);
  tl.fromTo(hud, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.6 }, 0.6);
  // An episode ends on its own content, so its bar stays to the end (window.HUD_TO_END).
  if (!window.HUD_TO_END) tl.to(hud, { autoAlpha: 0, duration: 0.4 }, S[last].start - 0.4);
  tl.fromTo(brand, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.5 }, S[window.BRAND_FROM || names[1]].start + 0.3);
  if (!window.HUD_TO_END) tl.to(brand, { autoAlpha: 0, duration: 0.4 }, S[last].start - 0.4);
  chapters.forEach((c, k) => {
    const seg = hud.children[k];
    tl.fromTo(seg.querySelector('.fill'), { scaleX: 0 }, { scaleX: 1, duration: c[2] - c[1], ease: 'none' }, c[1]);
    tl.to(seg.querySelector('span'), { color: '#ffffff', duration: 0.3 }, c[1]);
    tl.to(seg.querySelector('span'), { color: 'rgba(255,255,255,.4)', duration: 0.3 }, c[2]);
  });
  tl.fromTo(black, { autoAlpha: 1 }, { autoAlpha: 0, duration: 0.7, ease: 'power1.out' }, 0);
  tl.to(black, { autoAlpha: 1, duration: 0.8, ease: 'power1.in' }, PLAN.total - 0.8);
})();
