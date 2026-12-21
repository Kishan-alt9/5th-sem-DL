// Match only known service endpoints. Never return raw URLs, paths or page text.
const services = [
  ["google-analytics.com", "Google Analytics"],
  ["googletagmanager.com", "Google Analytics", /^\/gtag\/js$/, /^G-/i],
  ["facebook.com", "Meta Pixel", /^\/tr\/?$/],
  ["connect.facebook.net", "Meta Pixel", /\/fbevents\.js$/],
  ["clarity.ms", "Microsoft Clarity"],
  ["hotjar.com", "Hotjar"],
  ["hotjar.io", "Hotjar"],
  ["api.mixpanel.com", "Mixpanel"],
  ["cdn.segment.com", "Segment"],
  ["api.segment.io", "Segment"],
  ["analytics.tiktok.com", "TikTok Pixel"],
  ["bat.bing.com", "Microsoft UET"],
  ["snap.licdn.com", "LinkedIn Insight", /\/insight\.min\.js$/],
  ["doubleclick.net", "Google DoubleClick", null, null, true],
  ["googlesyndication.com", "Google Ads", null, null, true],
  ["googleadservices.com", "Google Ads", null, null, true],
  ["adnxs.com", "Xandr", null, null, true],
  ["taboola.com", "Taboola", null, null, true],
  ["outbrain.com", "Outbrain", null, null, true],
  ["criteo.com", "Criteo", null, null, true]
];

export function collectResources() {
  const trackers = new Set(), ads = new Set();
  function add(entries) {
    for (const entry of entries) {
      if (!/^https?:\/\//i.test(entry.name)) continue;
      let url;
      try { url = new URL(entry.name); } catch { continue; }
      const host = url.hostname.replace(/\.$/, "");
      for (const [domain, name, path, id, ad] of services) {
        if (host !== domain && !host.endsWith("." + domain)) continue;
        if (path && !path.test(url.pathname)) continue;
        if (id && !id.test(url.searchParams.get("id") || "")) continue;
        (ad ? ads : trackers).add(name);
      }
    }
  }
  return {add, report: () => ({trackers:[...trackers], ads:[...ads]})};
}

export function checkAds(doc) {
  const concerns = new Set();
  const selector = 'a[rel~="sponsored" i], [data-ad-slot] a, [data-ad-client] a, [aria-label="Advertisement" i] a, a[aria-label="Advertisement" i]';
  const links = doc.querySelectorAll(":is(" + selector + ")[href]");
  for (const link of links) {
    let url;
    try { url = new URL(link.getAttribute("href"), doc.baseURI); } catch {continue;}
    if (url.protocol === "http:") concerns.add("An ad link uses an unencrypted connection.");
    if (link.hasAttribute("download") || /\.(exe|msi|apk|dmg|scr|bat|cmd|ps1|crx)$/i.test(url.pathname))
      concerns.add("An ad appears to offer a file download.");
    if (url.username || url.password) concerns.add("An ad has login details embedded in its address.");
  }
  return {links:links.length, concerns:[...concerns]};
}

// Keep only deduplicated labels for the lifetime of this document.
export function watchPrivacy() {
  const resources = collectResources();
  let observer;
  try {
    observer = new PerformanceObserver(list => resources.add(list.getEntries()));
    observer.observe({type:"resource", buffered:true});
  } catch { observer = null; }
  return () => {
    resources.add(performance.getEntriesByType("resource"));
    if (observer) resources.add(observer.takeRecords());
    return {...resources.report(), ...checkAds(document)};
  };
}
