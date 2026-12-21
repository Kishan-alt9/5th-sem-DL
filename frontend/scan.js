export function parseAddress(value) {
  const input = value.trim();
  let url;
  try {
    if (!input || /[\\\s]/.test(input) || /^(?!https?:)[a-z][\w+.-]*:\/\//i.test(input)) throw Error();
    url = new URL(/^https?:\/\//i.test(input) ? input : "https://" + input);
    if (url.username || url.password || url.port === "0" ||
        (!url.hostname.includes(".") && !url.hostname.includes(":") && url.hostname !== "localhost")) throw Error();
  } catch {
    throw Error("Enter a website address without spaces or login details.");
  }
  return url;
}

// Never fetch a submitted address. The optional page summary contains no raw text or URLs.
export async function request(url, image, explain = false, page = null) {
  const headers = {"X-PhishVision-Host": url.hostname, "X-PhishVision-Scheme": url.protocol.slice(0, -1)};
  if (page) headers["X-PhishVision-Page"] = JSON.stringify(page);
  if (image) headers["Content-Type"] = image.type;
  if (explain) headers["X-PhishVision-Explain"] = "1";
  const origin = location.protocol === "chrome-extension:" ? "http://127.0.0.1:8000" : "";
  let response;
  try {
    response = await fetch(origin + (image ? "/analyze" : "/check-host"), {
      method: "POST", headers, body: image, redirect: "error", credentials: "omit",
      signal: AbortSignal.timeout(45000)
    });
  } catch {
    throw Error("Start PhishVision with start.cmd, then try again.");
  }
  const result = await response.json().catch(() => null);
  if (!response.ok) throw Error(result?.error || "The local server couldn’t finish this scan.");
  if (!result?.site?.address || !result.site.combined || !result.site.visual ||
      result.hostname !== url.hostname.replace(/\.$/, "").replace(/^\[|\]$/g, "")) {
    throw Error("Unexpected result. Restart the updated server and try again.");
  }
  return result;
}

export const names = {
  adobe: "Adobe", alibaba: "Alibaba", amazon: "Amazon", amex: "American Express", aol: "AOL",
  apple: "Apple", att: "AT&T", bmo: "BMO", boa: "Bank of America", bradesco: "Bradesco",
  chase: "Chase", cibc: "CIBC", dhl: "DHL", dropbox: "Dropbox", facebook: "Facebook",
  google: "Google", irs: "IRS", itau: "Itaú", linkedin: "LinkedIn", microsoft: "Microsoft",
  nab: "NAB", natwest: "NatWest", netflix: "Netflix", orange: "Orange", paypal: "PayPal",
  santander: "Santander", sparkasse: "Sparkasse", tmobile: "T-Mobile", usaa: "USAA",
  wellsfargo: "Wells Fargo", xfinity: "Xfinity", yahoo: "Yahoo"
};

export const pct = n => (100 * n).toFixed(1) + "%";
export function describe(data) {
  const {level, title, reason} = data.site;
  if (data.incomplete && level !== "alert" && level !== "warning")
    return ["partial", "Scan incomplete", data.incomplete];
  return [level === "neutral" ? "clear" : level, title, reason];
}

export function value(signal) {
  if (signal.score != null) return pct(signal.score);
  return {"no features":"No usable input", "not requested":"Skipped"}[signal.state] || "Unavailable";
}

export function observations(b) {
  if (b.state !== "observed") return "Needs an open tab";
  const items = [];
  if (b.insecurePassword) items.push("Unencrypted destination");
  if (b.externalPassword) items.push("Cross-origin sign-in");
  if (b.targetChanged) items.push("Destination changed");
  if (b.latePassword) items.push("Password field added");
  return items.join(" · ") || (b.seenPassword ? "Password field present" : "No changes flagged");
}
