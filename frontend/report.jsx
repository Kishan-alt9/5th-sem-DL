import {ChevronDown, Download, ScanEye, Globe2, Fingerprint, Network, LockKeyhole} from "lucide-react";
import {Result} from "./shared";
import {describe, names, value, pct} from "./scan";

const limits = "For DOM, heading and behavior analysis, open the extension on the page.";
const checks = [
  ["Hostname CNN", Globe2, "Reads the hostname one character at a time and looks for suspicious patterns."],
  ["Address structure", LockKeyhole, "Checks the protocol and looks for a second domain hidden inside the hostname."],
  ["Page layout", ScanEye, "Screens the screenshot for phishing patterns across brands."],
  ["Combined score", Network, "Combines the hostname and screenshot scores using tested cutoffs."],
  ["Visual identity", Fingerprint, "Shows a brand only when the model has enough evidence."]
];

export function Coverage({withImage}) {
  return <section className="coverage">
    <h2>What gets checked</h2>
    {checks.map(([name, Icon, description], i) => <div className="check" key={name}>
      <Icon size={18}/>
      <div><h3>{name}</h3><p>{description}</p></div>
      {i > 1 && !withImage && <small>Needs image</small>}
    </div>)}
    <div className="scopeHint"><Network size={15}/><span>{limits}</span></div>
  </section>;
}

function modelRow(s, note) {
  if (s.score == null) return [value(s), [s.state === "not requested" ? "Add a screenshot to run this check." : "This check could not run."]];
  return [pct(s.score), [note, "Review at " + pct(s.advisory) + " · Strong signal at " + pct(s.threshold)]];
}

function evidence(data) {
  const {address, visual, http, combined, domain, nested} = data.site;
  const rows = [
    modelRow(address, "The 1D CNN reads the normalized hostname. A high score alone can be a false alarm."),
    [http ? "HTTP" : data.assumed ? "HTTPS assumed" : "HTTPS", [
      nested ? nested + " appears before " + domain + ". The last domain matters." : "Domain ending · " + domain,
      "No connection was made or certificate verified."]],
    modelRow(visual, "The visual neural network compares the layout with historical screenshots."),
    modelRow(combined, "Average of the two independent neural scores. A live tab uses a different model with page features.")
  ];
  if (visual.state === "not requested") return [...rows, ["Skipped", [data.incomplete || "Add a screenshot to recognize a brand."]]];
  const brand = names[data.brand] || data.brand;
  if (!brand) {
    rows.push(data.decision === "Brand model unavailable"
      ? ["Unavailable", ["The brand classifier could not run."]]
      : ["No clear match", ["No accepted brand. The other models still ran independently."]]);
  } else {
    const match = data.decision === "No mismatch detected" ? "Match" :
      data.decision === "Possible impersonation" ? "Mismatch" : "No host comparison";
    rows.push([brand, ["Brand score " + pct(data.confidence) + " · Cutoff " + pct(data.threshold),
      match + (data.expected?.length ? " · Reviewed hosts include " + data.expected.join(", ") : ""),
      "A visual prediction cannot establish who owns this website."]]);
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
    <p className="fine">Model scores are not probabilities of harm. {limits}</p>
    <div className="reportFoot">
      <time dateTime={data.checkedAt}>Checked {new Date(data.checkedAt).toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"})}</time>
      <button className="quiet" onClick={() => exportReport(data, rows)}><Download size={15}/>Save report</button>
    </div>
  </Result>;
}
