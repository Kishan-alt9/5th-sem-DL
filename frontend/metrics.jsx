import {useState} from "react";
import {ChevronDown, RotateCcw, Info, ArrowLeftRight, ChartSpline, Fingerprint, Grid2X2} from "lucide-react";
import {matchesReport, percent, points, review, strict, screening} from "./performance";
import {names} from "./scan";
import brand from "../results/metrics/evaluation.json";
import baseline from "../results/metrics/baseline.json";
import history from "../results/metrics/history.json";
import fusion from "../results/metrics/fusion360.json";
import expanded from "../results/metrics/brands360.json";
import "./metrics.css";

const fmt = n => n.toLocaleString("en-US");
const sign = n => n > 0 ? "+" + n : String(n);
const axes = {
  cutoff: ["Warning cutoff", "Rate"],
  roc: ["False alarm rate", "Detection rate"],
  pr: ["Detection rate", "Precision"]
};

function axisPoint(mode, item, i) {
  if (mode === "roc") return [item.falseRate, item.recall];
  if (mode === "pr") return [item.recall, item.precision];
  return [i / 1000, item.recall];
}

const poly = pairs => pairs.filter(([,y]) => y != null)
  .map(([x,y]) => (x * 440).toFixed(2) + "," + (160 - y * 160).toFixed(2)).join(" ");
const paths = Object.fromEntries(Object.keys(axes).map(mode =>
  [mode, poly(points.map((point, i) => axisPoint(mode, point, i)))]));
const falsePath = poly(points.map((p,i) => [i / 1000, p.falseRate]));

function Curve({index, mode = "cutoff"}) {
  const [x,y] = axisPoint(mode, points[index], index);
  const cutoff = mode === "cutoff";
  return <div className="pvPlot">
    <div className="pvScale" aria-hidden="true"><span>100%</span><span>50%</span><span>0%</span></div>
    <svg viewBox="0 0 440 160" preserveAspectRatio="none" role="img"
      aria-label={axes[mode].join(" against ") + ". Selected values are given in the text."}>
      {[0,40,80,120,160].map(v => <path key={v} d={"M0 " + v + "H440"} className="gridLine"/>)}
      {mode === "roc" && <path d="M0 160L440 0" className="reference"/>}
      <polyline points={paths[mode]} className="mint"/>
      {cutoff && <polyline points={falsePath} className="gold"/>}
      {cutoff && <line x1={x*440} x2={x*440} y1="0" y2="160" className="reference"/>}
      {y != null && <circle className="mint" cx={x*440} cy={(1-y)*160} r="4.5"/>}
      {cutoff && <circle className="gold" cx={x*440} cy={(1-points[index].falseRate)*160} r="4.5"/>}
    </svg>
    {!cutoff && <div className="pvTicks"><span>0%</span><span>{axes[mode][0]}</span><span>100%</span></div>}
  </div>;
}

function Simulator({index, setIndex}) {
  const point = points[index], base = points[review];
  return <section className="sim">
    <div className="pvRow"><h2>Warning cutoff</h2><output htmlFor="cutoff">{percent(index / 1000)}</output></div>
    <div className="legend"><span>Phishing caught</span><span>False alarms</span></div>
    <Curve index={index}/>
    <div className="sliderWrap">
      <input id="cutoff" aria-label="Warning cutoff" type="range" min="0" max="1000" step="1"
        value={index} aria-valuetext={percent(index / 1000)} onChange={e => setIndex(Number(e.target.value))}/>
      <div className="pvTicks"><span>More warnings</span><span>Fewer warnings</span></div>
    </div>
    <div className="switch">
      <button aria-pressed={index === review} onClick={() => setIndex(review)}>Include review prompts</button>
      <button aria-pressed={index === strict} onClick={() => setIndex(strict)}>Strong warnings only</button>
    </div>
    <p className="caption">{index === review ?
      "Move the slider to see how many phishing pages slip through as the cutoff rises." :
      "Compared with including review prompts, this gives " + sign(point.tp - base.tp) +
      " detections and " + sign(point.fp - base.fp) + " false alarms."}</p>
  </section>;
}

function Summary({point}) {
  return <section className="summaryPanel" aria-live="polite" aria-atomic="true">
    <h2>What the model caught</h2>
    <div className="rate"><div className="pvRow"><h3>Phishing caught</h3><b>{percent(point.recall)}</b></div>
      <p>{point.tp} of {point.positive} phishing screenshots triggered a warning. <strong>{point.fn} missed.</strong></p>
    </div>
    <div className="rate alarms"><div className="pvRow"><h3>False alarms</h3><b>{percent(point.falseRate)}</b></div>
      <p>{point.fp} of {point.comparison} comparison images triggered a warning. These images serve as the non-phishing group.</p>
    </div>
    <div className="rate"><div className="pvRow"><h3>Warnings that were correct</h3><b>{percent(point.precision)}</b></div>
      <p>{point.warned ? point.tp + " of " + fmt(point.warned) +
        " warnings were on phishing examples. This share depends on the mix of pages tested." :
        "There were no warnings, so precision can’t be calculated."}</p>
    </div>
  </section>;
}

