// Forward passes for the exact frozen networks exported by training/export_browser.py.
function dense(net, input) {
  let x = input;
  for (const {w, b} of net.layers) {
    const y = b.slice();
    if (w.length !== x.length) throw Error("Incompatible browser model");
    for (let i = 0; i < x.length; i++) if (x[i]) {
      for (let j = 0; j < y.length; j++) y[j] += x[i] * w[i][j];
    }
    x = y.length === 1 ? y : y.map(v => Math.max(0, v));
  }
  return 1 / (1 + Math.exp(-x[0]));
}

function maxima(a, b) {
  return a.map((v, i) => Math.max(v, b[i]));
}

export function convolution(x, [kernel, bias]) {
  const out = [];
  for (let pos = 0; pos <= x.length - kernel.length; pos++) {
    const y = bias.slice();
    for (let k = 0; k < kernel.length; k++) {
      const row = x[pos+k];
      for (let i = 0; i < row.length; i++) if (row[i]) {
        const weights = kernel[k][i];
        for (let j = 0; j < y.length; j++) y[j] += row[i] * weights[j];
      }
    }
    out.push(y.map(v => Math.max(v, 0)));
  }
  return out;
}

export function hostnameScore(host, cnn) {
  const tokens = host.slice(-253).padStart(253, "\0");
  const embedding = Array.from(tokens, c => cnn.embedding[0][c.charCodeAt(0)]);
  const first = convolution(embedding, cnn.conv1d);
  const pooled = [];
  for (let i = 0; i+1 < first.length; i+=2) pooled.push(maxima(first[i], first[i+1]));
  const last = convolution(pooled, cnn.conv1d_1).reduce(maxima);
  return dense({layers:[{w:cnn.dense[0], b:cnn.dense[1]}]}, last);
}

function signal(score, strong, review = strong) {
  if (!(score >= 0 && score <= 1 && review > 0 && review <= strong && strong <= 1))
    throw Error("Invalid local model output");
  return {score, threshold:strong, advisory:review,
    state:score >= strong ? "elevated" : score >= review ? "review" : "below cutoff"};
}

export function pageSignals(page, address, models) {
  const {counts, flags} = page;
  const words = new Uint8Array(1024);
  for (let i = 0; i < 128; i++) {
    const byte = parseInt(page.words.slice(2*i, 2*i+2), 16);
    for (let bit = 0; bit < 8; bit++) words[i*8+bit] = (byte >> bit) & 1;
  }
  const branch = (model, x) => x.some(Boolean) ?
    signal(dense(model, x), model.cutoff) : {state:"no features"};
  const dom = branch(models.page.dom, counts.map(Math.log1p));
  const text = branch(models.page.text, words);
  const behavior = {...flags, password:!!counts[2], state:"observed"};
  if (dom.score == null && text.score == null)
    return {behavior, dom, text, combined:{state:"unavailable"}};
  const net = models.fusion;
  const x = [address.score, dom.score ?? 0, text.score ?? 0, +(dom.score != null), +(text.score != null),
    +!!(counts[2] || flags.seenPassword), +!!((counts[0] && counts[3]) || flags.seenHiddenForm),
    +!!((counts[0] && counts[4]) || flags.seenEmbeddedForm)];
  const learned = dense(net, x);
  const high = flags.insecurePassword || (flags.externalPassword && flags.targetChanged);
  const floor = high ? net.strong : flags.externalPassword || flags.targetChanged ? net.review : 0;
  const combined = {...signal(Math.max(learned, floor), net.strong, net.review),
    learned, behavior_floor:floor, model:"page"};
  return {behavior, dom, text, combined};
}

// Use the bundled public suffix snapshot, including private and wildcard rules.
let suffixes, privateSuffixes;
function rootOf(parts) {
  let size = 0;
  for (let n = 1; n <= parts.length; n++) {
    const suffix = parts.slice(-n).join(".");
    if (suffixes.has("!" + suffix)) { size = n-1; break; }
    if (suffixes.has(suffix)) size = n;
    if (n < parts.length && suffixes.has("*." + suffix)) size = n+1;
  }
  return size && size < parts.length ? parts.slice(-size-1).join(".") : null;
}

