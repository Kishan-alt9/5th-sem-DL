// Run from the project root after building. Uses an isolated Edge profile and a local API.
// Only tab selection and screenshot capture are simulated. All inference runs locally.
const { chromium } = require("../frontend/node_modules/playwright-core");
const { spawn } = require("node:child_process");
const fs = require("node:fs"), path = require("node:path"), os = require("node:os");
const assert = require("node:assert/strict");
const root = "http://127.0.0.1:" + (process.env.PV_TEST_PORT || 8000);
const fixture = name => fs.readFileSync("data/processed/demo/" + name).toString("base64");

async function run(browser) {
  const page = await browser.newPage({viewport: {width: 1120, height: 820}});
  page.setDefaultTimeout(30000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  const save = async (name, target = page) => {
    if (process.env.PV_SCREEN_DIR) await target.screenshot({path: path.join(process.env.PV_SCREEN_DIR, name + ".png")});
  };
  const calls = [];
  await page.route("**/*", async route => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.origin !== root) {
      errors.push("Unexpected non-local request");
      return route.abort();
    }
    if (url.pathname.startsWith("/extension/")) {
      const file = url.pathname.slice(1);
      assert.ok(["extension/popup.html","extension/dist/popup.js","extension/dist/popup.css"].includes(file));
      return route.fulfill({path: file});
    }
    if (req.method() === "POST") {
      assert.ok(["/check-host", "/analyze"].includes(url.pathname));
      assert.equal(url.search, "");
      assert.ok(!JSON.stringify(req.headers()).includes("private-token"));
      if (url.pathname === "/check-host") assert.ok(!req.postData());
      calls.push(url.pathname);
    }
    return route.continue();
  });
  await page.goto(root);
  await page.locator(".feed").filter({hasText:/entries|unavailable/}).waitFor();
  await save("initial");
  await page.goto(root+"/#demo");
  for (const [i,expected] of ["Login address matches","Possible impersonation","Unable to verify"].entries()) {
    await page.locator(".cases button").nth(i).click();
    await page.locator(".demo h2").waitFor();
    assert.equal(await page.locator(".demo h2").innerText(),expected);
    console.log(expected, await page.locator(".demo dl").innerText());
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
  await page.goto(root+"/#scanner");
  await page.locator("#address").waitFor();
  await page.evaluate(content => {
    const clipboardData = new DataTransfer();
    const bytes = Uint8Array.from(atob(content), c => c.charCodeAt(0));
    clipboardData.items.add(new File([bytes], "paste.png", {type: "image/png"}));
    document.dispatchEvent(new ClipboardEvent("paste", {clipboardData}));
  }, fixture("uncertain.png"));
  await page.getByText("paste.png").waitFor();
  await page.getByRole("button", {name: "Remove screenshot"}).click();
  await page.locator("#address").fill("example.org/private-token");
  await page.getByText("Check domain", {exact: true}).click();
  await page.locator(".result details").first().waitFor();
  assert.equal(await page.locator(".result details").count(), 4);
  assert.match(await page.locator(".result").innerText(), /HTTPS assumed/);
  assert.equal(await page.locator(".result summary").filter({hasText:"Skipped"}).count(), 2);
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByText("Save report").click()]);
  const saved = fs.readFileSync(await download.path(),"utf8");
  assert.match(saved, /example.org/);
  assert.doesNotMatch(saved, /private-token|data:image/);
  await download.delete();
  assert.match(await page.locator("h2").innerText(), /No threat list match|Limited scan/);
  await save("dashboard");
  await page.setViewportSize({width: 375, height: 780});
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.setViewportSize({width: 1120, height: 820});
  await page.locator("#address").fill("https://www.paypal.com/");
  await page.locator("input[type=file]").setInputFiles("data/processed/demo/paypal.png");

  await page.getByText("Scan page", {exact: true}).click();
  await page.getByText("Brand heatmap", {exact:true}).click();
  await page.locator('figure img[alt="Grad-CAM for PayPal"]').waitFor();
  await page.locator(".result details").last().locator("summary").click();
  assert.match(await page.locator(".result").innerText(), /PayPal/);
  assert.match(await page.locator(".message").innerText(), /known PayPal login/);
  await save("heatmap");
  await page.getByText("Original", {exact:true}).click();
  await page.locator('figure img[alt="Selected screenshot"]').waitFor();
  await page.locator("#address").fill("https://unrelated.example");
  await page.getByText("Scan page", {exact:true}).click();
  await page.locator(".result[data-state=warning]").waitFor();
  assert.match(await page.locator(".result").innerText(), /Possible impersonation/);
  await page.getByText("Clear", {exact:true}).click();
  assert.equal(await page.locator("#address").inputValue(), "");
  assert.equal(await page.locator("figure").count(), 0);
  await page.getByText("Performance", {exact: true}).click();
  await page.locator(".simulator").waitFor();
  assert.equal(new URL(page.url()).hash, "#performance");
  const summary = () => page.locator(".summaryPanel").innerText();
  assert.match(await summary(), /392 of 501/);
  await save("performance");
  await page.getByText("Strong warnings only", {exact: true}).click();
  assert.match(await summary(), /175 of 501/);
  await page.getByText("Explore the four outcomes").click();
  await page.getByRole("button", {name:/False alarm/}).click();
  assert.match(await page.locator(".pvSplit").first().innerText(), /False alarm · 17/);
  const slider = page.locator("#cutoff");
  await slider.press("End");
  assert.match(await summary(), /no warnings/i);
  await slider.press("Home");
  assert.match(await summary(), /501 of 501/);
  await page.getByRole("button",{name:"Reset"}).click();
  assert.equal(await slider.inputValue(),"518");
  await page.getByText("Brand recognition", {exact:true}).click();
  await page.locator(".brandLine").filter({hasText:"Microsoft"}).click();
  assert.match(await page.locator(".more").innerText(), /correctly 30 times/);
  await page.getByText("Detection curves and scores").click();
  await page.getByText("Precision vs recall").click();
  await page.getByText("Brand model training and comparison").click();
  await page.getByText("Loss",{exact:true}).click();
  await page.getByRole("slider", {name:"Training epoch"}).press("End");
  assert.match(await page.locator(".more").innerText(), /Epoch 11 of 11/);
  for (const width of [320, 375, 768, 1120]) {
    await page.setViewportSize({width,height:820});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Overflow at "+width);
  }
  await page.reload();
  await page.locator(".simulator").waitFor();
  await page.getByRole("button", {name:"Scanner",exact:true}).click();
  await page.locator("#address").waitFor();
  console.log("Dashboard link, image, Grad-CAM and metrics passed");

  await page.addInitScript(image => {
    window.fixture = {url: "https://www.paypal.com/path?private-token", image, count: 0};
    window.chrome.tabs = {
      query: async () => [{id: 1, windowId: 1, url: window.fixture.url}],
      captureVisibleTab: async () => {
        const f = window.fixture;
        f.count++;
        if (f.change) f.url = "https://changed.example/";
        if (f.blocked) throw Error();
        return "data:image/png;base64," + f.image;
      }
    };
  }, fixture("paypal.png"));
  await page.setViewportSize({width:356,height:600});
  await page.goto(root + "/extension/popup.html");
  const rescan = page.getByRole("button", {name:"Rescan"});
  async function settled() {
    await page.locator("header button:enabled").waitFor();
    assert.ok(await page.evaluate(() => document.body.scrollHeight <= 600 && document.body.scrollWidth <= 356));
    return page.locator("h2").innerText();
  }
  async function check(properties) {
    await page.evaluate(props => Object.assign(window.fixture, props), properties);
    await rescan.click();
    return settled();
  }
  await settled();
  await page.locator("summary").click();
  assert.match(await page.locator("details").innerText(), /PayPal/);
  assert.equal(await check({url:"https://unrelated.example"}), "Possible impersonation");
  await save("mismatch", page.locator("#root"));
  await check({url:"https://unrelated.example", image:fixture("uncertain.png")});
  assert.equal(await page.locator(".host").innerText(), "unrelated.example");
  assert.doesNotMatch(await page.locator("body").textContent(), /PayPal|Microsoft|Yahoo|Dropbox|%/);
  await save("popup", page.locator("#root"));
  await page.locator("summary").click();
  await save("expanded", page.locator("#root"));
  const before = calls.length;
  await page.getByText("Check a link", {exact:true}).click();
  await page.locator("#address").fill("example.org/private-token");
  await page.getByText("Check", {exact:true}).click();
  assert.match(await settled(), /No threat list match|Limited scan/);
  assert.deepEqual(calls.slice(before), ["/check-host"]);
  await save("link", page.locator("#root"));
  await page.getByText("Scan tab", {exact:true}).click();
  await settled();
  assert.equal(await check({blocked:true}), "Scan incomplete");
  assert.equal(await check({blocked:false, change:true}), "Scan incomplete");
  assert.match(await page.locator(".message").innerText(), /Page changed/);
  assert.equal(await check({url:"chrome://settings", change:false}), "Scan incomplete");
  assert.equal(await check({url:"http://unrelated.example/"}), "Unencrypted connection");
  const list = "data/processed/tif-mini.txt";
  if (fs.existsSync(list)) {
    const item = fs.readFileSync(list,"utf8").split(/\r?\n/).find(line => line && !line.startsWith("#"));
    const captures = await page.evaluate(() => window.fixture.count);
    assert.equal(await check({url:"https://" + item + "/"}), "Domain on threat list");
    assert.equal(await page.evaluate(() => window.fixture.count), captures);
    console.log("Listed host skipped capture");
  }
  assert.deepEqual(errors, []);
  console.log("Popup checks passed");
}

