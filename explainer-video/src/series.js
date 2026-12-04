// The operator series: the four episodes, the sting that opens each and the
// card that points to the next one.
const EPISODES = [
  ['How it is built and installed', 'server'],
  ['Members, data and safety', 'shield'],
  ['Updates you decide on', 'sync'],
  ['A community without internet', 'wifioff'],
];

// The four episode tiles in a row; tile n (1-based) is this episode's.
const episodeTiles = (top = 560) => `
  <div class="eps" style="top:${top}px">${EPISODES.map(([t, i], k) => `
    <div class="ep ep${k + 1}"><span class="n">${k + 1}</span>${ico(i)}<b>${t}</b></div>`).join('')}
  </div>`;

// The sting: logo, series name, the four tiles, then this episode singled out.
// cues: { four: when the tiles come, words: [time per tile], this: when this one is named }.
function seriesIntro(s, n, { four, words, this: own }) {
  const logo = s.$('.sting .logo'), name = s.$('.sting .series'), sub = s.$('.sting .sub');
  tl.fromTo(logo, { autoAlpha: 0, scale: 0.6, rotation: -30 }, { autoAlpha: 1, scale: 1, rotation: 0, duration: 1.1, ease: 'back.out(1.6)' }, s.t0 + 0.2);
  rise(name, s.t0 + 0.5);
  fade(sub, s.t0 + 0.9);
  const tiles = s.$$('.ep');
  tiles.forEach((t, k) => rise(t, four + k * 0.12));
  words.forEach((w, k) => {
    tl.to(tiles[k], { borderColor: 'rgba(41,223,197,.9)', duration: 0.25 }, w);
    tl.to(tiles[k], { borderColor: 'rgba(255,255,255,.16)', duration: 0.4 }, w + 0.9);
  });
  tiles.forEach((t, k) => {
    if (k === n - 1) {
      tl.to(t, { scale: 1.08, y: -16, borderColor: C.teal, backgroundColor: 'rgba(41,223,197,.16)', boxShadow: '0 0 60px rgba(41,223,197,.35)', duration: 0.6 }, own);
    } else {
      tl.to(t, { autoAlpha: 0.35, duration: 0.6 }, own);
    }
  });
}

// "Next episode" card, shown at `at`.
const nextCard = (n) => `
  <div class="card nextcard">
    <div class="k">Next · Episode ${n}</div>
    <div class="t">${ico(EPISODES[n - 1][1])}${EPISODES[n - 1][0]}</div>
  </div>`;
