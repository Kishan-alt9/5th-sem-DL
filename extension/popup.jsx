import {feeds} from "./reputation.mjs";
import {trusted} from "./activity.js";
import {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {ArrowLeft, ChevronDown, Eye, Megaphone, Link2, LockKeyhole, RefreshCw} from "lucide-react";
import {Evidence, Result, Logo} from "../frontend/shared";
import {describe, parseAddress} from "../frontend/scan";
import {inspect} from "./scan.js";
import {scanTab} from "./popup.js";
import "./popup.css";

function explain(data) {
  const [state,title,reason] = describe(data);
  const checks=data.privacy?.checks;
  if(checks?.review && state!=="alert" && !data.incomplete && !data.site.nested) {
    if(checks.risk) return ["warning","Pause before paying","The checkout has warning signs. Leave card details blank and verify the seller."];
    if(checks.shop.length>=2) return ["warning","Check this shop","Several sales tactics appear together. Check independent reviews and the return policy before paying."];
    if(state==="clear") return ["warning","Check this sign-in","The form changed or uses another address. Verify the sign-in provider first."];
  }
  const {behavior:b, domain} = data.site;
  if (title === "Suspicious patterns") return [state,"Double-check this site",
    "This page resembles some scam pages. Open the official app or type the address you trust before signing in or paying."];
  if (title === "Low risk signals") return [state,"No obvious warning signs",
    "We found no strong signs of a scam. Check the address before sharing personal details."];
  if (title === "High risk") return [state,title,
    (b.insecurePassword ? "This form could send your password without encryption." :
      b.targetChanged && b.externalPassword ? "The sign-in destination changed and a different address was seen." :
      "This page strongly resembles a scam.") + " Leave without entering passwords or payment details."];
  if (title === "Suspicious address") return [state,title,"The website name looks unusual. Open the official site yourself before signing in."];
  if (title === "Misleading address") return [state,title,"The actual domain is " + domain + ". Ignore familiar names before it and verify the address."];
  if (title === "Check the sign-in destination") return [state,title,"This form sends sign-in details to a different address. Only continue if you trust that provider."];
  if (title === "Suspicious activity") return [state,title,"The address that receives your password changed. Stop and check the site before signing in."];
  return [state,title,reason];
}

function Privacy({report}) {
  if (!report?.trackers || !report?.ads || !report?.concerns)
    return <p className="partial">Tracker and ad checks unavailable. Refresh the tab and rescan.</p>;
  const {trackers, ads, concerns, links} = report;
  return <div className="privacy">
    <details>
      <summary><Eye size={16}/>Possible trackers <b>{trackers.length || "None seen"}</b><ChevronDown size={15}/></summary>
      {trackers.length > 0 && <p className="providers">{trackers.join(", ")}</p>}
      <p>We look for requests to common services that can measure visits or clicks. We can't tell what they recorded. Other trackers may be hidden.</p>
      <p>To limit tracking, reject optional cookies when offered.</p>
    </details>
    <details>
      <summary><Megaphone size={16}/>Ad links <b className={concerns.length ? "caution" : ""}>{concerns.length ? "Use caution" : links ? "No red flags seen" : "None checked"}</b><ChevronDown size={15}/></summary>
      {concerns.map(item => <p className="caution" key={item}>{item}</p>)}
      <p>{ads.length ? "Ad services spotted: " + ads.join(", ") + "." : "No familiar ad services spotted."}</p>
      <p>Marked links checked: {links}. We check for downloads, unencrypted links and embedded login details. We can't see inside other sites' ad frames or follow redirects.</p>
    </details>
    {concerns.length > 0 && <p className="adAdvice">Avoid these ads. Get downloads from the official site.</p>}
  </div>;
}

function Protection({data}) {
  const [info,setInfo]=useState(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  async function load(type,host) {
    setBusy(true);
    setError("");
    try {
      if(type && !(await chrome.runtime.sendMessage({type,host}))?.ok) throw Error();
      const state=await chrome.storage.local.get(feeds.map(f=>"feed-"+f.key));
      setInfo({state,list:await trusted()});
    } catch {setError("Could not read or change protection. Try again.");}
    finally {setBusy(false);}
  }
  useEffect(()=>{load();},[]);
  const total=data?.blocks?.reduce((n,f)=>n+f.count,0);
  const stale=info && feeds.some(f=>{
    const item=info.state["feed-"+f.key];
    return !item?.updated || item.failed || Date.now()-item.updated>86400000;
  });
  const allowed=info?.list.some(r=>r.host===data?.hostname);
  return <details className="protection">
    <summary>Protection <span>{allowed ? "Trusted host" : stale ? "Check updates" :
      total==null ? "Lists & exceptions" : total+" script"+(total===1?"":"s")+" blocked"}</span><ChevronDown size={15}/></summary>
    {data && <><h3>On this page</h3>
      {total==null ? <p>Block counts unavailable. Refresh the page and rescan.</p> :
        total===0 ? <p>No script requests blocked by PhishVision.</p> :
        data.blocks.filter(f=>f.count).map(f=><p key={f.key}><b>{f.count} blocked</b> from domains reported for {f.key} by {f.name}.
          {f.hosts.length>0 && <span className="sources">{f.hosts.join(", ")}</span>}</p>)}
      <p>Counts cover script requests since this page opened. Possible trackers and ads are reported separately.</p></>}
    <h3>Threat lists</h3>
    {info && feeds.map(f=>{
      const item=info.state["feed-"+f.key];
      return <p key={f.key}><b>{f.name}</b><br/>
        {item?.updated ? item.count.toLocaleString()+" domains downloaded "+new Date(item.updated).toLocaleString() : "No list loaded yet."}
        {item?.failed ? " Update failed." : item?.updated && Date.now()-item.updated>86400000 ? " Update overdue." : ""}</p>;
    })}
    <button disabled={busy} onClick={()=>load("refresh")}>{busy?"Checking...":"Update lists"}</button>
    <h3>Trusted hosts</h3>
    {info?.list.length ? info.list.map(r=><p key={r.id}>{r.host} <button disabled={busy} onClick={()=>load("revoke",r.host)}>Remove</button></p>) : <p>No saved exceptions.</p>}
    <p>No reports are sent to us. Only the list downloads need internet access for these checks.</p>
    {error && <p role="alert">{error}</p>}
  </details>;
}

function PageChecks({checks}) {
  if(!checks) return null;
  return <details className="protection checks">
    <summary>Shopping &amp; activity <span>{checks.review?"Review clues":"View checks"}</span><ChevronDown size={15}/></summary>
    {[
      ["Shop offers",checks.shop,"No matching sales tactics seen."],
      ["Page changes",checks.behavior,"No sign-in changes flagged."],
      ["Card protection",checks.payment,checks.seenCard?"No matching checkout clues detected.":"No recognizable card fields seen."]
    ].map(([title,items,empty])=><section key={title}><h3>{title}</h3>
      {items.length ? items.map(item=><p key={item}>{item}</p>) : <p>{empty}</p>}</section>)}
    <p>These are clues. Legitimate shops also use discounts and payment services. We cannot confirm theft or see inside payment frames and external scripts.</p>
  </details>;
}

function Hosting({info}) {
  if(!info) return null;
  return <details className="protection">
    <summary>Domain patterns <span>{info.review?"Double-check":"No alert"}</span><ChevronDown size={15}/></summary>
    <p>{info.review ? "This type of address appeared often on phishing pages. Verify the store independently." :
      "The domain model found no strong warning. A familiar address can still host a scam."}</p>
    <p>{info.shared && "The address uses a shared hosting suffix. "}Subdomain levels: {info.depth}. This experimental network uses address structure only. Registration age and hosting history are unknown.</p>
  </details>;
}

function Popup() {
  const [link, setLink] = useState(false);
  const [scan, setScan] = useState({busy: "Checking domain…"});
  const busy = !!scan?.busy;

  async function run(value, includeImage = false) {
    const pasted = typeof value === "string";
    setLink(pasted);
    setScan({busy: "Checking domain…"});
    try {
      const data = pasted ? await inspect(parseAddress(value)) : await scanTab(setScan, includeImage);
      setScan({data});
    } catch (error) {
      setScan({error: error.message});
    }
  }
  useEffect(() => { run(); }, []);

  return <>
    <header>
      <Logo/>
      <button disabled={busy} onClick={() => run()}>
        {link ? <><ArrowLeft size={14}/>Scan tab</> : <><RefreshCw size={14}/>Rescan</>}
      </button>
    </header>
    {link && <form onSubmit={event => {
      event.preventDefault();
      run(event.currentTarget.elements.address.value);
    }}>
      <label htmlFor="address">Check a link</label>
      <div>
        <input type="text" name="address" id="address" autoFocus disabled={busy} required
          autoComplete="off" spellCheck={false} placeholder="Paste a link" onChange={() => setScan(null)}/>
        <button className="primary" disabled={busy}>Check</button>
      </div>
      <p>Checks the domain locally without opening the link.</p>
    </form>}
    {scan && <Result scan={scan} explain={explain}>
      {scan.data && <>
        {!link && <PageChecks checks={scan.data.privacy?.checks}/>}
        {!link && chrome.declarativeNetRequest && <Protection data={scan.data}/>}
        {!link && <Privacy report={scan.data.privacy}/>}
        <Hosting info={scan.data.hosting}/>
        <Evidence data={scan.data} compact/>
      </>}
    </Result>}
    {!link && scan?.error && chrome.declarativeNetRequest && <Protection/>}
    {!link && scan?.data && <div className="visualOpt">
      <button disabled={busy} onClick={() => run(null, true)}>Analyze visible screenshot</button>
      <small>Requires start.cmd. Hide personal details first.</small>
    </div>}
    {!link && <footer>
      <span><LockKeyhole size={13}/>On this device</span>
      <button className="quiet" disabled={busy} onClick={() => { setLink(true); setScan(null); }}>
        <Link2 size={15}/>Check a link
      </button>
    </footer>}
  </>;
}
createRoot(document.getElementById("root")).render(<Popup/>);
