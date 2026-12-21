import {allowRule,loginWarning} from "./reputation.mjs";
import {scheduleFeeds,refresh} from "./feeds.js";
const dnr = chrome.declarativeNetRequest;
const session = chrome.storage?.session;
const visitKey = tabId=>"visit-"+tabId;
const warningKey = tabId=>"warning-"+tabId;
const ruleIds = Array.from({length:100},(_,i)=>i+1);
export async function trusted() {
  const rules = await dnr.getDynamicRules({ruleIds});
  return rules.filter(r=>r.action.type==="allow").map(r=>({
    id:r.id, host:r.condition.regexFilter.split("//")[1].split("(")[0].replaceAll("\\.","." )
  }));
}
let edits = Promise.resolve();
function serialize(edit) {
  const result = edits.then(edit);
  edits = result.catch(()=>{});
  return result;
}
async function changeTrust(host, enable) {
  const list = await trusted();
  const old = list.find(row=>row.host===host);
  if (enable && !old) {
    const id = ruleIds.find(n=>!list.some(row=>row.id===n));
    if (!id) throw Error("Trust list is full. Remove a site first.");
    await dnr.updateDynamicRules({addRules:[allowRule(host,id)]});
  }
  if (!enable && old) await dnr.updateDynamicRules({removeRuleIds:[old.id]});
}
async function once(tabId, host) {
  const id = tabId+1;
  await dnr.updateSessionRules({removeRuleIds:[id],addRules:[allowRule(host,id,tabId)]});
  await chrome.alarms.create("expire-"+tabId,{when:Date.now()+60000});
}
async function consume(tabId, navigation) {
  const id = tabId+1;
  const [pending] = await dnr.getSessionRules({ruleIds:[id]});
  const key = visitKey(tabId);
  if (pending) {
    await dnr.updateSessionRules({removeRuleIds:[id]});
    await chrome.alarms.clear("expire-"+tabId);
    if (navigation && new RegExp(pending.condition.regexFilter).test(navigation.url)) {
      await session.set({[key]:navigation.documentId});
      return;
    }
  }
  await session.remove(key);
}
export async function protectLogin(site,sender) {
  const reason = loginWarning(site);
  if (!reason || !dnr) return;
  const tabId = sender.tab.id;
  const url = new URL(sender.url);
  const key = visitKey(tabId);
  await edits;
  if ((await session.get(key))[key]===sender.documentId || (await trusted()).some(r=>r.host===url.hostname)) return;
  const target = chrome.runtime.getURL("warning.html");
  const token = crypto.randomUUID();
  await session.set({[warningKey(tabId)]:{token, url:url.href, reason}});
  const frame = await chrome.webNavigation.getFrame({tabId,frameId:0});
  if (frame?.documentId===sender.documentId && frame.url===sender.url)
    await chrome.tabs.update(tabId,{url:target+"#login/"+token});
}
export function installProtection() {
  if (!dnr) return;
  scheduleFeeds();
  chrome.webNavigation.onCommitted.addListener(nav=>{
    if (nav.frameId!==0) return;
    serialize(()=>consume(nav.tabId,nav));
    if (!nav.url.startsWith(chrome.runtime.getURL("warning.html"))) session.remove(warningKey(nav.tabId));
  });
  chrome.tabs.onRemoved.addListener(id=>{
    serialize(()=>consume(id));
    session.remove(warningKey(id));
  });
  chrome.alarms.onAlarm.addListener(a=>{
    if (a.name.startsWith("expire-")) serialize(()=>consume(Number(a.name.slice(7))));
  });
  chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
    if (sender.id!==chrome.runtime.id || sender.frameId>0) return;
    const from = sender.url?.split("#")[0];
    const popup = from===chrome.runtime.getURL("popup.html");
    const warning = from===chrome.runtime.getURL("warning.html") && sender.tab;
    if (!popup && !warning) return;
    let task;
    if (popup && msg.type==="refresh") task=refresh();
    else if (popup && msg.type==="revoke") task=serialize(()=>changeTrust(msg.host,false));
    else if (warning && msg.type==="trust") task=serialize(()=>changeTrust(msg.host,true));
    else if (warning && msg.type==="once") task=serialize(()=>once(sender.tab.id,msg.host));
    else return;
    task.then(()=>reply({ok:true}),()=>reply({ok:false}));
    return true;
  });
}
