import {CircleCheck, CircleAlert, CircleX, Info, LoaderCircle, ChevronDown} from "lucide-react";
import {describe, names, observations, pct, value} from "./scan";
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
export function Evidence({data, compact = false}) {
  const {address, dom, text, behavior, combined, visual, http, domain} = data.site;
  const page = behavior.state === "observed";
  const scores = page && <div className="signals">
      <dl>
        <div><dt>URL · 1D CNN</dt><dd>{value(address)}</dd></div>
        <div><dt>DOM · Neural network</dt><dd>{value(dom)}</dd></div>
        <div><dt>Content · Heading NLP</dt><dd>{text.state === "no features" ? "No usable headings" : value(text)}</dd></div>
        <div><dt>Behavior</dt><dd>{observations(behavior)}</dd></div>
        <div className="combined"><dt>Final neural score</dt><dd>{combined.learned != null ? pct(combined.learned) : "Unavailable"}</dd></div>
      </dl>
      {combined.learned != null && <p className="note">Review at {pct(combined.advisory)} · High at {pct(combined.threshold)}. Events can raise the verdict.</p>}
    </div>;
  return <>
    {!compact && scores}
    {data.incomplete && <p className="partial">{data.incomplete}</p>}
    {data.brand && <p className="partial">Visual match · {names[data.brand] || data.brand}</p>}
    <details>
      <summary>{compact ? "Technical details" : "Scan details"} <ChevronDown size={15}/></summary>
      {compact && scores}
      <dl>
        <div><dt>Domain ending</dt><dd>{domain}</dd></div>
        <div><dt>Protocol</dt><dd>{http ? "HTTP" : "HTTPS"}</dd></div>
        {!page && <div><dt>Hostname CNN</dt><dd>{value(address)}</dd></div>}
        {visual.state !== "not requested" && <div><dt>Page layout</dt><dd>{value(visual)}</dd></div>}
        {data.decision && <div><dt>Brand check</dt><dd>{data.decision}</dd></div>}
      </dl>
      <p className="note">Scores are model outputs. They cannot establish safety. Only the hostname is analyzed from the URL.</p>
    </details>
  </>;
}

export function Result({scan, children, explain = describe}) {
  const {data, busy, error, host} = scan;
  const [state, title, reason] = data ? explain(data) :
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