function domains(host, snapshot) {
  if (host.includes(":") || /^[0-9.]+$/.test(host)) return {domain:host, nested:null};
  if (!suffixes) {
    privateSuffixes=new Set((snapshot.split('BEGIN PRIVATE DOMAINS')[1] || '').split(/\r?\n/));
    const rules = snapshot.split(/\r?\n/).filter(s => s && !s.startsWith("//"));
    suffixes = new Set(rules.map(s => /[^\x00-\x7f]/.test(s) ?
      new URL("https://" + s).hostname : s));
  }
  const labels = host.split(".");
  const domain = rootOf(labels) || labels.slice(-2).join(".");
  const prefix = labels.slice(0, -domain.split(".").length);
  while (prefix.length > 1) {
    const nested = rootOf(prefix);
    if (nested && nested !== domain) return {domain, nested};
    prefix.pop();
  }
  return {domain, nested:null};
}

function verdict({address, combined, behavior:b, nested, domain, http}) {
  if (b.insecurePassword) return ["alert","High risk","A password form points to an unencrypted destination. Avoid entering credentials."];
  if (b.targetChanged && b.externalPassword) return ["alert","High risk","A password form changed destination and an external destination was observed."];
  if (nested) return ["warning","Misleading address",nested + " appears before the actual ending, " + domain + ". Verify independently."];
  if (http) return ["warning","Unencrypted connection","Avoid entering passwords or payment details over HTTP."];
  if (combined.state === "elevated") return ["alert","High risk","The combined page model found strong phishing patterns. Avoid entering credentials."];
  if (b.targetChanged) return ["warning","Suspicious activity","A password form changed its destination. Verify independently."];
  if (b.externalPassword) return ["warning","Check the sign-in destination","A password form points to another origin. Check the provider."];
  if (combined.state === "review") return ["warning","Suspicious patterns","The combined score reached the review cutoff. Verify the address."];
  if (combined.state === "below cutoff") return ["neutral","Low risk signals","The combined score stayed below the review cutoff. This cannot verify safety."];
  if (address.state === "elevated") return ["warning","Suspicious address","The hostname CNN found unusual patterns. Check the domain independently."];
  if (combined.state === "unavailable") return ["partial","Scan incomplete","No usable page features yet. Rescan when the page finishes loading."];
  return ["partial","Address only","No strong address warning. The page itself has not been assessed."];
}

export function localScan(url, page, models) {
  const host = url.hostname.replace(/\.$/, "").replace(/^\[|\]$/g, "");
  const address = signal(hostnameScore(host, models.cnn), models.hostname.strong, models.hostname.review);
  const skipped = {state:"not requested"};
  const signals = page ? pageSignals(page, address, models) :
    {dom:skipped, text:skipped, behavior:skipped, combined:skipped};
  const site = {host, ...domains(host, models.suffixes), address, visual:skipped, ...signals,
    http:url.protocol === "http:"};
  [site.level, site.title, site.reason] = verdict(site);
  return {hostname:host, site};
}

// Observable hosting structure, without a third-party lookup or registration claims.
export function infrastructureInputs(host,snapshot) {
  const {domain,nested}=domains(host,snapshot);
  const parts=domain.split(".");
  const base=parts[0];
  const suffix=parts.slice(1).join(".");
  const prefix=host===domain ? [] : host.slice(0,-domain.length-1).split(".");
  const ip=host.includes(":") || /^[0-9.]+$/.test(host);
  return [
    +ip, +!!privateSuffixes?.has(suffix), +!!nested, +host.includes("xn--"),
    Math.min(prefix.length,6)/6, +(prefix[0]==="www"),
    Math.min(4,parts.length-1)/4, Math.min(12,parts.at(-1).length)/12,
    base.length/63, (base.match(/[0-9]/g)||[]).length/Math.max(base.length,1),
    +(base.includes("-")), Math.max(0,...prefix.map(s=>s.length))/63
  ];
}

export function infrastructure(host,snapshot,model) {
  if (!model || host==="localhost" || !host.includes(".") || /^[0-9.]+$/.test(host)) return null;
  const x=infrastructureInputs(host,snapshot);
  const score=dense(model,x.slice(1));
  return {review:score>=model.cutoff, score, shared:!!x[1],depth:Math.round(x[4]*6)};
}