const outcomes = [
  ["Caught", "A phishing example triggered a warning. The model spotted a suspicious layout."],
  ["Missed", "The model missed a phishing screenshot. A quiet scan can still miss an attack."],
  ["False alarm", "A comparison page triggered a warning. Ordinary login pages can resemble phishing pages."],
  ["No warning", "A comparison page stayed below the warning cutoff. This does not verify the website."]
];

function Breakdown({point}) {
  const [selected, select] = useState(1);
  const values = [point.tp, point.fn, point.fp, point.tn];
  const cell = i => <td key={i}><button aria-pressed={selected === i} onClick={() => select(i)}>
    <b>{fmt(values[i])}</b>{outcomes[i][0]}</button></td>;
  return <div className="pvSplit">
    <table aria-label="Confusion matrix">
      <thead><tr><th>Test group</th><th>Warned</th><th>No warning</th></tr></thead>
      <tbody><tr><th scope="row">Phishing</th>{cell(0)}{cell(1)}</tr>
        <tr><th scope="row">Comparison</th>{cell(2)}{cell(3)}</tr></tbody>
    </table>
    <div><h3>{outcomes[selected][0]} · {fmt(values[selected])}</h3>
      <p>{outcomes[selected][1]}</p><p>Select any cell to explore what it means.</p>
      <p>The classifier flagged {point.withheld} of {screening.unseen_total} phishing examples from three brands excluded during training (Amazon, DHL and Facebook).</p>
    </div>
  </div>;
}

