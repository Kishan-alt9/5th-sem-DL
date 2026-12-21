import {feeds,belongs} from "./reputation.mjs";
export const ruleIds = Array.from({length:100},(_,i)=>i+1);
export async function trusted() {
  const rules = await chrome.declarativeNetRequest.getDynamicRules({ruleIds});
  return rules.filter(r=>r.action.type==="allow").map(r=>({
    id:r.id, host:r.condition.regexFilter.split("//")[1].split("(")[0].replaceAll("\\.","." )
  }));
}

export const feedForScript = id => id%2===1 && feeds.find(f=>belongs(id,f));
export async function activity(tabId,since) {
  if (!Number.isFinite(since)) return null;
  try {
    const {rulesMatchedInfo} = await chrome.declarativeNetRequest.getMatchedRules({tabId,minTimeStamp:since});
    const key = "scripts-"+tabId;
    const rows = (await chrome.storage.session.get(key))[key]||[];
    return feeds.map(f=>{
      const matches=rulesMatchedInfo.filter(m=>feedForScript(m.rule.ruleId)===f);
      const hosts=rows.filter(r=>r.when>=since && matches.some(m=>m.rule.ruleId===r.id)).map(r=>r.host);
      return {name:f.name,key:f.key,count:matches.length,hosts};
    });
  } catch {return null;}
}
