// Run from the project root after building. Uses an isolated Edge profile and a local API.
// Default: simulated Chrome messaging and screenshots, real local inference.
// PV_NATIVE=1: load the unpacked extension in Edge with a server on port 8000.
const { chromium } = require("../frontend/node_modules/playwright-core");
const { spawn } = require("node:child_process");
const fs = require("node:fs"), path = require("node:path"), os = require("node:os");
const assert = require("node:assert/strict");
const root = "http://127.0.0.1:" + (process.env.PV_TEST_PORT || 8000);
const fixture = name => fs.readFileSync("data/processed/demo/" + name).toString("base64");

async function nativeBadge(browser) {
  const ctx = browser.contexts()[0];
  const page = await ctx.newPage();
  await page.goto(root);
  const worker = ctx.serviceWorkers().find(w => w.url().endsWith("dist/worker.js")) ||
    await ctx.waitForEvent("serviceworker", {timeout:12000});
  assert.ok(worker.url().endsWith("dist/worker.js"));
  const tabId = await worker.evaluate(async () =>
    (await chrome.tabs.query({active:true, currentWindow:true}))[0].id);
  async function waitBadge(expected) {
    for (let i=0; i<90; i++) {
      const badge = await worker.evaluate(tabId => chrome.action.getBadgeText({tabId}), tabId);
      if (badge === expected) return;
      await page.waitForTimeout(500);
    }
    throw Error("No badge " + expected);
  }
  // The initial page uses HTTP. No form is ever submitted or filled.
  await waitBadge("?");
  await page.evaluate(() => {
    const f = document.createElement("form");
    f.action = "https://destination.invalid/first";
    const field = document.createElement("input");
    field.type = "password";
    field.disabled = true;
    f.appendChild(field);
    document.body.appendChild(f);
  });
  await page.waitForTimeout(2100);
  await page.evaluate(() => { document.forms[document.forms.length-1].action = "http://destination.invalid/next"; });
  await waitBadge("!");
  const flags = await worker.evaluate(async tabId =>
    (await chrome.tabs.sendMessage(tabId, {type:"pv-summary"}, {frameId:0})).flags, tabId);
  assert.ok(flags.targetChanged && flags.latePassword && flags.insecurePassword);
  console.log("Native extension observer, live form change and high-risk badge passed");
}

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
      assert.ok(!JSON.stringify(req.headers()).includes("Hotjar"));
      calls.push(url.pathname);
    }
    return route.continue();
  });
  await page.goto(root);
  await page.locator(".scopeHint").waitFor();
  await save("initial");
  await page.goto(root+"/#demo");
  const shop=page.locator(".shopDemo");
  for(const [i,pattern] of [/No matching/,/Check this shop/,/changed where it sends/,/card fields/].entries()){
    await shop.locator("button").nth(i).click();
    assert.match(await shop.locator(".report").innerText(),pattern);
  }
  await save("shop",shop);
  const levels = [];
  for (const label of ["Read an article", "Add a sign-in form", "Change its destination"]) {
    await page.getByRole("button", {name:label}).click();
    await page.locator(".pageExample:not(.shopDemo) button:enabled").first().waitFor();
    assert.match(await page.locator(".pageExample:not(.shopDemo)").innerText(), /Final neural score/);
    levels.push(await page.locator(".pageExample:not(.shopDemo) .message h2").innerText());
    console.log(label, levels.at(-1));
    await save("example-" + label.split(" ")[0]);
  }
  assert.match(await page.locator(".pageExample:not(.shopDemo)").innerText(), /High risk/);
  assert.match(await page.locator(".pageExample:not(.shopDemo)").innerText(), /Destination changed/);
  assert.deepEqual(levels, ["Low risk signals", "Suspicious patterns", "High risk"]);
  const headingScore = page.locator(".pageExample:not(.shopDemo) .signals dd").nth(2);
  const originalText = await headingScore.innerText();
  await page.getByLabel("Use a sign-in heading").check();
  await page.locator(".pageExample:not(.shopDemo) button:enabled").first().waitFor();
  assert.notEqual(await headingScore.innerText(), originalText);
  for (const [i,expected] of ["Login address matches","Possible impersonation","Unable to verify"].entries()) {
    await page.locator(".cases button").nth(i).click();
    await page.locator(".demo .identity").waitFor();
    assert.equal(await page.locator(".demo .identity").innerText(),expected);
    console.log(expected, await page.locator(".demo .identity ~ dl").innerText());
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
  assert.equal(await page.locator(".result details").count(), 5);
  assert.match(await page.locator(".result").innerText(), /HTTPS assumed/);
  assert.equal(await page.locator(".result summary").filter({hasText:"Skipped"}).count(), 3);
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByText("Save report").click()]);
  const saved = fs.readFileSync(await download.path(),"utf8");
  assert.match(saved, /example.org/);
  assert.doesNotMatch(saved, /private-token|data:image/);
  await download.delete();
  assert.match(await page.locator("h2").innerText(), /Address only/);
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
  assert.match(await page.locator(".message").innerText(), /High risk|Suspicious patterns/);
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
  await page.locator(".liveMetrics").waitFor();
  const current = page.locator(".liveMetrics");
  const mode = page.getByRole("button", {name:"High risk only", exact:true});
  assert.equal(await current.locator(".caught .marked").count(), 94);
  assert.equal(await current.locator(".mistakes .marked").count(), 8);
  assert.match(await current.innerText(), /1,141 of 1,213/);
  await save("everyday");
  await mode.click();
  assert.equal(await current.locator(".caught .marked").count(), 75);
  assert.equal(await current.locator(".mistakes .marked").count(), 2);
  assert.match(await current.innerText(), /298 slipped through/);
  await page.getByText("How many warnings were right?").click();
  await page.getByText("What did the test measure?").click();
  await page.getByText("Can it recognize a brand from a screenshot?").click();
  assert.match(await page.locator(".performance").innerText(), /915 were correct .96.6%/);
  assert.match(await page.locator(".performance").innerText(), /397 times/);
  await page.getByRole("button", {name:"All warnings",exact:true}).click();
  assert.match(await page.locator(".performance").innerText(), /1,141 were correct .90.9%/);
  await page.getByText("Earlier visual model and training charts").click();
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
  await page.locator(".liveMetrics").waitFor();
  await page.getByText("Earlier visual model and training charts").click();
  await page.locator(".simulator").waitFor();
  await page.getByRole("button", {name:"Scanner",exact:true}).click();
  await page.locator("#address").waitFor();
  console.log("Dashboard link, image, Grad-CAM and metrics passed");

  await require("./observer.cjs")(page, root);
  await page.addInitScript(image => {
    window.fixture = {summary:window.sessionStorage.pv && JSON.parse(window.sessionStorage.pv), url: "https://www.paypal.com/path?private-token", image, count: 0};
    window.chrome.tabs = {
      sendMessage: async (id,msg) => msg.type === "pv-privacy" ? {...JSON.parse(sessionStorage.report), trackers:["Hotjar"]} : window.fixture.summary,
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
  const full=page.getByRole("button",{name:"View full report"});
  const back=page.getByRole("button",{name:"Back to summary"});
  const rescan = page.getByRole("button", {name:"Rescan"});
  async function settled() {
    await page.locator("header button:enabled").first().waitFor();
    assert.ok(await page.evaluate(() => document.body.scrollHeight <= 600 && document.body.scrollWidth <= 356));
    return page.locator("h2").innerText();
  }
  async function check(properties) {
    await page.evaluate(props => Object.assign(window.fixture, props), properties);
    if(await back.isVisible()) await back.click();
    await rescan.click();
    return settled();
  }
  await settled();
  assert.equal(await page.locator(".signals").isVisible(),false);
  assert.equal(await page.locator("details").count(),0);
  assert.match(await page.locator(".advisories").innerText(),/Avoid clicking/);
  assert.equal(await page.locator(".stats b").last().innerText(),"Unavailable");
  await page.getByRole("button",{name:/Possible trackers/}).click();
  assert.match(await page.locator(".privacy").innerText(),/Hotjar/);
  await back.click();
  await full.click();
  assert.match(await page.locator(".privacy").innerText(), /Use caution/);
  await save("privacy", page.locator("#root"));
  await page.locator(".privacy summary").first().click();
  assert.match(await page.locator(".privacy").innerText(), /Hotjar/);
  await page.locator(".privacy summary").last().click();
  assert.match(await page.locator(".privacy").innerText(), /file download/);
  await page.getByText("Technical details").click();
  assert.match(await page.locator(".signals").innerText(), /Heading NLP/);
  await page.getByText("Technical details").click();
  assert.equal(await page.evaluate(() => window.fixture.count), 0);
  const screenshot = page.getByText("Analyze visible screenshot");
  if(await full.isVisible()) await full.click();
  await screenshot.click();
  await settled();
  await page.getByText("Technical details").click();
  assert.match(await page.locator(".result > details[open]").filter({hasText:"Technical details"}).innerText(), /No mismatch detected/);
  await page.getByText("Technical details").click();
  await check({url:"https://unrelated.example"});
  if(await full.isVisible()) await full.click();
  await screenshot.click();
  assert.equal(await settled(), "Possible impersonation");
  await save("mismatch", page.locator("#root"));
  await check({url:"https://unrelated.example", image:fixture("uncertain.png")});
  if(await full.isVisible()) await full.click();
  await screenshot.click();
  await settled();
  assert.equal(await page.locator(".host").innerText(), "unrelated.example");
  assert.doesNotMatch(await page.locator("body").textContent(), /PayPal|Microsoft|Yahoo|Dropbox/);
  await save("popup", page.locator("#root"));
  await page.getByText("Technical details").click();
  await save("expanded", page.locator("#root"));
  await back.click();
  const before = calls.length;
  await page.getByText("Check a link", {exact:true}).click();
  await page.locator("#address").fill("example.org/private-token");
  await page.getByText("Check", {exact:true}).click();
  assert.match(await settled(), /Address only/);
  assert.deepEqual(calls.slice(before), [], "Local link checks should not call the server");
  await save("link", page.locator("#root"));
  await page.getByText("Scan tab", {exact:true}).click();
  await settled();
  await check({blocked:true});
  if(await full.isVisible()) await full.click();
  await screenshot.click();
  await settled();
  assert.match(await page.locator(".partial").innerText(), /couldn't capture/);
  await check({blocked:false, change:true});
  if(await full.isVisible()) await full.click();
  await screenshot.click();
  assert.equal(await settled(), "Scan incomplete");
  assert.match(await page.locator(".message").innerText(), /Page changed/);
  assert.equal(await check({url:"chrome://settings", change:false}), "Scan incomplete");
  assert.equal(await check({url:"http://unrelated.example/"}), "Unencrypted connection");
  assert.equal(await check({url:"https://login.yahoo.com.unrelated.example/"}), "Misleading address");
  assert.deepEqual(errors, []);
  console.log("Popup checks passed");
}

(async () => {
  const native = process.env.PV_NATIVE === "1";
  const extensionFlags = native ? ["--load-extension="+path.resolve("extension"),
    "--disable-extensions-except="+path.resolve("extension")] : [];
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "pv-edge-"));
  const edge = spawn(process.env.PV_EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    ["--headless=new", ...extensionFlags, "--disable-background-networking", "--disable-gpu", "--no-first-run",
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
    if (native) await nativeBadge(browser);
    else await run(browser);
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
