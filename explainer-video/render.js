#!/usr/bin/env node
// Renders a video: Chromium (Playwright) seeks the timeline frame by frame,
// ffmpeg joins the frames and the narration into an MP4.
//
//   node render.js <video>                  whole video  -> out/<video>.mp4
//   node render.js <video> --stills 3,12    single frames -> build/<video>/stills/
//   node render.js <video> --encode         sound and MP4 again, frames kept
//
// Run voiceover.js <video> first: it writes the timeline the scenes follow.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const { chromium } = require(path.join(__dirname, '../e2e-tests/node_modules/playwright'));

const VIDEO = process.argv[2] && !process.argv[2].startsWith('--') ? process.argv[2] : 'overview';
const build = path.join(__dirname, 'build', VIDEO);
const planFile = path.join(build, 'timeline.js');
if (!fs.existsSync(planFile)) { console.error(`No timeline: run "node voiceover.js ${VIDEO}" first.`); process.exit(1); }
const plan = JSON.parse(fs.readFileSync(planFile, 'utf8').replace(/^window\.PLAN = /, '').replace(/;\s*$/, ''));
const FPS = plan.fps, [W, H] = plan.size || [1920, 1080];
const frames = Math.round(plan.total * FPS);
const url = 'file://' + path.join(__dirname, 'videos', VIDEO, 'index.html');
const arg = (name) => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : null; };

async function openPage(browser) {
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  page.on('pageerror', (e) => { console.error('Page error:', e.message); process.exitCode = 1; });
  page.on('console', (m) => { if (m.type() === 'error') { console.error('Console:', m.text()); process.exitCode = 1; } });
  await page.goto(url);
  await page.waitForFunction(() => window.READY === true);
  return page;
}

(async () => {
  const stills = arg('--stills');
  if (stills) {
    const browser = await chromium.launch();
    const dir = path.join(build, 'stills');
    fs.mkdirSync(dir, { recursive: true });
    const page = await openPage(browser);
    for (const t of stills.split(',').map(Number)) {
      await page.evaluate((x) => window.seek(x), t);
      const file = path.join(dir, t.toFixed(2).padStart(6, '0') + '.png');
      await page.screenshot({ path: file });
      console.log(file);
    }
    await browser.close();
    return;
  }

  const dir = path.join(build, 'frames');
  const encodeOnly = process.argv.includes('--encode');
  if (!encodeOnly) {
    fs.rmSync(dir, { recursive: true, force: true });
    fs.mkdirSync(dir, { recursive: true });
    const workers = Math.max(2, Math.min(6, os.cpus().length - 2));
    let next = 0, done = 0;
    const started = Date.now();
    await Promise.all(Array.from({ length: workers }, async () => {
      const own = await chromium.launch(); // one browser per worker: real parallelism
      const page = await openPage(own);
      while (next < frames) {
        const f = next++;
        await page.evaluate((x) => window.seek(x), f / FPS);
        await page.screenshot({ path: path.join(dir, String(f).padStart(5, '0') + '.jpg'), type: 'jpeg', quality: 97 });
        if (++done % 480 === 0) console.log(`${done}/${frames} frames (${((Date.now() - started) / 1000).toFixed(0)} s)`);
      }
      await own.close();
    }));
    if (process.exitCode) return;
  }

  // Sound: the narration alone, levelled for speech.
  const out = path.join(__dirname, 'out', VIDEO + '.mp4');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const args = ['-y', '-v', 'error', '-framerate', String(FPS), '-i', path.join(dir, '%05d.jpg'),
    '-i', path.join(build, 'narration.wav'),
    '-filter_complex', [
      `[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=180:makeup=2dB,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:${plan.total}[a]`,
      '[0:v]scale=in_range=full:out_range=tv,format=yuv420p[v]',
    ].join(';'),
    '-map', '[v]', '-map', '[a]',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-color_range', 'tv', '-r', String(FPS),
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', String(plan.total), '-movflags', '+faststart',
    '-metadata', `title=${plan.title || 'SmallWorlds'}`, '-metadata:s:a:0', 'language=eng', out];
  const r = spawnSync('ffmpeg', args, { stdio: 'inherit' });
  if (r.status !== 0) process.exit(r.status || 1);
  console.log('done:', out);
})();
