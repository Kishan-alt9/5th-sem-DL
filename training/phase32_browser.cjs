// Run in an isolated, offline Chromium page. Input is passed over stdin only.
const {chromium} = require("../frontend/node_modules/playwright-core");
const {buildSync} = require("../frontend/node_modules/esbuild");
const fs = require("node:fs");

async function main() {
  const input = JSON.parse(fs.readFileSync(0, "utf8"));
  const js = buildSync({entryPoints:["training/phase32.mjs"], bundle:true, write:false,
    format:"iife", globalName:"Candidate"}).outputFiles[0].text;
  const path = require("node:path");
  const profile = process.argv[2];
  if (!profile || !path.basename(profile).startsWith("pv-phase32-") ||
      fs.readdirSync(profile).length) throw Error("Expected a fresh temporary profile directory");
  const edge = require("node:child_process").spawn(process.env.PV_EDGE ||
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    ["--headless=new", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost", "--disable-background-networking", "--disable-gpu", "--no-first-run",
      "--user-data-dir=" + path.join(profile,"profile"), "--remote-debugging-port=0", "about:blank"], {windowsHide:true});
  let browser;
  try {
    const endpoint = await new Promise((resolve,reject) => {
      const file = path.join(profile, "profile", "DevToolsActivePort");
      let tries = 0;
      const timer = setInterval(() => {
        if (++tries > 150) { clearInterval(timer); reject(Error("Edge startup timed out")); return; }
        if (!fs.existsSync(file)) return;
        const [port, route] = fs.readFileSync(file, "utf8").trim().split(/\r?\n/);
        if (/^\d+$/.test(port) && /^\/devtools\/browser\/[a-f0-9-]+$/.test(route)) {
          clearInterval(timer);
          resolve("ws://127.0.0.1:" + port + route);
        }
      }, 100);
      edge.on("error", err => { clearInterval(timer); reject(err); });
    });
    browser = await chromium.connectOverCDP(endpoint);
    const page = await browser.newPage({offline:true});
    await page.addScriptTag({content:js});
    const results = await page.evaluate(({models, hosts}) => {
      const out = [];
      for (const model of models) {
        for (let i = 0; i < 64; i++) Candidate.score(hosts[i], model);
        const scores = [], times = [];
        for (let i = 0; i < hosts.length; i++) {
          const start = performance.now();
          scores.push(Candidate.score(hosts[i], model));
          times.push(performance.now() - start);
        }
        times.sort((a,b) => a-b);
        out.push({scores, median_ms:times[Math.floor(times.length * .5)],
          p95_ms:times[Math.floor(times.length * .95)]});
      }
      return out;
    }, input);
    process.stdout.write(JSON.stringify(results));
  } finally {
    if (browser) {
      await (await browser.newBrowserCDPSession()).send("Browser.close").catch(()=>{});
      await browser.close();
    }
    if (edge.exitCode === null) await new Promise(resolve => {
      const timer = setTimeout(()=>{edge.kill();resolve();},3000);
      edge.once("exit",()=>{clearTimeout(timer);resolve();});
    });
  }
}
main().catch(e => { console.error(e.message); process.exitCode = 1; });
