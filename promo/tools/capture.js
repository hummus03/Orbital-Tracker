// Capture real screenshots and screen recordings of the running Orbital Tracker app.
//
//   node promo/tools/capture.js [shots|videos|all] [--base http://127.0.0.1:8000]
//
// The app must already be running in production mode (gunicorn). Nothing here mocks
// API responses: every frame is the real app talking to CelesTrak, Launch Library 2
// and OpenStreetMap. Videos are recorded with the Chrome DevTools screencast; time
// spent waiting on the network is marked as a "cut" and removed by build-videos.py.
//
// Demo inputs (all public, nothing personal):
//   satellite: ISS (ZARYA), NORAD 25544
//   observer:  Royal Observatory Greenwich, 51.4769 N, 0.0005 W
//   missions:  default 12-month window, all providers
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const args = process.argv.slice(2);
const BASE = (args.includes("--base") ? args[args.indexOf("--base") + 1] : "http://127.0.0.1:8000").replace(/\/$/, "");
const positional = args.filter((a, i) => !a.startsWith("--") && args[i - 1] !== "--base");
const PHASE = positional[0] || (args.some((a) => a.startsWith("--only=")) ? "none" : "all");
const PROMO = path.resolve(__dirname, "..");
const SHOTS = path.join(PROMO, "media", "screenshots");
const RAW = process.env.RAW_DIR || path.join(PROMO, ".raw"); // frames, gitignored
const SAT = "ISS (ZARYA)";
const OBS = { lat: "51.4769", lon: "-0.0005" };
const GL_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"];

const DESKTOP = { viewport: { width: 1920, height: 1080 } };
const PHONE = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true };

fs.mkdirSync(SHOTS, { recursive: true });
fs.mkdirSync(RAW, { recursive: true });

// ---------- page helpers ----------
function watchErrors(page, label) {
  page.on("pageerror", (e) => console.log(`[${label}] pageerror`, e.message));
  page.on("console", (m) => {
    if (m.type() === "error") console.log(`[${label}] console.error`, m.text());
  });
  page.on("requestfailed", (r) => console.log(`[${label}] requestfailed`, r.url(), r.failure()?.errorText));
  page.on("response", (r) => {
    if (r.status() >= 400) console.log(`[${label}] HTTP ${r.status()}`, r.url());
  });
}

async function waitTiles(page) {
  await page.waitForFunction(
    () => {
      const t = [...document.querySelectorAll("img.leaflet-tile")];
      return t.length > 0 && t.every((i) => i.complete && i.naturalWidth > 0 && i.classList.contains("leaflet-tile-loaded"));
    },
    null,
    { timeout: 60000 }
  );
  await page.waitForTimeout(400); // tile fade-in
}

async function waitPosition(page) {
  await page.waitForFunction(() => document.getElementById("lat").textContent.trim() !== "—", null, { timeout: 120000 });
  await page.waitForFunction(() => document.querySelectorAll("path.leaflet-interactive").length >= 2, null, { timeout: 60000 });
  await waitTiles(page);
}

async function waitPasses(page) {
  await page.waitForSelector("#pass-body tr", { timeout: 120000 });
  await page.waitForFunction(() => !!document.querySelector('path.leaflet-interactive[stroke="#f97316"]'), null, { timeout: 60000 });
  await page.waitForTimeout(500);
  await waitTiles(page);
}

async function wait3d(page) {
  await page.waitForFunction(() => /samples/.test(document.getElementById("status").textContent), null, { timeout: 120000 });
  await page.waitForTimeout(800);
}

async function waitMissions(page) {
  await page.waitForSelector("#tbl-sig", { state: "visible", timeout: 180000 });
  await page.waitForTimeout(500);
}

async function assertClean(page, label) {
  const bad = await page.evaluate(() => {
    const errs = [...document.querySelectorAll(".err")].filter((e) => !e.hidden && e.textContent.trim());
    return errs.map((e) => e.textContent.trim());
  });
  if (bad.length) throw new Error(`${label}: visible error text: ${bad.join(" | ")}`);
  const sw = await page.evaluate(() => document.documentElement.scrollWidth);
  const vw = page.viewportSize().width;
  if (sw > vw) console.log(`[${label}] WARNING horizontal overflow ${sw} > ${vw}`);
}

