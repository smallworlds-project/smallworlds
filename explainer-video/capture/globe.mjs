/* Records the wizard's own globe while apps are ticked one after the other, as
 * numbered pictures at 30 per second (the page's clock is stepped by hand, so
 * the pictures are even however slow the machine draws).
 *
 *   node globe.mjs <wizard url> <output directory>     (started by wizard.sh)
 *
 * Writes globe/000.jpg … and globe.js with the picture at which each app is ticked.
 */
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
const { mkdirSync, writeFileSync } = await import("node:fs");
const [url, out] = process.argv.slice(2);
const answers = {
  "/api/check/dns": { status: "ok", summary: "riverchoir.example is delegated to Hetzner DNS (helium.ns.hetzner.de, hydrogen.ns.hetzner.com, oxygen.ns.hetzner.com).", nameservers: [] },
  "/api/check/hetzner": { status: "ok", summary: "Token accepted. No DNS zone for riverchoir.example yet — the installer creates it. The admin SSH key will be uploaded during the install. cx43 is available in Nuremberg (nbg1), Falkenstein (fsn1), Helsinki (hel1); the installer takes the first of those.", zone_exists: false, ssh_key_registered: false, available_locations: ["nbg1", "fsn1", "hel1"] },
  "/api/check/git": { status: "ok", summary: "Token accepted for riverchoir-ops, with full repository access.", login: "riverchoir-ops", scopes: ["repo"] },
};
const APPS = ["immich", "nextcloud", "jitsi", "excalidraw", "forgejo", "stalwart"];
const EVERY = 19, TAIL = 46, STEP = 1000 / 30;

const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=gl-egl", "--ignore-gpu-blocklist", "--enable-gpu"] });
const page = await browser.newPage({ viewport: { width: 640, height: 1100 }, deviceScaleFactor: 1.7 });
page.on("pageerror", (e) => { console.error(e.message); process.exitCode = 1; });
page.setDefaultTimeout(8000);
for (const [route, body] of Object.entries(answers)) await page.route(`**${route}`, (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify(body) }));
await page.clock.install();
await page.goto(url, { waitUntil: "networkidle" });
await page.fill("#domain", "riverchoir.example");
await page.fill("#admin_email", "ops@riverchoir.example");
await page.waitForSelector('#check-dns[data-status="ok"]').catch(() => {});
await page.click("#next");
await page.check('input[name="target"][value="hetzner"]');
await page.fill("#hcloud_token", "example-token-not-real");
await page.waitForSelector('#check-hetzner[data-status="ok"]').catch(() => {});
await page.click("#next");
await page.waitForSelector('[data-panel="repository"]:not([hidden])');
await page.fill("#repo_name", "riverchoir-config");
await page.fill("#git_token", "example-token-not-real");
await page.waitForSelector('#check-git[data-status="ok"]').catch(() => {});
await page.click("#next");
await page.waitForSelector('[data-panel="apps"]:not([hidden])');
for (const box of await page.locator("#app-grid input[type=checkbox]").all()) if (await box.isChecked()) await box.uncheck();
await page.addStyleTag({ content: ".actions,.world-toolbar{display:none!important} .world-viewport{height:560px!important} .world-label{font-size:17px!important}" });
await page.locator("#world-preview").scrollIntoViewIfNeeded();
await page.waitForFunction(() => document.querySelector("#world-preview").dataset.renderer);
await page.waitForTimeout(1500);
console.log("renderer:", await page.evaluate(() => document.querySelector("#world-preview").dataset.renderer));
mkdirSync(`${out}/globe`, { recursive: true });
await page.clock.pauseAt(new Date(Date.now() + 60000));
const world = page.locator("#world-viewport");
const total = 12 + APPS.length * EVERY + TAIL, ticks = {};
for (let f = 0; f < total; f++) {
  const k = (f - 12) / EVERY;
  if (Number.isInteger(k) && k >= 0 && k < APPS.length) { ticks[APPS[k]] = f; await page.evaluate((a) => document.querySelector(`#app-grid input[value="${a}"]`).click(), APPS[k]); }
  await page.clock.runFor(STEP);
  await world.screenshot({ path: `${out}/globe/${String(f).padStart(3, "0")}.jpg`, type: "jpeg", quality: 92, animations: "allow" });
}
writeFileSync(`${out}/globe.js`, `// Written by capture/globe.mjs.\nwindow.GLOBE = ${JSON.stringify({ frames: total, ticks })};\n`);
await browser.close();