(async () => {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "pv-edge-"));
  const edge = spawn(process.env.PV_EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    ["--headless", "--disable-background-networking", "--disable-gpu", "--no-first-run",
      "--user-data-dir=" + profile, "--remote-debugging-port=0", "about:blank"], {windowsHide: true});
  let browser;
  try {
    const endpoint = await new Promise((resolve,reject) => {
      const timer = setTimeout(() => reject(Error("Edge startup timed out")), 12000);
      edge.on("error", reject);
      edge.stderr.on("data", chunk => {
        const match = String(chunk).match(/DevTools listening on (ws:\/\/\S+)/);
        if (match) {clearTimeout(timer); resolve(match[1]);}
      });
    });
    browser = await chromium.connectOverCDP(endpoint);
    await run(browser);
  } finally {
    if (browser?.isConnected()) {
      const session = await browser.newBrowserCDPSession();
      await session.send("Browser.close").catch(() => {});
      await browser.close();
    }
    if (edge.exitCode === null) {
      await new Promise(resolve => {
        const timer = setTimeout(() => { edge.kill(); resolve(); }, 3000);
        edge.once("exit", () => { clearTimeout(timer); resolve(); });
      });
    }
    // Remove only the temporary profile created by this test.
    if (path.dirname(profile) === path.resolve(os.tmpdir()) && path.basename(profile).startsWith("pv-edge-")) {
      try { fs.rmSync(profile, {recursive:true,force:true,maxRetries:5,retryDelay:200}); }
      catch (err) {
        if (!["EPERM","EBUSY","ENOTEMPTY"].includes(err.code)) throw err;
        console.warn("Windows still holds temporary Edge profile files.");
      }
    }
  }
})().catch(e => {console.error(e);process.exitCode=1;});
