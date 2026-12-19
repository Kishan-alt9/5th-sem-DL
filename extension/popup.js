import {request} from "../frontend/scan.js";

const tab = async () => (await chrome.tabs.query({active: true, currentWindow: true}))[0];

export async function scanTab(update) {
  const first = await tab();
  if (!/^https?:\/\//.test(first?.url)) throw Error("Open a regular HTTP or HTTPS page and try again.");
  const url = new URL(first.url);
  const unchanged = async () => {
    const now = await tab().catch(() => null);
    if (first.id !== now?.id || first.url !== now.url) {
      throw Error("Page changed. Reopen PhishVision on the tab you want to check.");
    }
  };
  update({host: url.hostname, busy: "Checking domain…"});
  const domain = await request(url);
  await unchanged();
  if (domain.site.feed.matched) return domain;
  update({host: url.hostname, busy: "Checking page…"});
  let bytes;
  try {
    const shot = await chrome.tabs.captureVisibleTab(first.windowId, {format: "jpeg", quality: 92});
    if (!/^data:image\/(jpeg|png);base64,/.test(shot)) throw Error();
    bytes = await (await fetch(shot)).blob();
  } catch {
    await unchanged();
    return {...domain, incomplete: "Chrome couldn’t capture the page. Only the domain was checked."};
  }
  await unchanged();
  let result;
  try {
    result = await request(url, bytes);
  } catch (error) {
    result = {...domain, incomplete: error.message};
  }
  await unchanged();
  return result;
}
