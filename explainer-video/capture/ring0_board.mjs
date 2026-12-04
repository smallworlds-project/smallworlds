/* Opens the Ring 0 board on a local copy of ring0.json and saves the whole
 * page, with the boxes of its parts.
 *
 *   node ring0_board.mjs <ring0-board/index.html> <ring0.json> <output directory>
 */
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
const { readFileSync, writeFileSync } = await import("node:fs");
const [index, dataFile, out] = process.argv.slice(2);
const json = readFileSync(dataFile, "utf8");
const updated = JSON.parse(json).updated;

const SPOTS = ["header", "#banner", "#as-of", "#h-apps", "#cards-apps", "#cards-platform", "#cards-machinery", "#pulls", "#commits",
  ".card", "h1", "h2", "#commits li", "#pulls li", "#banner .queue", "#banner ol"];
const boxes = {};
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 2 });
const problems = [];
page.on("pageerror", (e) => problems.push(e.message));
// The page reads "now" from the clock: freeze it two minutes after the file was written.
await page.clock.setFixedTime(new Date(Date.parse(updated) + 120000));
await page.route("**/ring0.json*", (r) => r.fulfill({ contentType: "application/json", body: json }));
const shot = async (name) => {
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: true });
  boxes[name] = await page.evaluate((spots) => {
    const found = {};
    for (const q of spots) {
      const all = [...document.querySelectorAll(q)].filter((n) => n.getClientRects().length);
      if (all.length) found[q] = all.map((n) => { const r = n.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.width, r.height].map(Math.round); });
    }
    return { size: [document.documentElement.scrollWidth, Math.max(innerHeight, document.documentElement.scrollHeight)], spots: found };
  }, SPOTS);
  console.log("  saved", name);
};
await page.goto("file://" + index);
await page.waitForSelector(".card");
await shot("ring0-0-board");
await browser.close();
writeFileSync(`${out}/ring0-boxes.js`, "// Written by capture/ring0_board.mjs.\nwindow.SHOTS = Object.assign(window.SHOTS || {}, " + JSON.stringify(boxes) + ");\n");
if (problems.length) { console.error("page errors:", problems.join(" | ")); process.exit(1); }
