/* Walks the setup wizard as the river choir's operator and saves each screen.
 *
 * The checks the wizard makes against Hetzner, GitHub and DNS are answered here
 * with the wizard's own success messages (admin-tools/setup-wizard/checks.py),
 * so the screens show a good install without a real token anywhere.
 *
 *   node wizard.mjs <wizard url> <output directory>
 */
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
const [url, out, scratch = ""] = process.argv.slice(2);

const answers = {
  "/api/check/dns": { status: "ok", summary: "riverchoir.example is delegated to Hetzner DNS (helium.ns.hetzner.de, hydrogen.ns.hetzner.com, oxygen.ns.hetzner.com).", nameservers: [] },
  "/api/check/hetzner": { status: "ok", summary: "Token accepted. No DNS zone for riverchoir.example yet — the installer creates it. The admin SSH key will be uploaded during the install. cx43 is available in Nuremberg (nbg1), Falkenstein (fsn1), Helsinki (hel1); the installer takes the first of those.", zone_exists: false, ssh_key_registered: false, available_locations: ["nbg1", "fsn1", "hel1"] },
  "/api/check/git": { status: "ok", summary: "Token accepted for riverchoir-ops, with full repository access.", login: "riverchoir-ops", scopes: ["repo"] },
};

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 2 });
const problems = [];
page.on("pageerror", (e) => problems.push(e.message));
for (const [route, body] of Object.entries(answers)) {
  await page.route(`**${route}`, (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify(body) }));
}

// The stub runs under a temporary directory; the screens show a plain home.
// Only displayed text is rewritten: changing an input's value would make the
// wizard treat it as the operator's own choice.
const tidy = () => page.evaluate((scratch) => {
  if (!scratch) return;
  const fix = (t) => t.split(scratch + "/home").join("/home/ops").split(scratch).join("/home/ops/.smallworlds");
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) if (n.nodeValue.includes(scratch)) n.nodeValue = fix(n.nodeValue);
}, scratch);
const shot = async (name, full = true) => {
  await page.waitForTimeout(400);
  await tidy();
  await page.evaluate(() => document.activeElement && document.activeElement.blur());
  // The Back/Install bar is fixed to the window; in a full-page image it would
  // float over the middle of the page, so it goes back into the flow there.
  const style = full ? await page.addStyleTag({ content: ".actions { position: static !important; }" }) : null;
  await page.screenshot({ path: `${out}/wizard-${name}.png`, fullPage: full });
  await record(name);
  if (style) await style.evaluate((n) => n.remove());
  console.log("  saved", name);
};
// Where the parts the narration points at sit in each image, in CSS pixels of
// the page, so the video can frame them without guessing coordinates.
const SPOTS = ["#steps", ".panel:not([hidden])", "#check-dns", "#check-hetzner", "#check-local", "#check-git",
  '[data-panel="where"] .choice', "#local-dns-field", "#wildcard-name", "#ssh_target", "#app-grid", ".plan-summary",
  ".plan-step", ".hostname", ".commands", ".check[data-status]", "#stages", '#stages [data-state="running"]', "#credentials", "#handover", ".actions"];
const boxes = {};
const record = (name) => page.evaluate((spots) => {
  const found = {};
  for (const q of spots) {
    const all = [...document.querySelectorAll(q)].filter((n) => n.offsetParent !== null || getComputedStyle(n).position === "fixed");
    if (!all.length) continue;
    found[q] = all.map((n) => { const r = n.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.width, r.height].map(Math.round); });
  }
  return { size: [document.documentElement.scrollWidth, document.documentElement.scrollHeight], spots: found };
}, SPOTS).then((b) => { boxes[name] = b; });
const panel = (name) => page.waitForSelector(`[data-panel="${name}"]:not([hidden])`);

await page.goto(url, { waitUntil: "networkidle" });
await page.waitForSelector('.step[data-state="current"]');
await shot("0-empty");

await page.fill("#domain", "riverchoir.example");
await page.fill("#admin_email", "ops@riverchoir.example");
await page.fill("#alert_push_url", "https://ntfy.sh/riverchoir-alerts-example");
await page.fill("#heartbeat_url", "https://hc-ping.com/riverchoir-example");
await page.waitForSelector('#check-dns[data-status="ok"]', { timeout: 10000 }).catch(() => {});
await shot("1-community");
await page.click("#next");
await panel("where");

await page.check('input[name="target"][value="vps"]');
await page.fill("#ssh_target", "root@203.0.113.20");
await shot("2b-vps");
await page.check('input[name="target"][value="local"]');
await page.fill("#ssh_target", "ops@192.168.1.50");
await shot("2c-home");
await page.check('input[name="target"][value="hetzner"]');
await page.fill("#hcloud_token", "example-token-not-real");
await page.waitForSelector('#check-hetzner[data-status="ok"]', { timeout: 10000 }).catch(() => {});
await shot("2-hetzner");
await page.click("#next");
await panel("repository");

await page.fill("#repo_name", "riverchoir-config");
await page.fill("#git_token", "example-token-not-real");
await page.waitForSelector('#check-git[data-status="ok"]', { timeout: 10000 }).catch(() => {});
await shot("3-repository");
await page.click("#next");
await panel("apps");

for (const app of ["excalidraw", "stalwart", "bulwark"]) {
  const box = page.locator(`.app input[value="${app}"]`);
  if (await box.count()) await box.check();
}
await shot("4-apps");
await page.click("#next");
await page.waitForSelector(".plan-summary");
await shot("5-plan");

// Creating the repository is a real GitHub call, so the install itself runs
// as "bring your own repository", which the stub script answers.
await page.locator(".step").nth(2).click();
await panel("repository");
await page.check('input[name="git_mode"][value="existing"]');
await page.fill("#remote_url", "https://github.com/riverchoir-ops/riverchoir-config.git");
await page.locator(".step").nth(4).click();
await page.waitForSelector(".plan-summary");
await page.click("#next");
await panel("install").catch(async (e) => {
  console.error("footnote:", await page.locator("#footnote").textContent());
  throw e;
});
await page.waitForTimeout(13000);
await shot("6-installing");
await page.waitForSelector("#handover:not([hidden])", { timeout: 90000 });
await shot("7-done");

await browser.close();
const { writeFileSync } = await import("node:fs");
// A script rather than JSON: the video page is opened from file://, where fetch is refused.
writeFileSync(`${out}/wizard-boxes.js`,
  "// Written by capture/wizard.mjs.\nwindow.SHOTS = Object.assign(window.SHOTS || {}, " +
  JSON.stringify(Object.fromEntries(Object.entries(boxes).map(([k, v]) => ["wizard-" + k, v]))) + ");\n");
if (problems.length) { console.error("page errors:", problems.join(" | ")); process.exit(1); }
