import {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {ArrowLeft, Link2, LockKeyhole, RefreshCw} from "lucide-react";
import {Result, Logo} from "../frontend/shared";
import {parseAddress, request} from "../frontend/scan";
import {scanTab} from "./popup.js";
import "./popup.css";

function Popup() {
  const [link, setLink] = useState(false);
  const [scan, setScan] = useState({busy: "Checking domain…"});
  const busy = !!scan?.busy;

  async function run(value) {
    const pasted = typeof value === "string";
    setLink(pasted);
    setScan({busy: "Checking domain…"});
    try {
      const data = pasted ? await request(parseAddress(value)) : await scanTab(setScan);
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
    {scan && <Result scan={scan}/>}
    {!link && <footer>
      <span><LockKeyhole size={13}/>On this device</span>
      <button className="quiet" disabled={busy} onClick={() => { setLink(true); setScan(null); }}>
        <Link2 size={15}/>Check a link
      </button>
    </footer>}
  </>;
}
createRoot(document.getElementById("root")).render(<Popup/>);
