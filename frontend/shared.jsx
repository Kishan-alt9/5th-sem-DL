import {CircleCheck, CircleAlert, CircleX, Info, LoaderCircle, ChevronDown} from "lucide-react";
import {describe, names} from "./scan";
import "./shared.css";

export function Logo() {
  return <div className="logo">
    <svg aria-hidden="true" viewBox="0 0 32 32" fill="currentColor">
      <path d="M1 16Q16 -5 31 16Q16 37 1 16Z"/>
      <circle cx="16" cy="16" r="7.5" fill="var(--bg)"/>
      <circle cx="16" cy="16" r="4.8"/>
      <circle cx="18.5" cy="13.5" r="1.8" fill="var(--bg)"/>
    </svg>PhishVision
  </div>;
}

const icons = {alert: CircleX, warning: CircleAlert, clear: CircleCheck, partial: Info, busy: LoaderCircle};
const layouts = {"below cutoff": "No warning", review: "Worth checking", elevated: "Phishing patterns",
  unavailable: "Unavailable", "not requested": "Skipped"};

function Evidence({data}) {
  const {feed, visual, http} = data.site;
  const list = feed.state === "unavailable" ? "Unavailable" :
    (feed.matched ? "Listed" : "No match") + (feed.state === "stale" ? " · Outdated" : "");
  const brand = names[data.brand];
  return <details>
    <summary>Scan details <ChevronDown size={15}/></summary>
    <dl>
      <div><dt>Threat list</dt><dd>{list}</dd></div>
      <div><dt>Page layout</dt><dd>{layouts[visual.state] || "Unavailable"}</dd></div>
      <div><dt>Protocol</dt><dd>{http ? "HTTP · Unencrypted" : "HTTPS"}</dd></div>
      {data.decision === "Brand model unavailable" && <div><dt>Login check</dt><dd>Unavailable</dd></div>}
      {brand && <div><dt>Resembles</dt><dd>{brand}</dd></div>}
      {brand && data.expected?.length > 0 && <div><dt>Login addresses</dt><dd>{data.expected.join(", ")}</dd></div>}
    </dl>
    <p className="note">{feed.age_hours != null && <>HaGeZi TIF Mini · {feed.age_hours} h old. </>}
      Checks can miss new threats. Files and scripts aren’t scanned.</p>
  </details>;
}

export function Result({scan, children}) {
  const {data, busy, error, host} = scan;
  const [state, title, reason] = data ? describe(data) :
    busy ? ["busy", busy, ""] : ["partial", "Scan incomplete", error];
  const Icon = icons[state];
  return <section className="result" data-state={state}>
    <div className="message" role="status" aria-atomic="true">
      {(host || data?.hostname) && <div className="host" dir="ltr">{host || data.hostname}</div>}
      <h2><Icon size={24} strokeWidth={1.9}/>{title}</h2>
      {reason && <p>{reason}</p>}
    </div>
    {data && (children ?? <Evidence data={data}/>)}
  </section>;
}
