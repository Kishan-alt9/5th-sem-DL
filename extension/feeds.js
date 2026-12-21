import {feeds, parseHosts, feedRules, belongs} from "./reputation.mjs";
const dnr = chrome.declarativeNetRequest;
const interval = 12 * 60;
let running;
async function update() {
  const local = chrome.storage.local;
  const suffixes = new Set((__BROWSER_MODELS__?.suffixes || "").split(/\r?\n/));
  const old = await dnr.getDynamicRules();
  for (const feed of feeds) {
    const key = "feed-"+feed.key;
    const previous = (await local.get(key))[key] || {};
    try {
      const response = await fetch(feed.url, {credentials:"omit", redirect:"error",
        cache:"no-store",referrerPolicy:"no-referrer", signal:AbortSignal.timeout(25000)});
      if (!response.ok || +response.headers.get("Content-Length") > 16000000) throw Error();
      const body = await response.text();
      if (body.length > 16000000) throw Error();
      const hosts = parseHosts(body,feed,suffixes);
      if (previous.count && hosts.length < previous.count/4) throw Error();
      const removeRuleIds = old.filter(r=>belongs(r.id,feed)).map(r=>r.id);
      const addRules = feedRules(feed,hosts,chrome.runtime.getURL("warning.html"));
      await dnr.updateDynamicRules({removeRuleIds,addRules});
      await local.set({[key]:{updated:Date.now(), count:hosts.length}});
    } catch {
      await local.set({[key]:{...previous,failed:Date.now()}});
    }
  }
}
export function refresh() {
  if (!running) running = update().finally(()=>{running=null;});
  return running;
}
export function scheduleFeeds() {
  async function start() {
    await chrome.storage.local.setAccessLevel({accessLevel:"TRUSTED_CONTEXTS"});
    await chrome.alarms.create("feeds",{periodInMinutes:interval});
    const state = await chrome.storage.local.get(feeds.map(f=>"feed-"+f.key));
    if (feeds.some(f=>Date.now()-(state["feed-"+f.key]?.updated||0)>=interval*60000)) await refresh();
  }
  chrome.runtime.onInstalled.addListener(start);
  chrome.runtime.onStartup.addListener(start);
  chrome.alarms.onAlarm.addListener(a=>{if(a.name==="feeds") refresh();});
}
