// Exercise both built scripts with a local DOM and simulated Chrome messaging.
const assert = require("node:assert/strict");

module.exports = async function observer(page, root) {
  await page.route(root+"/fixture", route => route.fulfill({contentType:"text/html",
    body:'<h1>Account access</h1><div contenteditable><h2>private-token</h2></div><button>Test</button>'}));
  await page.goto(root+"/fixture");
  await page.evaluate(() => {
    const listeners = [];
    const runtime = {id:"fixture", onMessage:{addListener:fn => listeners.push(fn)},
      sendMessage:message => new Promise(resolve => {
        window.payload = message.page;
        listeners[0](message, {frameId:0,id:"fixture",tab:{id:9},url:"https://example.org/private-token",
          documentId:"doc"},resolve);
      })};
    window.badges = [];
    Object.defineProperty(window.chrome,"runtime",{value:runtime, configurable:true});
    window.chrome.tabs = {sendMessage:async (id,message) =>
      new Promise(resolve => listeners[1](message,{},resolve))};
    window.chrome.action = {setBadgeBackgroundColor:async()=>{},setTitle:async()=>{},
      setBadgeText:async ({text})=>window.badges.push(text)};
  });
  await page.addScriptTag({path:"extension/dist/worker.js"});
  await page.addScriptTag({path:"extension/dist/content.js"});
  await page.waitForFunction(() => window.badges.length > 0);
  const report = await page.evaluate(async () => {
    const section = document.createElement("section");
    section.innerHTML = '<a href="http://example.invalid/ignored.exe">Regular</a><a rel="sponsored" href="http://example.invalid/private-token.exe">Ad</a>';
    document.body.appendChild(section);
    const result = await chrome.tabs.sendMessage(9,{type:"pv-privacy"});
    section.remove();
    sessionStorage.report = JSON.stringify(result);
    return result;
  });
  assert.equal(report.links,1);
  assert.equal(report.concerns.length,2);
  assert.doesNotMatch(JSON.stringify(report),/private-token|example.invalid/);
  const first = await page.evaluate(() => {
    sessionStorage.pv = JSON.stringify(window.payload);
    return window.payload;
  });
  assert.equal(first.words.length,256);
  const bits = Buffer.alloc(128);
  for (const word of ["account","access"]) {
    let h = 0;
    for (const c of word) h = (h*31+c.charCodeAt(0))%1024;
    bits[h>>3] |= 1 << (h&7);
  }
  assert.equal(first.words,bits.toString("hex"));
  assert.equal(first.flags.seenPassword, false);
  await page.evaluate(() => {
    const f = document.createElement("form");
    f.action = "/local-only";
    const input = document.createElement("input");
    input.type="password";
    input.disabled=true;
    input.value="private-token";
    f.appendChild(input);
    document.body.appendChild(f);
  });
  await page.waitForFunction(() => window.payload.flags.latePassword && window.badges.length >= 2);
  await page.evaluate(() => document.querySelector("form").action="http://destination.invalid/private-token");
  await page.waitForFunction(() => window.payload.flags.targetChanged && window.badges.length >= 3);
  const last = await page.evaluate(() => ({payload:window.payload, badge:window.badges.at(-1)}));
  const clues=await page.evaluate(async()=> (await chrome.tabs.sendMessage(9,{type:"pv-privacy"})).checks);
  assert.equal(clues.behavior.length,4);
  assert.doesNotMatch(JSON.stringify(clues),/private-token|destination.invalid/);
  assert.equal(last.badge,"!");
  assert.equal(last.payload.flags.externalPassword,true);
  assert.equal(last.payload.flags.insecurePassword,true);
  assert.doesNotMatch(JSON.stringify(last.payload), /private-token|destination|access/);
  console.log("Auto-scan, hashed headings, behavior, badge and value privacy passed");
};
