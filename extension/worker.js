import {feeds,belongs} from "./reputation.mjs";
import {installProtection, protectLogin} from "./protection.js";
import {inspect,preview} from "./scan.js";

const badges = {alert:["!", "#af242e"], warning:["?", "#98540c"], partial:["–", "#555b69"],
  neutral:["LOW", "#216054"]};

async function scan(message, sender) {
  const tabId = sender.tab.id;
  const url = new URL(sender.url);
  if (!["https:", "http:"].includes(url.protocol)) return false;
  let site;
  try {
    ({site} = await inspect(url, message.page));
  } catch {
    site = {level:"partial", title:"Local scanner unavailable"};
  }
  // Do not attach an earlier verdict to a different document or a newer page state.
  const active = await chrome.tabs.sendMessage(tabId, {type:"pv-current", id:message.id},
    {documentId:sender.documentId});
  if (!active) return false;
  if (message.review && ["neutral","partial"].includes(site.level))
    site={...site,level:"warning",title:"Review this page before continuing"};
  const [text, color] = badges[site.level] || badges.partial;
  await Promise.all([
    chrome.action.setBadgeBackgroundColor({tabId, color}),
    chrome.action.setBadgeText({tabId, text}),
    chrome.action.setTitle({tabId, title:"PhishVision · " + site.title})
  ]);
  await protectLogin(site,sender);
  return !!site.address;
}

async function checkLink(origin) {
  const result=preview(origin);
  if(!result) return null;
  // Chrome's unpacked-extension rule simulation makes no request.
  try {
    const {matchedRules}=await chrome.declarativeNetRequest.testMatchOutcome({
      url:origin+"/",type:"main_frame"
    });
    const feed=feeds.find(f=>matchedRules.some(rule=>belongs(rule.ruleId,f)));
    if(feed) return {label:"Reported for "+feed.key,warn:true};
  } catch { /* Only the hostname CNN is available on packaged builds. */ }
  return result;
}

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.frameId !== 0 || !sender.tab || sender.id !== chrome.runtime.id) return;
  if (message.type === "pv-link") {
    checkLink(message.origin).then(reply,()=>reply(null));
    return true;
  }
  if (message.type !== "pv-scan") return;
  scan(message, sender).then(reply, () => reply(false));
  return true;
});

installProtection();
