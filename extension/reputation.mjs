// Non-overlapping IDs keep browser match records meaningful across updates.
export const feeds = [
  {key:"phishing", name:"Phishing.Database", base:10000,
    url:"https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/phishing-domains-ACTIVE.txt"},
  {key:"malware", name:"URLhaus via malware-filter", base:20000,
    url:"https://malware-filter.pages.dev/urlhaus-filter-hosts.txt"}
];
// Keep each feed under 400 redirect rules even at the input limit.
// Leave space for the second feed and up to 100 exact-host exceptions.
export const batch = 2500;
export const maxHosts = 950000;
export function parseHosts(text, feed, suffixes) {
  const result = new Set();
  let lines = 0;
  for (let line of text.split(/\r?\n/)) {
    line = line.split("#",1)[0].trim().toLowerCase();
    if (!line) continue;
    lines++;
    if (feed.key === "malware") {
      if (!/^(0\.0\.0\.0|127\.0\.0\.1)\s+/.test(line)) continue;
      line = line.replace(/^\S+\s+/, "");
    }
    if (line.length > 253 || !/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]+$/.test(line)) continue;
    if (suffixes.has(line) || suffixes.has("*."+line.split(".").slice(1).join(".")) ||
        /\.(local|localhost|internal|invalid|test|example|onion)$/.test(line)) continue;
    result.add(line);
  }
  if (result.size < 10 || result.size < lines * .5 || result.size > maxHosts) throw Error("Invalid feed");
  return [...result].sort();
}

export function feedRules(feed, hosts, warning) {
  const rules = [];
  for (let i=0;i<hosts.length;i+=batch) {
    const requestDomains = hosts.slice(i,i+batch);
    const id = feed.base + i/batch * 2;
    rules.push({id, priority:feed.base, action:{type:"redirect",
      redirect:{regexSubstitution:warning+"#"+feed.key+"/\\0"}},
      condition:{requestDomains, regexFilter:"^https?://.*", resourceTypes:["main_frame"]}},
      {id:id+1, priority:feed.base, action:{type:"block"},
        condition:{requestDomains,resourceTypes:["script"]}});
  }
  return rules;
}

export const belongs = (id, feed) => id >= feed.base && id < feed.base+1000;
export function matches(host, rules, feed) {
  const labels = host.replace(/\.$/,"").split(".");
  const names = new Set(labels.map((_,i) => labels.slice(i).join(".")));
  return rules.some(r=>belongs(r.id,feed) && r.action.type === "redirect" &&
    r.condition.requestDomains.some(d=>names.has(d)));
}

export function allowRule(host, id, tabId) {
  if (new URL("https://"+host+"/").hostname !== host || !/^[a-z0-9.:-]+$/.test(host))
    throw Error("Invalid host");
  return {id,priority:50000,action:{type:"allow"},condition:{
    regexFilter:"^https?://"+host.replaceAll(".", "\\.")+"(:[0-9]+)?/",
    resourceTypes:["main_frame"], ...(tabId == null ? {} : {tabIds:[tabId]})}};
}

export function loginWarning(site) {
  const b = site.behavior;
  if (!b || !(b.password || b.seenPassword)) return null;
  if (b.insecurePassword) return "This form could send your password without encryption.";
  if (b.targetChanged && b.externalPassword) return "The sign-in destination changed and a different address was observed.";
  if (site.nested) return "A second website name appears before the real domain on this sign-in page.";
  if (site.combined?.state === "elevated") return "The local model found strong signs of a fake sign-in page. It can be wrong.";
  return null;
}
