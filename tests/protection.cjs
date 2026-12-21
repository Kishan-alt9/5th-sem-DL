// Native, isolated browser. Both feed downloads are stubbed before the worker starts.
// Every synthetic hostname resolves to a loopback server. Never visit a listed site.
const {chromium}=require("../frontend/node_modules/playwright-core");
const fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const assert=require("node:assert/strict");
const http=require("node:http");
const work=fs.mkdtempSync(path.join(process.cwd(),"models","pv-protect-"));
const ext=path.join(work,"extension");
let browser,edge;
let scripts=0, visits=0, ctx;
const server=http.createServer((req,res)=>{
  if(req.url==="/test.js") {scripts++;res.end("window.scriptRan=true");return;}
  if(req.url.startsWith("/visit")) visits++;
  res.setHeader("Content-Type","text/html");
  res.end('<h1>Local test</h1>'+(req.url==="/login"?
    '<form action="/local"><input type=password disabled></form>':
    req.url==="/scripts"?'<script src="http://mal0.example.org:'+server.address().port+'/test.js"></script>':""));
});
async function main() {
  await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
  const url=(h,p)=>"http://"+h+".example.org:"+server.address().port+p;
  fs.cpSync("extension",ext,{recursive:true});
  const workerFile=path.join(ext,"dist/worker.js");
  fs.writeFileSync(workerFile,String.raw`
globalThis.fetch=async url=>{
  if(globalThis.rejectFeed) return new Response("<html>bad feed</html>");
  const prefix=url.includes("urlhaus")?"0.0.0.0 mal":"bad";
  return new Response(Array.from({length:2501},(_,i)=>prefix+i+".example.org").join("\n"));
};
` +fs.readFileSync(workerFile,"utf8"));
  const extensionFlags=["--no-proxy-server","--host-resolver-rules=MAP *.example.org 127.0.0.1, MAP * ~NOTFOUND, EXCLUDE localhost",
    "--disable-extensions-except="+ext,"--load-extension="+ext];
  edge = require("node:child_process").spawn(process.env.PV_EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    ["--headless=new", ...extensionFlags, "--disable-background-networking", "--disable-gpu", "--no-first-run",
      "--user-data-dir=" + path.join(work,"profile"), "--remote-debugging-port=0", "about:blank"], {windowsHide: true});

    const endpoint = await new Promise((resolve,reject) => {
      const timer = setTimeout(() => reject(Error("Edge startup timed out")), 12000);
      edge.on("error", reject);
      edge.stderr.on("data", chunk => {
        const match = String(chunk).match(/DevTools listening on (ws:\/\/\S+)/);
        if (match) {clearTimeout(timer); resolve(match[1]);}
      });
    });
    browser = await chromium.connectOverCDP(endpoint);
  ctx=browser.contexts()[0];
  ctx.setDefaultTimeout(8000);
  const worker=ctx.serviceWorkers().find(w=>w.url().endsWith("/dist/worker.js"))||await ctx.waitForEvent("serviceworker",{predicate:w=>w.url().endsWith("/dist/worker.js")});
  const base=new URL(worker.url()).host;
  const page=await ctx.newPage();
  for(let i=0;i<60;i++){
    if(await worker.evaluate(async()=> (await chrome.declarativeNetRequest.getDynamicRules()).length===8)) break;
    await page.waitForTimeout(100);
  }
  const state=await worker.evaluate(async()=>chrome.storage.local.get(null));
  assert.equal(state["feed-phishing"]?.count,2501,JSON.stringify(state));
  assert.equal(state["feed-malware"]?.count,2501);
  async function block(dest,reason) {
    await page.goto(dest).catch(()=>{});
    await page.locator("#host").waitFor();
    assert.match(await page.locator("#reason").innerText(),reason);
    assert.equal(await page.locator("#host").innerText(),new URL(dest).hostname);
    assert.equal(page.url(),"chrome-extension://"+base+"/warning.html");
  }
  await page.goto(url("clear","/hover"));
  await page.evaluate(href=>{
    const a=document.createElement("a");
    a.href=href;a.textContent="Preview me";document.body.append(a);
  },url("bad0","/visit?private-token"));
  const anchor=page.locator("a");
  await anchor.hover();
  await page.locator("[data-phishvision-preview]").waitFor();
  assert.equal(visits,0);
  await page.keyboard.press("Escape");
  await page.locator("[data-phishvision-preview]").waitFor({state:"detached"});
  await anchor.focus();
  await page.locator("[data-phishvision-preview]").waitFor();
  await anchor.evaluate(a=>a.href="/other");
  await page.locator("[data-phishvision-preview]").waitFor({state:"detached"});
  console.log("Hover, keyboard focus, dismissal and changed link passed without navigation");
  const dest=url("bad0","/visit?check=1");
  await block(dest,/steal/);
  assert.equal(visits,0);
  await page.locator("summary").click();
  await page.locator("#once").click();
  await page.waitForURL(dest);
  assert.equal(visits,1);
  await block(dest,/steal/);
  await page.locator("summary").click();
  await page.locator("#trust").click();
  await page.waitForURL(dest);
  await page.reload();
  assert.equal(visits,3);
  await block(url("sub.bad0","/visit"),/steal/);
  await block(url("mal0","/visit"),/harmful/);
  console.log("Navigation blocked before request, continue once, exact trust and malware warning passed");
  await page.goto(url("clear","/scripts"));
  assert.equal(scripts,0);
  const matched=await worker.evaluate(async()=>{
    const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
    return (await chrome.declarativeNetRequest.getMatchedRules({tabId:tab.id})).rulesMatchedInfo.map(m=>m.rule.ruleId);
  });
  assert.ok(matched.includes(20001));
  const active=await worker.evaluate(async()=> (await chrome.tabs.query({active:true,currentWindow:true}))[0].id);
  const popup=await ctx.newPage();
  await popup.addInitScript(id=>{chrome.tabs.query=async()=>[await chrome.tabs.get(id)];},active);
  await popup.goto("chrome-extension://"+base+"/popup.html");
  const capture=async name=>{
    if(process.env.PV_SCREEN_DIR) await popup.locator("#root").screenshot({path:path.join(process.env.PV_SCREEN_DIR,name+".png")});
  };
  const back=popup.getByRole("button",{name:"Back to summary"});
  await popup.getByText("View full report").waitFor();
  assert.equal(await popup.locator("details").count(),0);
  assert.equal(await popup.locator(".stats b").last().innerText(),"1");
  await capture("home");
  await popup.getByRole("button",{name:/Scripts blocked/}).click();
  const details=await popup.locator(".blocks[open]").innerText();
  assert.match(details,/1 blocked/);
  assert.match(details,/mal0.example.org/);
  assert.doesNotMatch(details,/test.js/);
  await back.click();
  await popup.getByRole("button",{name:"Settings"}).click();
  await capture("settings");
  await popup.getByText("Remove",{exact:true}).click();
  await popup.getByText("No saved exceptions.").waitFor();
  await back.click();
  await page.goto(url("clear","/ordinary"));
  // Exercise an HTTPS article summary without contacting the address.
  await popup.evaluate(()=>{
    const query=chrome.tabs.query;
    chrome.tabs.query=async()=>[{...(await query())[0],url:"https://example.org/"}];
  });
  await page.evaluate(()=>{
    document.querySelector("h1").textContent="Latest news and articles";
    for(let i=0;i<30;i++) document.body.append(Object.assign(document.createElement("a"),{href:"#article-"+i}));
  });
  await popup.getByText("Rescan").click();
  await popup.getByText("No obvious warning signs").waitFor();
  assert.equal(await popup.locator(".stats b").last().innerText(),"0");
  assert.equal(await popup.locator(".advisories").count(),0);
  assert.ok(await popup.locator("#root").evaluate(el=>el.scrollHeight<400));
  await capture("ordinary");
  await popup.getByRole("button",{name:"Settings"}).click();
  await worker.evaluate(()=>{globalThis.rejectFeed=true;});
  await popup.getByText("Update lists",{exact:true}).click();
  await popup.getByText(/Update failed/).first().waitFor();
  assert.equal(await worker.evaluate(async()=> (await chrome.declarativeNetRequest.getDynamicRules()).length),8);
  await back.click();
  await popup.getByText(/Check threat list updates/).waitFor();
  console.log("Invalid refresh retained both cached feeds");
  await page.evaluate(()=>{
    const shop=document.createElement("section");
    shop.innerHTML='<button>Buy now</button><p>85% off</p><form action="https://first.example.org"><input autocomplete="cc-number" disabled></form>';
    shop.querySelector("input").value="private-token";
    document.body.append(shop);
  });
  const checks=()=>worker.evaluate(async id=>(await chrome.tabs.sendMessage(id,{type:"pv-privacy"})).checks,active);
  const first=await checks();
  assert.equal(first.seenCard,true);
  assert.equal(first.shop.length,1);
  assert.equal(first.review,false);
  await page.evaluate(()=>{
    document.querySelector("p").textContent="85% off. Only 2 left";
    document.forms[0].action="https://different.example.org/private-token";
  });
  const updated=await checks();
  assert.equal(updated.review,true);
  assert.equal(updated.shop.length,2);
  assert.match(updated.payment.join(" "),/changed where it sends/);
  assert.doesNotMatch(JSON.stringify(updated),/private-token|different.example|85%/);
  await page.evaluate(()=>{
    const form=document.forms[0];
    const replacement=form.cloneNode(true);
    replacement.action="https://replacement.example.org";
    form.replaceWith(replacement);
  });
  assert.equal((await checks()).risk,true);
  await popup.reload();
  await popup.getByText(/changed where it sends/).waitFor();
  await popup.getByText("View full report").click();
  await capture("report");
  await popup.locator(".checks summary").click();
  assert.match(await popup.locator(".checks").innerText(),/changed where it sends/);
  assert.match(await popup.locator(".message").innerText(),/Pause before paying/);
  await popup.getByText("Domain patterns",{exact:false}).first().waitFor();
  console.log("Shop context, card destination change, popup and privacy passed");
  await popup.close();
  await block(dest,/steal/);
  console.log("Popup stats, script host and trust removal passed");
  console.log("Script blocked before request and browser match recorded");
  await page.goto(url("clear","/login"));
  await page.locator("#host").waitFor();
  assert.match(await page.locator("#reason").innerText(),/encryption/);
  await page.locator("summary").click();
  await page.locator("#once").click();
  await page.waitForURL(url("clear","/login"));
  await page.waitForTimeout(1100);
  assert.equal(page.url(),url("clear","/login"));
  console.log("Local login interstitial and one-document exception passed");
}
main().catch(async e=>{
  const p=ctx?.pages().at(-1);
  if(p) console.error(await p.locator("body").innerText({timeout:1000}).catch(()=>"blank"));
  console.error(e);process.exitCode=1;
}).finally(async()=>{
  if(browser?.isConnected()) {
    await (await browser.newBrowserCDPSession()).send("Browser.close").catch(()=>{});
    await browser.close();
  }
  if(edge && edge.exitCode===null) await new Promise(resolve=>{
    const timer=setTimeout(()=>{edge.kill();resolve();},3000);
    edge.once("exit",()=>{clearTimeout(timer);resolve();});
  });
  server.close();
  if(path.dirname(work)===path.resolve("models") && path.basename(work).startsWith("pv-protect-"))
    fs.rmSync(work,{recursive:true,force:true,maxRetries:4,retryDelay:250});
});
