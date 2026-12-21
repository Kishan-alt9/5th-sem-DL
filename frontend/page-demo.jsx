import {watchCheckout} from "../extension/commerce.mjs";
import {useState} from "react";
import {createProbe} from "../extension/features";
import {request} from "./scan";
import {Result} from "./shared";

// Build a disconnected example document. It never renders, loads or submits.
function example(step, address, signIn) {
  const doc = document.implementation.createHTMLDocument();
  function add(tag, parent = doc.body) {
    const node = doc.createElement(tag);
    parent.appendChild(node);
    return node;
  }
  const heading = add("h1");
  heading.textContent = signIn ? "Sign in to your account" : "Latest news and articles";
  for (let i = 0; i < 30; i++) add("a").setAttribute("href", "#article-" + i);
  const probe = createProbe(doc, address);
  probe.start();
  if (step > 0) {
    const form = add("form");
    form.setAttribute("action", address.origin + "/account");
    const field = add("input", form);
    field.type = "password";
    field.disabled = true;
    probe.snapshot();
    if (step === 2) form.setAttribute("action", "http://destination.invalid/");
  }
  return probe.snapshot();
}

const labels = ["Read an article", "Add a sign-in form", "Change its destination"];
const notes = [
  "The example starts with a heading and 30 links.",
  "A disabled password field appears after load. The form points to the same site.",
  "The same form now points to another origin over HTTP. No information is sent."
];

export function PageDemo() {
  const [step, choose] = useState(null);
  const [scan, setScan] = useState(null);
  const [signIn, setSignIn] = useState(false);
  async function run(i, heading = signIn) {
    choose(i);
    setScan({busy:"Running local models"});
    try {
      const url = new URL("https://example.org");
      const data = await request(url, null, false, example(i, url, heading));
      setScan({data});
    } catch (error) { setScan({error:error.message}); }
  }
  return <section className="pageExample">
    <div className="heading"><h1>Same address, changing page</h1></div>
    <p>These simulated pages use the extension’s feature extractor and real local models. No website opens.</p>
    <div className="workspace">
      <section className="sample">
        {labels.map((label,i) => <button key={label} disabled={!!scan?.busy}
          aria-pressed={step === i} onClick={() => run(i)}>{i + 1} · {label}</button>)}
        <label className="headingChoice"><input type="checkbox" checked={signIn} disabled={!!scan?.busy}
          onChange={e => { setSignIn(e.target.checked); run(step ?? 0, e.target.checked); }}/>
          Use a sign-in heading</label>
        <p className="fine">Heading · {signIn ? "Sign in to your account" : "Latest news and articles"}</p>
        <p className="fine">{step == null ? "Select an example to compare the four checks." : notes[step]}</p>
      </section>
      <div className="report">{scan ? <Result scan={scan}/> :
        <p className="fine">The hostname stays fixed at example.org. Watch how the other signals change.</p>}</div>
    </div>
  </section>;
}

// Use the same observer on detached DOM nodes. No payment input or live code.
function checkoutExample(step) {
  const doc=document.implementation.createHTMLDocument();
  const url=new URL("https://store.example/");
  const form=doc.createElement("form");
  form.action=url.href;
  const input=doc.createElement("input");
  input.autocomplete="cc-number";
  input.disabled=true;
  const offer=doc.createElement("p");
  offer.textContent=step===1 ? "Buy now. 85% off. Only 2 left." : "Buy now. 20% off.";
  form.append(input);
  doc.body.append(offer,form);
  const observer=watchCheckout(doc,url);
  observer.start();
  if(step===2) form.action="https://different.example/";
  if(step===3) {
    // Inert tokens exercise the pattern check without collecting any data.
    const specimen=doc.createElement("script");
    specimen.textContent="cc-number addEventListener('change' XMLHttpRequest";
    doc.body.append(specimen);
  }
  return observer.report({});
}

const shopSteps=["Ordinary sale","Add pressure to buy","Change payment destination","Check script clues"];
export function CheckoutDemo() {
  const [step,select]=useState(0);
  const result=checkoutExample(step);
  const hints=[...result.shop,...result.payment];
  return <section className="pageExample shopDemo">
    <h2>Would you pay on this page?</h2>
    <p>Try four simulated checkouts. These use the extension's rules. No payment is taken or sent.</p>
    <div className="workspace">
      <section className="sample">
        {shopSteps.map((title,i)=><button key={title} aria-pressed={step===i}
          onClick={()=>select(i)}>{title}</button>)}
      </section>
      <section className="report" aria-live="polite" data-state={result.review?"warning":"clear"}>
        <h2>{result.risk?"Pause before paying":result.review?"Check this shop":"No matching warning signs"}</h2>
        {hints.length ? hints.map(hint=><p key={hint}>{hint}</p>) :
          <p>A 20% discount alone gives us no reason to flag this shop.</p>}
        <p className="fine">{step===3 ? "We checked a sample of text for code patterns. A legitimate payment service can have these too." :
          "These clues cannot prove whether a seller is honest. Verify the store independently."}</p>
      </section>
    </div>
  </section>;
}
