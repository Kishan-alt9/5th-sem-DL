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
        {!link && <Privacy report={scan.data.privacy}/>}
        <Evidence data={scan.data} compact/>
      </>}
    </Result>}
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