async function shot(page, name, opts = {}) {
  await assertClean(page, name);
  const file = path.join(SHOTS, name + ".png");
  await page.screenshot({ path: file, ...opts });
  console.log("shot", path.relative(PROMO, file));
}

async function observerBox(page) {
  return page.locator('path.leaflet-interactive[stroke="#22c55e"]').boundingBox();
}

// Smooth mouse movement so the recorded pointer glides instead of teleporting.
let mouse = { x: 960, y: 540 };
async function moveTo(page, x, y, steps = 18) {
  await page.mouse.move(x, y, { steps });
  mouse = { x, y };
}
async function clickSel(page, sel, pause = 250) {
  const b = await page.locator(sel).first().boundingBox();
  await moveTo(page, b.x + b.width / 2, b.y + b.height / 2);
  await page.waitForTimeout(pause);
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
}
async function typeInto(page, sel, text, delay = 70) {
  await clickSel(page, sel, 150);
  await page.fill(sel, "");
  await page.type(sel, text, { delay });
}
async function wheelZoomAt(page, x, y, clicks, pause = 450) {
  await moveTo(page, x, y);
  for (let i = 0; i < clicks; i++) {
    await page.mouse.wheel(0, -60); // Leaflet: 60 px of wheel = one zoom level
    await page.waitForTimeout(pause);
  }
}
async function drag(page, from, to, steps = 60) {
  await moveTo(page, from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(to.x, to.y, { steps });
  await page.mouse.up();
  mouse = to;
}
async function smoothScroll(page, dy, ms) {
  await page.evaluate(
    ({ dy, ms }) =>
      new Promise((res) => {
        const el = document.scrollingElement;
        const y0 = el.scrollTop;
        const t0 = performance.now();
        function step(t) {
          const k = Math.min(1, (t - t0) / ms);
          const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
          el.scrollTop = y0 + dy * e;
          if (k < 1) requestAnimationFrame(step);
          else res();
        }
        requestAnimationFrame(step);
      }),
    { dy, ms }
  );
}
async function scrollToSel(page, sel, ms = 1200, offset = 0) {
  const y = await page.evaluate(
    ({ sel, offset }) => document.querySelector(sel).getBoundingClientRect().top + offset,
    { sel, offset }
  );
  await smoothScroll(page, y, ms);
}

// Visible pointer for desktop recordings (headless Chrome draws no cursor).
const CURSOR_SCRIPT = `
  addEventListener("DOMContentLoaded", () => {
    const c = document.createElement("div");
    c.id = "__promo_cursor";
    c.style.cssText = "position:fixed;left:0;top:0;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;" +
      "background:rgba(255,255,255,.9);border:2px solid rgba(15,23,42,.85);box-shadow:0 1px 6px rgba(0,0,0,.5);" +
      "pointer-events:none;z-index:2147483647;transition:transform .12s;transform:translate(-100px,-100px)";
    document.documentElement.appendChild(c);
    let x = -100, y = -100, s = 1;
    const put = () => (c.style.transform = "translate(" + x + "px," + y + "px) scale(" + s + ")");
    addEventListener("mousemove", (e) => { x = e.clientX; y = e.clientY; put(); }, true);
    addEventListener("mousedown", () => { s = 0.7; put(); }, true);
    addEventListener("mouseup", () => { s = 1; put(); }, true);
  });
`;

// ---------- screencast recorder ----------
class Recorder {
  constructor(page, name, { width, height, quality = 92 }) {
    this.page = page;
    this.name = name;
    this.dir = path.join(RAW, name);
    fs.rmSync(this.dir, { recursive: true, force: true });
    fs.mkdirSync(this.dir, { recursive: true });
    this.frames = [];
    this.cuts = [];
    this.size = { width, height };
    this.quality = quality;
  }
  async start() {
    this.cdp = await this.page.context().newCDPSession(this.page);
    this.cdp.on("Page.screencastFrame", async (f) => {
      const i = this.frames.length;
      const file = `f${String(i).padStart(5, "0")}.jpg`;
      fs.writeFileSync(path.join(this.dir, file), Buffer.from(f.data, "base64"));
      this.frames.push({ t: f.metadata.timestamp, file });
      try {
        await this.cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId });
      } catch {}
    });
    await this.cdp.send("Page.startScreencast", {
      format: "jpeg",
      quality: this.quality,
      maxWidth: this.size.width,
      maxHeight: this.size.height,
      everyNthFrame: 1,
    });
    await this.page.waitForTimeout(300);
  }
  now() {
    return Date.now() / 1000;
  }
  // Run fn() and drop the time it takes from the final video (network waits).
  async cut(fn) {
    const a = this.now();
    await fn();
    await this.page.waitForTimeout(120);
    this.cuts.push([a, this.now()]);
  }
  // Re-attach after a full navigation: screencast stops on a new document in some builds.
  async restart() {
    try {
      await this.cdp.send("Page.stopScreencast");
    } catch {}
    await this.cdp.send("Page.startScreencast", {
      format: "jpeg",
      quality: this.quality,
      maxWidth: this.size.width,
      maxHeight: this.size.height,
      everyNthFrame: 1,
    });
  }
  async stop() {
    const end = this.now();
    await this.cdp.send("Page.stopScreencast");
    await this.page.waitForTimeout(300);
    fs.writeFileSync(
      path.join(this.dir, "timeline.json"),
      JSON.stringify({ name: this.name, end, cuts: this.cuts, frames: this.frames, size: this.size }, null, 1)
    );
    console.log(`recorded ${this.name}: ${this.frames.length} frames, ${this.cuts.length} cuts`);
  }
}

