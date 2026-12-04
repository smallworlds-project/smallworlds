/* Walks the Invitation Desk as the river choir's operator, then opens the
 * invitation on a phone, and saves each screen with the boxes of its parts.
 * The browser works on https://join.riverchoir.example as in production; its
 * requests are handed to the local listeners (as tenants/join/tests/test-desk.mjs).
 *
 *   node join.mjs '<json line from join_serve.py>' <output directory>
 */
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
const { writeFileSync } = await import("node:fs");
const { url, deskUrl, fakeUrl } = JSON.parse(process.argv[2]);
const out = process.argv[3];
const JOIN = "https://join.riverchoir.example";

const bounce = (route, location, headers = {}) => route.fulfill({ status: 200, headers, contentType: "text/html",
  body: `<meta http-equiv="refresh" content="0;url=${location.replace(/&/g, "&amp;").replace(/"/g, "&quot;")}">` });
const forward = async (route, target) => {
  const response = await route.fetch({ url: target, maxRedirects: 0 });
  const location = response.headers()["location"];
  if (response.status() >= 300 && response.status() < 400 && location) {
    const headers = {};
    for (const { name, value } of response.headersArray()) {
      const key = name.toLowerCase();
      if (["location", "content-length", "content-type"].includes(key)) continue;
      headers[key] = headers[key] ? `${headers[key]}\n${value}` : value;
    }
    return bounce(route, location, headers);
  }
  return route.fulfill({ response });
};
const wire = async (context) => {
  await context.route(`${JOIN}/**`, (route) => {
    const r = new URL(route.request().url());
    return forward(route, (r.pathname.startsWith("/desk") ? deskUrl : url) + r.pathname + r.search);
  });
  await context.route("https://identity.riverchoir.example/**", (route) => {
    const r = new URL(route.request().url());
    if (r.pathname.endsWith("/openid-connect/auth")) return forward(route, fakeUrl + r.pathname + r.search);
    return route.fulfill({ contentType: "text/html", body: "<title>keycloak</title>" });
  });
};

const SPOTS = ["#new", "#new-form", "#label", "#new-submit", "#issued", "#issued-qr", "#issued-code", "#issued-link",
  "#issued-message", "#list", "#invitations", "#invitation-rows tr", "#recovery", "header", "main", "section:not([hidden])",
  "h1", "form", "#username", "#start", "button"];
const boxes = {};
const problems = [];
const shot = async (page, name, full = false) => {
  await page.waitForTimeout(500);
  await page.evaluate(() => document.activeElement && document.activeElement.blur());
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: full });
  boxes[name] = await page.evaluate((spots) => {
    const found = {};
    for (const q of spots) {
      const all = [...document.querySelectorAll(q)].filter((n) => n.offsetParent !== null);
      if (all.length) found[q] = all.map((n) => { const r = n.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.width, r.height].map(Math.round); });
    }
    return { size: [document.documentElement.scrollWidth, Math.max(innerHeight, document.documentElement.scrollHeight)], spots: found };
  }, SPOTS);
  if (!full) boxes[name].size[1] = page.viewportSize().height;
  console.log("  saved", name);
};

const browser = await chromium.launch();

// The Desk, on the operator's computer.
const desk = await browser.newContext({ locale: "en-GB", viewport: { width: 1280, height: 860 }, deviceScaleFactor: 2 });
await desk.grantPermissions(["clipboard-read", "clipboard-write"], { origin: JOIN });
await wire(desk);
const page = await desk.newPage();
page.on("pageerror", (e) => problems.push(e.message));
await page.goto(`${JOIN}/desk/`);
await page.waitForURL(`${JOIN}/desk/`);
await page.waitForFunction(() => document.getElementById("me").textContent.length > 0);
await page.waitForSelector("#invitation-rows tr");
await shot(page, "desk-0-start", true);
await page.fill("#label", "Mira");
const en = page.locator('input[name="locale"][value="en"]');
if (await en.count()) await en.check();
await page.click("#new-submit");
await page.waitForSelector("#issued:not([hidden])");
await shot(page, "desk-1-issued", true);
const code = (await page.textContent("#issued-code")).trim();

// The invitation, opened on Mira's phone.
const phone = await browser.newContext({ locale: "en-GB", viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
await wire(phone);
const p = await phone.newPage();
p.on("pageerror", (e) => problems.push(e.message));
// A phone has a built-in passkey; headless Chromium gets a virtual one, or the
// page rightly says this device has none.
const cdp = await phone.newCDPSession(p);
await cdp.send("WebAuthn.enable");
await cdp.send("WebAuthn.addVirtualAuthenticator", { options: { protocol: "ctap2", transport: "internal",
  hasResidentKey: true, hasUserVerification: true, isUserVerified: true } });
await p.goto(`${JOIN}/#${code}`);
await p.waitForSelector('[data-view="welcome"]:not([hidden])');
await shot(p, "join-0-welcome");
await p.click("#start");
await p.waitForSelector('[data-view="form"]:not([hidden])');
await p.fill("#username", "mira");
for (const [id, v] of [["#firstName", "Mira"], ["#lastName", "Okafor"], ["#email", "mira@example.org"]]) {
  if (await p.locator(id).count()) await p.fill(id, v);
}
await shot(p, "join-1-form");
await p.goto(`${JOIN}/done/en`);
await p.waitForTimeout(800);
await shot(p, "join-2-done");

await browser.close();
boxes["desk-1-issued"].code = code;  // random per capture; the scene quotes it
writeFileSync(`${out}/join-boxes.js`, "// Written by capture/join.mjs.\nwindow.SHOTS = Object.assign(window.SHOTS || {}, " + JSON.stringify(boxes) + ");\n");
if (problems.length) { console.error("page errors:", problems.join(" | ")); process.exit(1); }
