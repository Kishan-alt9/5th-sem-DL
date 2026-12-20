import {useEffect, useRef, useState} from "react";
import {createRoot} from "react-dom/client";
import {ArrowRight, ImagePlus, Link2, LockKeyhole, X, RefreshCw, ScanLine, ChartNoAxesColumn} from "lucide-react";
import {Logo} from "./shared";
import {request, parseAddress, names} from "./scan";
import {Coverage, Report} from "./report";
import {Metrics} from "./metrics";
import "./dashboard.css";

function Preview({file, data, remove, busy}) {
  const [preview, setPreview] = useState("");
  const [heat, setHeat] = useState(false);
  useEffect(() => {
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  useEffect(() => { setHeat(false); }, [data]);
  const active = heat && data?.overlay;
  return <figure>
    <div className="file">
      <span>{file.name}</span>
      {remove && <button type="button" aria-label="Remove screenshot" disabled={busy} onClick={remove}><X size={17}/></button>}
    </div>
    {preview && <img src={active ? "data:image/jpeg;base64," + data.overlay : preview}
      alt={active ? "Grad-CAM for " + names[data.brand] : "Selected screenshot"}/>}
    {data?.overlay && <div className="switch">
      <button type="button" aria-pressed={!heat} onClick={() => setHeat(false)}>Original</button>
      <button type="button" aria-pressed={heat} onClick={() => setHeat(true)}>Brand heatmap</button>
    </div>}
    {active && <figcaption>Warm areas influenced the {names[data.brand]} prediction. Grad-CAM doesn’t locate threats.</figcaption>}
    {data?.brand && !data.overlay && <figcaption>A heatmap wasn’t available for this prediction.</figcaption>}
  </figure>;
}

function Scanner({feed, active}) {
  const [file, setFile] = useState(null);
  const [scan, setScan] = useState(null);
  const [drag, setDrag] = useState(false);
  const picker = useRef(null);
  const address = useRef(null);
  const report = useRef(null);
  const busy = !!scan?.busy;

  function choose(next) {
    if (busy) return;
    setScan(null);
    picker.current.value = "";
    if (next && (!["image/jpeg", "image/png"].includes(next.type) || next.size > 10 * 1024 * 1024)) {
      setFile(null);
      setScan({error: "Choose a PNG or JPEG up to 10 MB."});
    } else setFile(next);
  }

  useEffect(() => {
    if (!active || busy) return;
    function paste(event) {
      const image = event.clipboardData?.files[0];
      if (!image?.type.startsWith("image/")) return;
      event.preventDefault();
      choose(image);
    }
    document.addEventListener("paste", paste);
    return () => document.removeEventListener("paste", paste);
  }, [active, busy]);

  function reset() {
    choose(null);
    address.current.value = "";
    address.current.focus();
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    try {
      const value = address.current.value.trim();
      const url = parseAddress(value);
      setScan({busy: "Checking domain…", host: url.hostname});
      let data = await request(url);
      if (file && !data.site.feed.matched) {
        setScan({busy: "Checking screenshot…", host: url.hostname});
        try {
          data = await request(url, file, true);
        } catch (error) {
          data = {...data, incomplete: error.message};
        }
      }
      setScan({data: {...data, assumed: !/^https?:\/\//i.test(value), checkedAt: new Date().toISOString()}});
    } catch (error) {
      setScan({error: error.message});
    }
    if (window.matchMedia("(max-width: 800px)").matches) {
      requestAnimationFrame(() => report.current?.scrollIntoView({block: "nearest"}));
    }
  }

  return <main>
    <div className="heading">
      <h1>Check a website</h1>
      {(scan || file) && <button className="quiet" disabled={busy} onClick={reset}>Clear</button>}
    </div>
    <div className="workspace">
      <form onSubmit={submit}>
        <label htmlFor="address">Website address</label>
        <div className="address">
          <Link2 size={18}/>
          <input ref={address} name="address" id="address" type="text" autoComplete="off" spellCheck={false}
            placeholder="Paste a link or domain" required maxLength={4096} disabled={busy} onChange={() => setScan(null)}/>
        </div>
        <p className="fine">The link stays closed. Paths and query strings are ignored.</p>
        <div className="label">Page screenshot <small>Optional</small></div>
        <input ref={picker} hidden type="file" accept="image/png,image/jpeg"
          onChange={event => choose(event.target.files[0])}/>
        {file ? <Preview file={file} data={scan?.data} busy={busy} remove={() => choose(null)}/> :
          <button type="button" className={"drop" + (drag ? " over" : "")} disabled={busy}
            onDragOver={event => {event.preventDefault(); setDrag(true);}}
            onDragLeave={() => setDrag(false)}
            onDrop={event => {event.preventDefault(); setDrag(false); choose(event.dataTransfer.files[0]);}}
            onClick={() => picker.current.click()}>
            <ImagePlus size={24} strokeWidth={1.6}/>
            <span><strong>Choose an image</strong>, drop or paste it here</span>
            <small>PNG or JPEG · Up to 10 MB</small>
          </button>}
        <p className="fine">Use a screenshot of the same page. Hide any personal details first.</p>
        <button className="primary" disabled={busy}>{busy ? "Checking…" : scan?.data ? "Rescan" : file ? "Scan page" : "Check domain"}
          {scan?.data ? <RefreshCw size={16}/> : <ArrowRight size={17}/>}</button>
      </form>
      <div className="report" ref={report}>
        {scan ? <Report scan={scan}/> : <Coverage feed={feed} withImage={!!file}/>}
      </div>
    </div>
    <footer><LockKeyhole size={14}/>Scans run on this device. PhishVision doesn’t save your screenshots.</footer>
  </main>;
}

const scenarios = [
  ["1 · Matching address","yahoo.png","login.yahoo.com"],
  ["2 · Different address","yahoo.png","login.yahoo.com.unrelated.example"],
  ["3 · Unclear image","uncertain.png","unrelated.example"]
];

function Demo() {
  const [selected,setSelected] = useState(null);
  const [result,setResult] = useState({});
  const [sample,setSample] = useState(null);
  async function run(i) {
    const [,name,host] = scenarios[i];
    setSelected(i);
    setSample(null);
    setResult({busy:true});
    try {
      const encoded = __DEMO_IMAGES__[name];
      if(!encoded) throw Error("Missing local demo image. Restore the demo files and rebuild.");
      const bytes = Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
      const image = new File([bytes],name,{type:"image/png"});
      setSample(image);
      const data = await request(parseAddress(host),image,true);
      setResult({data});
    } catch(e) { setResult({error:e.message}); }
  }
  const {data,busy,error} = result;
  const matched = data?.decision === "No mismatch detected";
  const mismatch = data?.decision === "Possible impersonation";
  const listed = data?.site.feed.matched;
  const decision = listed ? "Domain on threat list" : matched ? "Login address matches" : data?.decision;
  return <main className="demo">
    <div className="heading"><h1>Can you trust the login page?</h1></div>
    <p>Offline classroom examples. Each button runs the local model on an archived screenshot and a simulated address.</p>
    <div className="cases">{scenarios.map(([label],i)=>
      <button key={label} disabled={busy} aria-pressed={selected===i} onClick={()=>run(i)}>{label}</button>)}</div>
    <div className="workspace">
      <section className="sample">
        <h3>Page screenshot</h3>
        {sample ? <Preview key={selected} file={sample} data={data} busy={busy}/> :
          <p>Select the first example to begin.</p>}
      </section>
      <section className="report" aria-live="polite">
        {busy && <p>Running the image models locally…</p>}
        {error && <p>{error}</p>}
        {!busy && !error && !data && <p>Compare the first two examples. The screenshot stays identical. Only the address changes.</p>}
        {data && <div data-state={listed || mismatch ? "alert" : matched ? "clear" : "warning"}>
          <div className="host">{data.hostname}</div>
          <h2>{decision}</h2>
          <p>{listed ? data.site.reason : matched ? "The model recognises the brand and the hostname matches its reviewed login address. This alone cannot prove safety." :
            mismatch ? "The same brand appears on an unrelated hostname. This is a possible impersonation. Avoid entering credentials." :
            data.brand ? data.reason : data.confidence != null ? "The strongest brand prediction falls below the acceptance cutoff. Verify the address independently." : "The brand model could not run."}</p>
          <dl>
            <div><dt>Recognised brand</dt><dd>{names[data.brand] || "Unverified"}</dd></div>
            {data.confidence != null && <div><dt>Top brand score / cutoff</dt><dd>{(100*data.confidence).toFixed(1)}% / {(100*data.threshold).toFixed(0)}%</dd></div>}
            <div><dt>Layout check</dt><dd>{data.site.visual.state}</dd></div>
            <div><dt>Threat list</dt><dd>{data.site.feed.state==="unavailable" ? "Unavailable" : (listed?"Listed":"No match")+" ("+data.site.feed.state+")"}</dd></div>
          </dl>
          <p className="fine">The headline compares brand and address. The layout model and threat list are separate checks. Brand confidence measures recognition, not safety.</p>
        </div>}
      </section>
    </div>
  </main>;
}

function App() {
  const [hash,setHash] = useState(location.hash);
  const metrics = hash==="#performance";
  const demo = hash==="#demo";
  useEffect(() => {
    const sync = () => setHash(location.hash);
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);
  const [feed, setFeed] = useState(null);
  useEffect(() => {
    const refresh = () => fetch("/health").then(response => response.json())
      .then(info => setFeed(info.threat_list)).catch(() => setFeed({state:"unavailable"}));
    refresh();
    const timer = setInterval(refresh, 60000);
    return () => clearInterval(timer);
  }, []);
  return <>
    <header><nav>
      <Logo/>
      <button aria-pressed={!metrics && !demo} onClick={() => {location.hash = "scanner";}}><ScanLine size={16}/>Scanner</button>
      <button aria-pressed={metrics} onClick={() => {location.hash = "performance";}}><ChartNoAxesColumn size={17}/>Performance</button>
    </nav></header>
    <div hidden={metrics || demo}><Scanner feed={feed} active={!metrics && !demo}/></div>
    {demo && <Demo/>}
    {metrics && <Metrics/>}
  </>;
}
createRoot(document.getElementById("root")).render(<App/>);
