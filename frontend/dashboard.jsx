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
      <button type="button" aria-label="Remove screenshot" disabled={busy} onClick={remove}><X size={17}/></button>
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

function App() {
  const [metrics, setMetrics] = useState(location.hash === "#performance");
  useEffect(() => {
    const sync = () => setMetrics(location.hash === "#performance");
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
      <button aria-pressed={!metrics} onClick={() => {location.hash = "scanner";}}><ScanLine size={16}/>Scanner</button>
      <button aria-pressed={metrics} onClick={() => {location.hash = "performance";}}><ChartNoAxesColumn size={17}/>Performance</button>
    </nav></header>
    <div hidden={metrics}><Scanner feed={feed} active={!metrics}/></div>
    {metrics && <Metrics/>}
  </>;
}
createRoot(document.getElementById("root")).render(<App/>);
