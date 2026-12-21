// Isolated top-frame observer. Never read form values, cookies, keystrokes or HTML.
function headingFeatures(doc) {
  const bits = new Uint8Array(128);
  const parts = [];
  const headings = doc.querySelectorAll('h1,h2,h3,[role="heading"]');
  let length = 0;
  for (let i = 0; i < Math.min(24, headings.length) && length < 6000; i++) {
    const walker = doc.createTreeWalker(headings[i], NodeFilter.SHOW_TEXT);
    for (let node; (node = walker.nextNode()) && parts.length < 128 && length < 6000;) {
      if (node.parentElement.closest("script,style,textarea,select,input,[contenteditable]")) continue;
      const fragment = node.data.slice(0, 250);
      length += fragment.length + 1;
      parts.push(fragment);
    }
  }
  // Match training/page360.py. Send only fixed-width bucket presence to loopback.
  for (const word of parts.join(" ").toLowerCase().slice(0, 6000).match(/[a-z]{2,24}/g) || []) {
    let h = 0;
    for (const c of word) h = (31*h + c.charCodeAt(0)) % 1024;
    bits[h >> 3] |= 1 << (h & 7);
  }
  return Array.from(bits, v => v.toString(16).padStart(2, "0")).join("");
}

export function createProbe(doc, address) {
  const selectors = ["form", "input", 'input[type="password" i]', 'input[type="hidden" i]',
    "iframe", "script", "a[href]", "button", "img", "textarea"];
  const flags = {latePassword:false, targetChanged:false, externalPassword:false, insecurePassword:false,
    seenPassword:false, seenHiddenForm:false, seenEmbeddedForm:false};
  const actionByForm = new WeakMap();
  const seen = new WeakSet();
  let loaded = false;
  function inspectForms() {
    const passwords = doc.querySelectorAll(selectors[2]);
    for (const field of passwords) {
      if (loaded && !seen.has(field)) flags.latePassword = true;
      seen.add(field);
      flags.seenPassword = true;
      const form = field.form;
      if (!form) continue;
      const target = form.getAttribute("action");
      let dest;
      try { dest = target ? new URL(target, doc.baseURI === 'about:blank' ? address.href : doc.baseURI) : address; }
      catch { continue; }
      const key = dest.origin + dest.pathname;
      if (actionByForm.has(form) && actionByForm.get(form) !== key) flags.targetChanged = true;
      actionByForm.set(form, key);
      if (dest.protocol === "http:") flags.insecurePassword = true;
      if (dest.origin !== address.origin) flags.externalPassword = true;
    }
  }
  function snapshot() {
    inspectForms();
    const counts = selectors.map(s => Math.min(30, doc.querySelectorAll(s).length));
    flags.seenHiddenForm ||= !!(counts[0] && counts[3]);
    flags.seenEmbeddedForm ||= !!(counts[0] && counts[4]);
    return {counts, words:headingFeatures(doc), flags:{...flags}};
  }
  function start() {
    inspectForms();
    loaded = true;
  }
  return {snapshot, inspectForms, start};
}
