#!/usr/bin/env node
// Renders the channel images: the profile picture (800×800), the banner
// (2560×1440) and one 1280×720 thumbnail per video, into out/thumbs/.
//
//   node thumbs/render.js
const fs = require('fs');
const path = require('path');
const { chromium } = require(path.join(__dirname, '../../e2e-tests/node_modules/playwright'));

const out = path.join(__dirname, '..', 'out', 'thumbs');
const pictures = ['logo', 'banner', 'overview', 'ops1-built', 'ops2-safety', 'ops3-updates', 'ops4-offline'];

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  for (const v of pictures) {
    const page = await browser.newPage({ viewport: { width: 2560, height: 1440 } });
    page.on('pageerror', (e) => { console.error(v, e.message); process.exitCode = 1; });
    await page.goto('file://' + path.join(__dirname, 'page.html') + '?v=' + v);
    await page.waitForFunction(() => window.READY === true);
    await page.locator('#pic').screenshot({ path: path.join(out, `${v}.png`) });
    console.log('  ', path.join(out, `${v}.png`));
    await page.close();
  }
  await browser.close();
})();
