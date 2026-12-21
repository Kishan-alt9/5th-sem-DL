import {watchCheckout} from "./commerce.mjs";
import {installHover} from "./hover.js";
import {watchPrivacy} from "./privacy.mjs";
import {createProbe} from "./features.js";

function observe() {
  installHover();
  const checkout=watchCheckout(document,location);
  const privacy = watchPrivacy();
  const probe = createProbe(document, location);
  let timer, last = "", revision = 0, lastSent = 0;
  async function send() {
    timer = undefined;
    const page = probe.snapshot();
    const checks=checkout.report(page.flags);
    const signature = JSON.stringify([page,checks]);
    if (last === signature) return;
    last = signature;
    lastSent = Date.now();
    const id = ++revision;
    try {
      const ok = await chrome.runtime.sendMessage({type:"pv-scan", page, id, review:checks.review});
      if (!ok && id === revision) last = "";
    } catch {
      // The extension was reloaded. The next navigation installs a fresh observer.
      if (!chrome.runtime?.id) observer.disconnect();
    }
  }
  function schedule() {
    if (!timer) timer = setTimeout(send, Math.max(350, lastSent + 1800 - Date.now()));
  }
  const observer = new MutationObserver(records => {
    if (records.some(r => r.attributeName === "action" || r.attributeName === "type")) probe.inspectForms();
    if(records.some(r=>r.attributeName==="action" ||
        (r.attributeName==="src" && r.target.tagName==="SCRIPT"))) checkout.inspect();
    schedule();
  });
  function start() {
    probe.start();
    checkout.start();
    observer.observe(document, {childList:true, subtree:true, characterData:true, attributes:true,
      attributeFilter:["type", "action", "form", "role", "autocomplete", "src", "name"]});
    schedule();
  }
  chrome.runtime.onMessage.addListener((message, sender, respond) => {
    if (message.type === "pv-privacy") respond({...privacy(), checks:checkout.report(probe.snapshot().flags), since:performance.timeOrigin});
    if (message.type === "pv-summary") respond(probe.snapshot());
    if (message.type === "pv-current") respond(message.id === revision);
  });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start, {once:true});
  else start();
  window.addEventListener("pageshow", event => { if (event.persisted) { last = ""; schedule(); } });
}

if (!globalThis.__phishVisionObserving && window === window.top) {
  globalThis.__phishVisionObserving = true;
  observe();
}