// ---------- screenshots ----------
async function desktopShots(browser) {
  const ctx = await browser.newContext({ ...DESKTOP, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  watchErrors(page, "desktop");

  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await page.fill("#q", SAT);
  await page.click("#btn-search");
  await waitPosition(page);
  await page.mouse.move(5, 1075);
  await shot(page, "desktop-01-tracker-live");

  await page.fill("#obs-lat", OBS.lat);
  await page.fill("#obs-lon", OBS.lon);
  await page.click("#btn-passes");
  await waitPasses(page);
  await page.mouse.move(5, 1075);
  await shot(page, "desktop-02-pass-predictor");

  const ob = await observerBox(page);
  await page.mouse.move(ob.x + ob.width / 2, ob.y + ob.height / 2);
  for (let i = 0; i < 3; i++) {
    await page.mouse.wheel(0, -60);
    await page.waitForTimeout(500);
  }
  await page.mouse.move(5, 1075);
  await waitTiles(page);
  await shot(page, "desktop-03-pass-track-zoom");

  await desktop3dShot(page);

  await page.goto(BASE + "/missions", { waitUntil: "networkidle" });
  await waitMissions(page);
  await shot(page, "desktop-05-missions");
  await shot(page, "desktop-06-missions-full", { fullPage: true });
  await ctx.close();
}

// Tilt the camera up and zoom in two steps so the whole orbit loop is visible.
async function desktop3dShot(page) {
  await page.goto(BASE + "/orbit3d", { waitUntil: "networkidle" });
  await wait3d(page);
  await page.mouse.move(960, 600);
  await page.mouse.down();
  await page.mouse.move(960, 520, { steps: 20 });
  await page.mouse.up();
  for (let k = 0; k < 2; k++) {
    await page.mouse.wheel(0, -100);
    await page.waitForTimeout(150);
  }
  await page.mouse.move(5, 1075);
  await page.waitForTimeout(1500); // damping settles
  await shot(page, "desktop-04-orbit-3d");
}

async function phoneShots(browser) {
  const ctx = await browser.newContext({ ...PHONE, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  watchErrors(page, "phone");

  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await page.fill("#q", SAT);
  await page.click("#btn-search");
  await waitPosition(page);
  await page.fill("#obs-lat", OBS.lat);
  await page.fill("#obs-lon", OBS.lon);
  await page.click("#btn-passes");
  await waitPasses(page);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(300);
  await shot(page, "phone-01-tracker");

  await page.evaluate(() => document.getElementById("map").scrollIntoView({ block: "end" }));
  await waitTiles(page);
  await shot(page, "phone-02-map");

  await page.evaluate(() => document.querySelector("h2:nth-of-type(2)").scrollIntoView({ block: "start" }));
  await page.waitForTimeout(300);
  await shot(page, "phone-03-pass-table");

  await page.goto(BASE + "/orbit3d", { waitUntil: "networkidle" });
  await wait3d(page);
  await shot(page, "phone-04-orbit-3d");

  await page.goto(BASE + "/missions", { waitUntil: "networkidle" });
  await waitMissions(page);
  await shot(page, "phone-05-missions");
  await page.evaluate(() => document.getElementById("charts").scrollIntoView({ block: "start" }));
  await page.waitForTimeout(300);
  await shot(page, "phone-06-missions-charts");
  await ctx.close();
}

// ---------- videos ----------
async function newRecordingPage(browser, device, withCursor) {
  const ctx = await browser.newContext(device);
  if (withCursor) await ctx.addInitScript(CURSOR_SCRIPT);
  const page = await ctx.newPage();
  watchErrors(page, "video");
  return { ctx, page };
}

// Part shared by the walkthrough and the main-feature video: search, live position, passes.
async function trackerScene(page, rec, { long }) {
  await rec.cut(async () => {
    await page.goto(BASE + "/", { waitUntil: "networkidle" });
    await waitTiles(page);
    await page.waitForTimeout(300);
  });
  await page.mouse.move(mouse.x, mouse.y);
  await page.waitForTimeout(long ? 1000 : 700);

  await typeInto(page, "#q", SAT, long ? 75 : 55);
  await page.waitForTimeout(250);
  await clickSel(page, "#btn-search", 150);
  await rec.cut(() => waitPosition(page));
  await moveTo(page, 160, 200, 25); // point at the live readout
  await page.waitForTimeout(long ? 2200 : 1800);

  await typeInto(page, "#obs-lat", OBS.lat, long ? 70 : 45);
  await typeInto(page, "#obs-lon", OBS.lon, long ? 70 : 45);
  await page.waitForTimeout(200);
  await clickSel(page, "#btn-passes", 200);
  await rec.cut(() => waitPasses(page));
  await moveTo(page, 160, 700, 25); // over the pass table
  await page.waitForTimeout(long ? 2000 : 1600);

  const ob = await observerBox(page);
  await wheelZoomAt(page, ob.x + ob.width / 2, ob.y + ob.height / 2, 3, long ? 550 : 450);
  await rec.cut(() => waitTiles(page));
  await page.waitForTimeout(long ? 2200 : 1400);
}

// Run the tracker flow once, unrecorded, so OSM tiles for every zoom level used are in the
// browser's HTTP cache (like a returning visitor). The recorded run then animates cleanly.
class NullRecorder {
  async cut(fn) {
    await fn();
  }
}
async function warmTracker(page) {
  await trackerScene(page, new NullRecorder(), { long: false });
  const ob = await observerBox(page);
  await page.mouse.move(ob.x + ob.width / 2, ob.y + ob.height / 2);
  for (const dz of [60, 60]) {
    await page.mouse.wheel(0, dz);
    await page.waitForTimeout(500);
    await waitTiles(page);
  }
}

async function videoFeature(browser) {
  const { ctx, page } = await newRecordingPage(browser, { ...DESKTOP, deviceScaleFactor: 1 }, true);
  const rec = new Recorder(page, "feature-pass-predictor", { width: 1920, height: 1080 });
  await warmTracker(page);
  mouse = { x: 900, y: 500 };
  await page.goto(BASE + "/", { waitUntil: "networkidle" }); // load once so the recording starts on a painted page
  await rec.start();
  await trackerScene(page, rec, { long: true });
  await rec.stop();
  await ctx.close();
}

async function videoWalkthrough(browser) {
  const { ctx, page } = await newRecordingPage(browser, { ...DESKTOP, deviceScaleFactor: 1 }, true);
  const rec = new Recorder(page, "desktop-walkthrough", { width: 1920, height: 1080 });
  await warmTracker(page);
  mouse = { x: 900, y: 500 };
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await rec.start();
  await trackerScene(page, rec, { long: false });

  // 3D orbit
  await clickSel(page, 'a[href="/orbit3d"]', 200);
  await rec.cut(async () => {
    await page.waitForURL("**/orbit3d");
    await wait3d(page);
    await rec.restart();
    await page.mouse.move(mouse.x, mouse.y);
  });
  await page.waitForTimeout(500);
  await drag(page, { x: 1150, y: 620 }, { x: 900, y: 540 }, 22);
  await page.waitForTimeout(700);

  // Missions
  await clickSel(page, 'a[href="/missions"]', 200);
  await rec.cut(async () => {
    await page.waitForURL("**/missions");
    await waitMissions(page);
    await rec.restart();
    await page.mouse.move(mouse.x, mouse.y);
  });
  await moveTo(page, 820, 460, 20);
  await page.waitForTimeout(1500);
  await scrollToSel(page, "#tbl-prov", 1600, -140);
  await page.waitForTimeout(1300);
  await scrollToSel(page, "#tbl-sig", 1400, -140);
  await page.waitForTimeout(1600);
  await rec.stop();
  await ctx.close();
}

async function videoPhone(browser) {
  const { ctx, page } = await newRecordingPage(browser, { ...PHONE, deviceScaleFactor: 2 }, false);
  const rec = new Recorder(page, "phone-tour", { width: 780, height: 1688 });
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await page.fill("#q", SAT);
  await page.fill("#obs-lat", OBS.lat);
  await page.fill("#obs-lon", OBS.lon);
  await rec.start();
  await page.waitForTimeout(500);
  await page.tap("#btn-search");
  await rec.cut(() => waitPosition(page));
  await page.waitForTimeout(1100);
  await page.tap("#btn-passes");
  await rec.cut(() => waitPasses(page));
  await page.waitForTimeout(600);
  await scrollToSel(page, "#pass-wrap", 900, -60);
  await page.waitForTimeout(900);
  await scrollToSel(page, "#map", 1100, -40);
  await page.waitForTimeout(1300);

  await page.goto(BASE + "/orbit3d");
  await rec.cut(async () => {
    await wait3d(page);
    await rec.restart();
  });
  await page.waitForTimeout(400);
  await drag(page, { x: 300, y: 600 }, { x: 130, y: 550 }, 16);
  await page.waitForTimeout(500);

  await page.goto(BASE + "/missions");
  await rec.cut(async () => {
    await waitMissions(page);
    await rec.restart();
  });
  await page.waitForTimeout(1300);
  await scrollToSel(page, "#charts", 1100, -10);
  await page.waitForTimeout(1500);
  await rec.stop();
  await ctx.close();
}

(async () => {
  const browser = await chromium.launch({ args: GL_ARGS });
  try {
    if (PHASE === "shots" || PHASE === "all") {
      await desktopShots(browser);
      await phoneShots(browser);
    }
    if (PHASE === "videos" || PHASE === "all") {
      await videoFeature(browser);
      await videoWalkthrough(browser);
      await videoPhone(browser);
    }
    for (const v of args.filter((a) => a.startsWith("--only="))) {
      const name = v.split("=")[1];
      await { feature: videoFeature, walkthrough: videoWalkthrough, phone: videoPhone, desktop: desktopShots, phoneshots: phoneShots,
        desktop3d: async (b) => {
          const ctx = await b.newContext({ ...DESKTOP, deviceScaleFactor: 2 });
          await desktop3dShot(await ctx.newPage());
          await ctx.close();
        } }[name](browser);
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
