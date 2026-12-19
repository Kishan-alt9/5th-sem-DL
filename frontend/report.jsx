import {ChevronDown, Download, ScanEye, Globe2, Fingerprint, ShieldAlert, LockKeyhole} from "lucide-react";
import {Result} from "./shared";
import {describe, names} from "./scan";

const percent = score => (score * 100).toFixed(1) + "%";
const listName = "HaGeZi TIF Mini";
const limits = "Files, scripts and redirects are outside this scan.";
const checks = [
  ["Threat list", ShieldAlert],
  ["Protocol", LockKeyhole],
  ["Page layout", ScanEye],
  ["Brand and login address", Fingerprint]
];

function listInfo(feed) {
  if (!feed) return "Checking local list…";
  if (feed.state === "unavailable") return "Threat list unavailable. Restart PhishVision to refresh it.";
  return feed.entries.toLocaleString("en-US") + " entries · " + feed.age_hours + " h old" +
    (feed.state === "stale" ? " · Outdated" : "");
}

export function Coverage({feed, withImage}) {
  const descriptions = [
    "Checks the domain and its parents against reported threats.",
    "Reads HTTP or HTTPS from the address. Assumes HTTPS if omitted.",
    "Looks for layouts similar to known phishing pages.",
    "Compares a recognized login with its known addresses."
  ];
  return <section className="coverage">
    <h2>What gets checked</h2>
    {checks.map(([name, Icon], i) => <div className="check" key={name}>
      <Icon size={18}/>
      <div><h3>{name}</h3><p>{descriptions[i]}</p></div>
      {i > 1 && !withImage && <small>Needs image</small>}
    </div>)}
    <div className="feed"><Globe2 size={15}/><span>{listName} · {listInfo(feed)}</span></div>
  </section>;
}

function evidence(data) {
  const {feed, visual, http} = data.site;
  const listed = feed.state === "unavailable" ? "Unavailable" : feed.matched ? "Listed" : "No match";
  const rows = [
    [listed + (feed.state === "stale" ? " · Outdated" : ""),
      [listName + " · " + listInfo(feed), feed.matched
        ? "The hostname or one of its parent domains appears on the local list. The list does not identify the exact threat."
        : "New threats or compromised pages on a shared domain may be missed."]],
    [http ? "Unencrypted HTTP" : data.assumed ? "HTTPS assumed" : "HTTPS",
      [http ? "The supplied link uses HTTP. Avoid submitting sensitive information."
        : (data.assumed ? "You omitted the protocol, so HTTPS was assumed. " : "The supplied link uses HTTPS. ") +
          "No connection was made and no certificate was verified."]]
  ];
  if (visual.state === "not requested") {
    const reason = data.incomplete || (feed.matched ? "The domain was flagged before any image was sent." :
      "Add a screenshot of the same page to run visual checks.");
    return [...rows, ["Skipped", [reason]], ["Skipped", [reason]]];
  }
  const layout = {elevated: "Strong warning", review: "Review", "below cutoff": "No warning"};
  rows.push([layout[visual.state] || "Unavailable", visual.score == null
    ? ["The visual screening model could not run."]
    : ["Layout score " + percent(visual.score) + " · Review at " + percent(visual.advisory) +
      " · Strong warning at " + percent(visual.threshold),
      "This measures resemblance to historical phishing screenshots. Legitimate login screens can look similar."]]);
  const brand = names[data.brand];
  if (!brand) {
    rows.push(data.decision === "Brand model unavailable"
      ? ["Unavailable", ["The brand classifier could not run."]]
      : ["No clear match", ["No brand reached the " + percent(data.threshold) +
        " cutoff. The classifier covers PayPal, Microsoft, Dropbox and Yahoo. No login comparison was made."]]);
  } else {
    const address = data.decision === "No mismatch detected" ? "Match" :
      data.decision === "Possible impersonation" ? "Mismatch" : "Unverified";
    rows.push([brand + " · " + address, [
      "Brand score " + percent(data.confidence) + " · Acceptance cutoff " + percent(data.threshold),
      data.expected?.length ? "Reviewed login addresses for " + brand + " include " + data.expected.join(", ") + "." :
        "There are no reviewed addresses available for this brand.",
      "This comparison cannot verify that the screenshot came from the submitted address."]]);
  }
  return rows;
}

function exportReport(data, rows) {
  const [, title, reason] = describe(data);
  const lines = ["PhishVision", data.hostname, data.checkedAt, title, reason, ""];
  rows.forEach(([value, notes], i) => lines.push(checks[i][0] + " - " + value, ...notes, ""));
  lines.push("Model scores are not probabilities of a site being malicious.", limits);
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], {type: "text/plain;charset=utf-8"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "PhishVision-report.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Report({scan}) {
  const {data} = scan;
  if (!data) return <Result scan={scan}/>;
  const rows = evidence(data);
  return <Result scan={scan}>
    <div className="breakdown">
      {rows.map(([value, notes], i) => {
        const [name, Icon] = checks[i];
        return <details key={name}>
          <summary><Icon size={16}/><span>{name}</span><b>{value}</b><ChevronDown size={15}/></summary>
          {notes.map(text => <p key={text}>{text}</p>)}
        </details>;
      })}
    </div>
    <p className="fine">{data.site.visual.score != null && "Model scores measure visual resemblance only. "}{limits}</p>
    <div className="reportFoot">
      <time dateTime={data.checkedAt}>Checked {new Date(data.checkedAt).toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"})}</time>
      <button className="quiet" onClick={() => exportReport(data, rows)}><Download size={15}/>Save report</button>
    </div>
  </Result>;
}