function Technical({index}) {
  const [mode, setMode] = useState("roc");
  const p = points[index];
  return <div className="pvSplit">
    <div>
      <div className="switch">
        <button aria-pressed={mode==="roc"} onClick={() => setMode("roc")}>ROC</button>
        <button aria-pressed={mode==="pr"} onClick={() => setMode("pr")}>Precision vs recall</button>
      </div>
      <h3 className="axis">{axes[mode][1]}</h3><Curve index={index} mode={mode}/>
    </div>
    <div>
      <h3>Page screening at {percent(index/1000)}</h3>
      <dl>{[["Detection rate (recall)", percent(p.recall)], ["Precision", percent(p.precision)],
        ["F1 score", percent(p.f1)], ["False alarm rate", percent(p.falseRate)],
        ["ROC AUC across all scores", screening.test_results.auc.toFixed(3)]].map(([label,value]) =>
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      <p>{mode==="roc" ? "A curve closer to the top left catches more phishing with fewer false alarms." :
        "This curve compares how many phishing pages were caught with how often warnings were correct."} Each point uses a different warning cutoff.</p>
      <p>Recall asks how many scams triggered a warning. Precision asks how many warnings were right. F1 combines both and drops when either one is low.</p>
      <p>ROC compares the detection rate with the false alarm rate. AUC measures how well the scores rank a phishing page above a comparison page. A coin flip averages 0.5. Perfect ranking scores 1.</p>
      <p>MobileNetV2 features · {screening.train} training images · {screening.validation} validation images. Both presets use the same test set.</p>
    </div>
  </div>;
}

function Brands() {
  const [chosen, choose] = useState(0);
  const row = brand.matrix[chosen];
  return <div className="pvSplit">
    <div><h3>First guesses on the four original brands</h3>
      {brand.labels.map((key,i) => {
        const correct = brand.matrix[i][i], total = brand.matrix[i].reduce((a,b)=>a+b,0);
        return <button className="brandLine" key={key} aria-pressed={i===chosen} onClick={() => choose(i)}>
          {names[key]}<meter min="0" max={total} value={correct} aria-label={names[key]}/><span>{correct} / {total}</span>
        </button>;
      })}
      <p>For {names[brand.labels[chosen]]}, the model guessed correctly {row[chosen]} times. Other guesses were {row.map((n,i) =>
        i === chosen ? null : names[brand.labels[i]] + " (" + n + ")").filter(Boolean).join(", ")}.</p>
    </div>
    <div><h3>When does a brand appear?</h3>
      <p>Before applying the cutoff, {brand.correct} of {brand.n} first guesses were correct ({percent(brand.accuracy)}).</p>
      <p>With the separate {percent(brand.threshold)} brand cutoff, the model showed {brand.accepted} guesses and got {brand.accepted_correct} right. It withheld {brand.n - brand.accepted} others.</p>
      <p>It also incorrectly assigned a known brand to {brand.unknown_n - brand.unknown_rejected} of {brand.unknown_n} unsupported examples. The page slider does not affect brand recognition.</p>
    </div>
  </div>;
}

function Training() {
  const [kind, setKind] = useState("accuracy");
  const train = history[kind], validation = history["val_"+kind];
  const best = history.val_loss.indexOf(Math.min(...history.val_loss));
  const [epoch, setEpoch] = useState(best);
  const max = kind==="accuracy" ? 1 : Math.ceil(Math.max(...train,...validation)*10)/10;
  const format = n => kind==="accuracy" ? percent(n) : n.toFixed(3);
  const line = items => poly(items.map((n,i)=>[i/(items.length-1),n/max]));
  return <div className="pvSplit">
    <div>
      <div className="switch">
        <button aria-pressed={kind==="accuracy"} onClick={()=>setKind("accuracy")}>Accuracy</button>
        <button aria-pressed={kind==="loss"} onClick={()=>setKind("loss")}>Loss</button>
      </div>
      <div className="legend"><span>Training {format(train[epoch])}</span><span>Validation {format(validation[epoch])}</span></div>
      <div className="pvPlot">
        <div className="pvScale"><span>{format(max)}</span><span>0</span></div>
        <svg viewBox="0 0 440 160" preserveAspectRatio="none" role="img" aria-label={"Training and validation "+kind}>
          {[0,80,160].map(v => <path key={v} d={"M0 "+v+"H440"} className="gridLine"/>)}
          <polyline points={line(train)} className="mint"/><polyline points={line(validation)} className="gold"/>
          <path d={"M"+epoch*440/(train.length-1)+" 0v160"} className="reference"/>
        </svg>
      </div>
      <div className="sliderWrap"><input aria-label="Training epoch" type="range" min="1" max={train.length}
        value={epoch+1} onChange={e=>setEpoch(Number(e.target.value)-1)}/>
        <div className="pvTicks">Epoch {epoch+1} of {train.length}</div></div>
    </div>
    <div><h3>Which brand model worked better?</h3>
      <dl><div><dt>Custom CNN</dt><dd>{baseline.correct}/{baseline.n} · {percent(baseline.correct/baseline.n)}</dd></div>
        <div><dt>MobileNetV2</dt><dd>{brand.correct}/{brand.n} · {percent(brand.accuracy)}</dd></div></dl>
      <p>Transfer learning got {brand.correct-baseline.correct} more first guesses right on the same {brand.n} brand examples.</p>
      <p>One epoch is one pass through the practice images. Training shows how the model did on those images. Validation checks different images. A growing gap can mean the model memorized its practice set.</p>
      <p>Accuracy counts correct guesses. Loss measures the penalty for mistakes, especially confident ones. We kept epoch {best+1} because its validation loss was lowest.</p>
    </div>
  </div>;
}

function EarlierTests() {
  const [index, setIndex] = useState(review);
  if (!matchesReport) return <p>The older charts are unavailable because their saved totals disagree.</p>;
  return <details className="baseline"><summary>Earlier visual model and training charts <ChevronDown size={16}/></summary>
    <p className="lede">This older test used {fmt(screening.test)} screenshots from Phish-IRIS (2018). It judged the picture alone. The slider changes which scores count as warnings in this old test.</p>
    <div className="simulator">
      <Simulator index={index} setIndex={setIndex}/>
      <Summary point={points[index]}/>
      <div className="scope"><Info size={15}/><span>Test replay only. The slider leaves live scans unchanged. These results exclude domain checks and malware detection.</span>
        <button onClick={()=>setIndex(review)} disabled={index===review}><RotateCcw size={14}/>Reset</button></div>
    </div>
    <div className="more">
      {[[Grid2X2, "Explore the four outcomes", <Breakdown point={points[index]}/>],
        [Fingerprint, "Brand recognition", <Brands/>],
        [ChartSpline, "Detection curves and scores", <Technical index={index}/>],
        [ChartSpline, "Brand model training and comparison", <Training/>]].map(([Icon,title,body])=>
        <details key={title}><summary><Icon size={17}/>{title}<ChevronDown size={16}/></summary>{body}</details>)}
    </div>
    </details>;
}

function Hundred({title, count, total, label, remainder, tone}) {
  const rounded = Math.round(count * 100 / total);
  return <section className={"hundred " + tone}>
    <h2>{title}</h2>
    <p className="bigCount"><strong>{rounded}</strong> <span>out of 100</span> {label}</p>
    <div className="pageGrid" aria-hidden="true">
      {Array.from({length:100}, (_,i) => <i key={i} className={i < rounded ? "marked" : ""}/>)}
    </div>
    <p className="countLine"><b>{fmt(count)}</b> of {fmt(total)} {label}. <b>{fmt(total-count)}</b> {remainder}.</p>
  </section>;
}

const extraScams = fusion.review.test.tp - fusion.strong.test.tp;
const extraAlarms = fusion.review.test.fp - fusion.strong.test.fp;
const testedBrands = Object.values(expanded.by_brand).filter(row => row.total > 0).length;

function BrowserTest() {
  const [highOnly, setHighOnly] = useState(false);
  const {test:t, cutoff} = highOnly ? fusion.strong : fusion.review;
  return <>
    <h1>How often did PhishVision spot a scam?</h1>
    <p className="lede">We tested the browser model on {fmt(fusion.test)} saved pages. Phishing pages try to trick people into sharing passwords or other private details.</p>
    <div className="compareRow">
      <div className="switch" role="group" aria-label="Which warnings count in this example?">
        <button aria-pressed={!highOnly} onClick={() => setHighOnly(false)}>All warnings</button>
        <button aria-pressed={highOnly} onClick={() => setHighOnly(true)}>High risk only</button>
      </div>
      <span>Compare the same test pages. Your browser settings stay the same.</span>
    </div>
    <div className="liveMetrics" aria-live="polite" aria-atomic="true">
      <Hundred title="Phishing pages" count={t.tp} total={t.tp+t.fn}
        label="were caught" remainder="slipped through" tone="caught"/>
      <Hundred title="Genuine pages" count={t.fp} total={t.fp+t.tn}
        label="got a false alarm" remainder="got no warning" tone="mistakes"/>
      <div className="trade"><ArrowLeftRight size={19} aria-hidden="true"/>
        <p>{highOnly ? <>Counting only high-risk warnings avoided <b>{extraAlarms} false alarms</b> but missed <b>{extraScams} more phishing pages</b>.</> :
          <>Including suspicious warnings caught <b>{extraScams} more phishing pages</b> and caused <b>{extraAlarms} more false alarms</b> than counting high risk alone.</>}</p>
      </div>
    </div>
    <p className="gridNote">Each square represents one page in a group of 100. The colored squares show warnings, rounded to the nearest page.</p>
    <details className="baseline"><summary>How many warnings were right?<ChevronDown size={16}/></summary>
      <p className="lede">Of {fmt(t.tp+t.fp)} warnings, <b>{fmt(t.tp)} were correct ({percent(t.precision)})</b> and {t.fp} were false alarms. This share depends on how common scams are in the test.</p>
      <p className="lede">That answers a different question from the catch rate. Of {fmt(t.tp+t.fn)} phishing pages, {percent(t.recall)} triggered a warning. Of {fmt(t.fp+t.tn)} genuine pages, {percent(t.false_alarm_rate)} triggered one by mistake.</p>
    </details>
    <details className="baseline"><summary>What did the test measure?<ChevronDown size={16}/></summary>
      <p className="lede">The model scored each page using its web address, page structure, headings and sign-in forms. All warnings include suspicious and high-risk scores. High risk only counts the strongest signals.</p>
      <p className="lede">The selected view counts scores of about <b>{percent(cutoff)} or higher</b>. That number is the point where a warning starts. It does not tell you the odds that a page is dangerous.</p>
      <p className="lede">The Phish360 archive uses test domains kept separate from training. We reviewed these results during development. This test excludes live form changes, extra address checks and screenshots. Even a page with no warning can be harmful.</p>
    </details>
  </>;
}

export function Metrics() {
  return <main className="performance">
    <BrowserTest/>
    <details className="baseline"><summary>Can it recognize a brand from a screenshot?<ChevronDown size={16}/></summary>
      <p className="lede">A scam can copy a familiar logo. Naming the brand and detecting a scam are separate tasks.</p>
      <p className="lede">The newer image model can name {expanded.labels.length} brands. This test covered {testedBrands} of them. On {expanded.test.known} screenshots, it gave a name {expanded.test.shown} times and held back {expanded.test.known - expanded.test.shown} times. Of the names it gave, <b>{expanded.test.correct} were right</b> and {expanded.test.shown - expanded.test.correct} were wrong.</p>
      <p className="lede">This test used only the newer image model. The original four-brand model can still help with uncertain guesses in the app.</p>
    </details>
    <EarlierTests/>
  </main>;
}
