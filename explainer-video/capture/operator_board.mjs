/* Opens the Operator Board's own page at ops.riverchoir.example, served from
 * this checkout's static files and a state document from
 * operator_board_docs.py, and saves it twice: all well, and one alert firing.
 *
 *   node operator_board.mjs <tenants/operator-board/static> <docs.json> <output directory>
 */
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
const { readFileSync, writeFileSync } = await import("node:fs");
const [staticDir, docsFile, out] = process.argv.slice(2);
const docs = JSON.parse(readFileSync(docsFile, "utf8"));

const SPOTS = ["header", "h1", "#as-of", "#banner", "#banner-state", "#banner-head", "#reasons", "#reasons li",
  "#tiles", ".tile", "#hub", "#cards", ".card", "h2"];
const TYPES = { html: "text/html", css: "text/css", js: "text/javascript" };
const boxes = {};
const browser = await chromium.launch();
const problems = [];
for (const [name, key] of [["ops-0-green", "green"], ["ops-1-red", "red"]]) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 2 });
  page.on("pageerror", (e) => problems.push(e.message));
  await page.clock.setFixedTime(new Date(Date.parse(docs.now) + 5000));
  await page.route("http://ops.riverchoir.example/**", (r) => {
    const path = new URL(r.request().url()).pathname;
    if (path === "/api/state") return r.fulfill({ contentType: "application/json", body: JSON.stringify(docs[key]) });
    const file = path === "/" ? "board.html" : path.replace(/^\/static\//, "");
    return r.fulfill({ contentType: TYPES[file.split(".").pop()] || "text/plain", body: readFileSync(`${staticDir}/${file}`) });
  });
  await page.goto("http://ops.riverchoir.example/");
  await page.waitForSelector(".tile");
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
  await page.close();
}
await browser.close();
writeFileSync(`${out}/ops-boxes.js`, "// Written by capture/operator_board.mjs.\nwindow.SHOTS = Object.assign(window.SHOTS || {}, " + JSON.stringify(boxes) + ");\n");
if (problems.length) { console.error("page errors:", problems.join(" | ")); process.exit(1); }
