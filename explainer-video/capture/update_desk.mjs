/* Walks one update through the Update Desk: the path, the plan, then Commit,
 * Push, Move the root pin, and the rollout, saving each screen with the boxes
 * of its parts.
 *
 *   node update_desk.mjs <desk url> <output directory>
 */
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
const { writeFileSync } = await import("node:fs");
const [url, out, tmp = ""] = process.argv.slice(2);

const SPOTS = ["header", "#where", "#summary", "#progress-section", "#stages", "#progress", "#units", "#path", "#beyond",
  "#log", "#plan-dialog", "#plan", "#plan-write", "[data-plan]", ".batch", ".batch-head", "details.step", "[data-act]",
  ".box", ".box.warn", "h2", "h3", ".pill"];
const boxes = {};
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 2 });
const problems = [];
page.on("pageerror", (e) => problems.push(e.message));
// The overlay's remote is a bare repository under a temporary directory; the
// screens show it under the name it would have on a Git host.
const tidy = () => page.evaluate((tmp) => {
  if (!tmp) return;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    if (n.nodeValue.includes(tmp)) n.nodeValue = n.nodeValue.split(tmp + "/riverchoir-config.git").join("github.com/riverchoir-ops/riverchoir-config").split(tmp).join("~");
  }
}, tmp);
const shot = async (name, full = true) => {
  await page.waitForTimeout(600);
  await tidy();
  await page.evaluate(() => document.activeElement && document.activeElement.blur());
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: full });
  boxes[name] = await page.evaluate((spots) => {
    const found = {};
    for (const q of spots) {
      const all = [...document.querySelectorAll(q)].filter((n) => n.getClientRects().length);
      if (all.length) found[q] = all.map((n) => { const r = n.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.width, r.height].map(Math.round); });
    }
    return { size: [document.documentElement.scrollWidth, Math.max(innerHeight, document.documentElement.scrollHeight)], spots: found };
  }, SPOTS);
  if (!full) boxes[name].size[1] = 860;
  console.log("  saved", name);
};
const waitText = (t, timeout = 60000) => page.waitForFunction((t) => document.body.innerText.includes(t), t, { timeout });

await page.goto(url, { waitUntil: "networkidle" });
await page.waitForSelector("[data-plan]", { timeout: 120000 });
await shot("desk-0-path");
await page.locator("[data-plan]").first().click();
await page.waitForSelector("#plan-dialog[open]");
await shot("desk-1-plan", false);
const ok = page.locator("#plan-ok");
if (await ok.count()) await ok.check();
await page.click("#plan-write");
await page.waitForSelector('[data-act="commit"]');
await shot("desk-2-written");
await page.click('[data-act="commit"]');
await page.waitForSelector('[data-act="push"]');
await shot("desk-3-committed");
await page.click('[data-act="push"]');
await page.waitForSelector('[data-act="pin"]');
await shot("desk-4-pushed");
await page.click('[data-act="pin"]');
await page.waitForTimeout(2500);
await shot("desk-5-following");
await waitText("Healthy", 90000).catch(() => {});
await page.waitForTimeout(8000);
await shot("desk-6-done");
await browser.close();
writeFileSync(`${out}/desk-boxes.js`, "// Written by capture/update_desk.mjs.\nwindow.SHOTS = Object.assign(window.SHOTS || {}, " + JSON.stringify(boxes) + ");\n");
if (problems.length) { console.error("page errors:", problems.join(" | ")); process.exit(1); }
