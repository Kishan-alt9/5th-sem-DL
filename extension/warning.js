import {feeds,matches} from "./reputation.mjs";
const el = id=>document.getElementById(id);
el("leave").onclick = ()=>location.replace("about:blank");
async function show() {
  const raw = location.hash.slice(1);
  history.replaceState(null,"",location.pathname);
  if (top!==self || !raw.includes("/")) throw Error();
  const key = raw.slice(0,raw.indexOf("/"));
  const payload = raw.slice(key.length+1);
  const tab = await chrome.tabs.getCurrent();
  let url, reason, source;
  if (key==="login") {
    const field = "warning-"+tab.id;
    const info = (await chrome.storage.session.get(field))[field];
    if (!info || info.token!==payload) throw Error();
    url = new URL(info.url);
    reason=info.reason;
    source="Local sign-in check. The page had already started loading.";
  } else {
    url = new URL(payload);
    const feed=feeds.find(f=>f.key===key);
    if (!feed || !matches(url.hostname,await chrome.declarativeNetRequest.getDynamicRules(),feed)) throw Error();
    reason=key==="phishing" ? "This address was reported for trying to steal personal details." :
      "This address was reported for spreading harmful software.";
    source="Domain listed by "+feed.name+". The browser blocked the page request.";
  }
  if (!["https:","http:"].includes(url.protocol) || url.username || url.password) throw Error();
  el("host").textContent=url.hostname;
  el("host").hidden=false;
  el("reason").textContent=reason;
  el("source").textContent=source;
  document.querySelector("details").hidden=false;
  for(const type of ["once","trust"]) el(type).onclick=async event=>{
    if (!event.isTrusted || top!==self) return;
    el("once").disabled=el("trust").disabled=true;
    try {
      const reply=await chrome.runtime.sendMessage({type,host:url.hostname});
      if(!reply?.ok) throw Error();
      location.replace(url.href);
    } catch {
      el("error").textContent="Could not apply this exception. The visit is still stopped.";
      el("once").disabled=el("trust").disabled=false;
    }
  };
}
show().catch(()=>{el("reason").textContent="The original warning is unavailable. Reopen the address from a trusted source.";});
