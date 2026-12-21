// Local hints only. Never send text, code, prices, form values or destinations.
const paymentSelector = 'input[autocomplete~="cc-number" i],input[autocomplete~="cc-csc" i],input[name="cardnumber" i],input[name="card_number" i],input[name="cc-number" i]';

export function shopHints(text, product) {
  const purchase=/\b(add to (?:cart|bag|basket)|buy now|proceed to checkout|place order)\b/i.test(text);
  if (!purchase && !product) return [];
  const clues=[];
  if (/\b(?:[89]\d|100)\s*%\s*(?:off|discount)\b/i.test(text))
    clues.push("Advertises at least 80% off.");
  if (/\b(?:offer ends in|only \d+ (?:left|remaining)|last chance|buy within|hurry.{0,20}(?:now|left))\b/i.test(text))
    clues.push("Uses countdown or scarcity language.");
  if (/\b(?:(?:bank transfer|crypto(?:currency)?|gift cards?|wire transfer) only|only (?:bank transfer|crypto(?:currency)?|gift cards?|wire transfer))\b/i.test(text))
    clues.push("Asks for a hard-to-reverse payment method only.");
  return clues;
}

function sample(doc) {
  const tags=doc.querySelectorAll("h1,h2,h3,button,[role=button],p,del,ins,strong,span,a");
  const chunks=[];
  let length=0;
  for(let i=0;i<Math.min(tags.length,500) && length<16000;i++) {
    const tag=tags[i];
    if (tag.closest('[hidden],[aria-hidden="true"],[contenteditable],textarea,select,script,style')) continue;
    for(let child=tag.firstChild,n=0;child && n<12 && length<16000;child=child.nextSibling,n++) {
      if(child.nodeType!==3) continue;
      const part=child.data.slice(0,200);
      chunks.push(part);
      length+=part.length+1;
    }
  }
  return chunks.join(" ").replace(/\s+/g," ");
}

// A combination of code references is a review hint, never proof of execution.
export function paymentScriptHint(code) {
  return /cc-number|card_?number|cc-csc/i.test(code) &&
    /addEventListener\s*\(\s*["'](?:input|change|submit|keyup)["']|\.onsubmit\b/.test(code) &&
    /sendBeacon\s*\(|fetch\s*\(|XMLHttpRequest/.test(code);
}

export function watchCheckout(doc,address) {
  const destinations=new WeakMap(), scriptOrigins=new WeakMap();
  const events=new Set();
  let paymentRisk=false;
  let seenCard=false, lastOrigin=null;
  function inspect() {
    const hadCard=seenCard;
    const fields=doc.querySelectorAll(paymentSelector);
    if(fields.length) seenCard=true;
    const forms=new Set();
    for(let i=0;i<Math.min(fields.length,24);i++) {
      if(fields[i].form) forms.add(fields[i].form);
    }
    for (const form of forms) {
      let target;
      try {target=new URL(form.getAttribute("action") || address.href,doc.baseURI);}
      catch {continue;}
      if(target.protocol==="http:") {
        paymentRisk=true;
        events.add("Card form uses an unencrypted destination.");
      }
      const previous=destinations.get(form) || (forms.size===1 ? lastOrigin : null);
      if(forms.size===1) lastOrigin=target.origin;
      else lastOrigin=null;
      if(previous && previous!==target.origin) {
        paymentRisk=true;
        events.add("The checkout changed where it sends your card details.");
      }
      destinations.set(form,target.origin);
    }
    if (!seenCard) return;
    const scripts=doc.scripts;
    let left=128000;
    for(let i=scripts.length-1;i>=Math.max(0,scripts.length-160);i--) {
      const script=scripts[i];
      if(script.src) {
        try {
          const origin=new URL(script.src).origin;
          if(hadCard && origin!==address.origin && scriptOrigins.get(script)!==origin)
            events.add("A new external script appeared after checkout was shown.");
          scriptOrigins.set(script,origin);
        } catch {continue;}
      } else if(left>0 && (!script.type || /javascript|^module$/i.test(script.type))) {
        const code=script.textContent.slice(0,Math.min(left,32000));
        left-=code.length;
        if(paymentScriptHint(code)) {
          paymentRisk=true;
          events.add("One script mentions card fields, typing or form submission, and sending data.");
        }
      }
    }
  }
  function report(flags) {
    inspect();
    const product=!!doc.querySelector('[itemtype$="/Product" i],meta[property="og:type"][content="product" i]');
    const shop=shopHints(sample(doc),product);
    const behavior=[];
    if(flags.latePassword) behavior.push("A password field appeared after the page opened.");
    if(flags.targetChanged) behavior.push("The sign-in form changed where it sends information.");
    if(flags.externalPassword) behavior.push("A different address receives sign-in details.");
    if(flags.insecurePassword) behavior.push("The sign-in destination is unencrypted.");
    const payment=[...events];
    const risk=paymentRisk ||
      (payment.length>0 && shop.length>=2);
    return {shop,behavior,payment,seenCard,risk,
      review:risk || shop.length>=2 || flags.insecurePassword || flags.targetChanged ||
        (flags.latePassword && flags.externalPassword)};
  }
  return {start:inspect,inspect,report};
}
