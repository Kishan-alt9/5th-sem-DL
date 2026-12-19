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

// The address itself is never fetched. Only the protocol and hostname go to loopback.
export async function request(url, image, explain = false) {
  const headers = {"X-PhishVision-Host": url.hostname, "X-PhishVision-Scheme": url.protocol.slice(0, -1)};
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
  if (!result?.site?.feed || !result.site.visual ||
      result.hostname !== url.hostname.replace(/\.$/, "").replace(/^\[|\]$/g, "")) {
    throw Error("Unexpected result. Restart the updated server and try again.");
  }
  return result;
}

export const names = {paypal: "PayPal", microsoft: "Microsoft", yahoo: "Yahoo", dropbox: "Dropbox"};

export function describe(data) {
  const {feed, visual, http} = data.site;
  if (feed.matched) return ["alert", "Domain on threat list",
    "This domain or its parent is listed. Avoid opening it, signing in or downloading files."];
  if (data.decision === "Possible impersonation") return ["warning", "Possible impersonation",
    "This looks like " + (names[data.brand] || "a known service") +
    ", but the address isn’t on its login list. Use a trusted bookmark to sign in."];
  if (http) return ["warning", "Unencrypted connection",
    "This page uses HTTP. Avoid entering passwords or payment details."];
  if (visual.state === "elevated" && data.decision === "No mismatch detected") {
    return ["warning", "Check before signing in",
      "The address matches a known " + names[data.brand] +
      " login, but the layout resembles phishing pages. Use a trusted bookmark to sign in."];
  }
  if (visual.state === "elevated" || (visual.state === "review" && data.decision !== "No mismatch detected")) {
    return ["warning", "Check before signing in",
      "The layout resembles phishing pages. Check the address or use a trusted bookmark."];
  }
  if (data.incomplete) return ["partial", "Scan incomplete", data.incomplete];
  if (feed.state !== "current") return ["partial", "Limited scan",
    "The threat list is " + (feed.state === "stale" ? "outdated" : "unavailable") +
    ". Restart PhishVision to refresh it."];
  if (visual.state === "not requested") return ["partial", "No threat list match",
    "Only the domain was checked. This link could still lead to a harmful page."];
  if (!["below cutoff", "review"].includes(visual.state) || data.decision === "Brand model unavailable") {
    return ["partial", "Scan incomplete", "A local model couldn’t run. Check the server and try again."];
  }
  if (data.decision === "No mismatch detected") return ["clear", "Login address matches",
    "The address matches a known " + names[data.brand] + " login. This alone can’t guarantee safety."];
  return ["clear", "No warning signs found",
    "The domain isn’t on the threat list, and the visible page didn’t trigger a phishing warning."];
}
