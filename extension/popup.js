import {activity} from "./activity.js";
import {inspect,hosting} from "./scan.js";
import {request} from "../frontend/scan.js";

const tab = async () => (await chrome.tabs.query({active: true, currentWindow: true}))[0];

async function readSummary(id) {
  const read = () => chrome.tabs.sendMessage(id, {type:"pv-summary"}, {frameId:0});
  try {
    const summary = await read();
    if (summary) return summary;
  } catch {
    // A missing receiver is expected on tabs open before an extension reload.
  }
  try {
    await chrome.scripting.executeScript({target:{tabId:id}, files:["dist/content.js"]});
    return await read();
  } catch { return null; }
}

export async function scanTab(update, includeImage = false) {
  const first = await tab();
  if (!/^https?:\/\//.test(first?.url)) throw Error("Open a regular HTTP or HTTPS page and try again.");
  const url = new URL(first.url);
  const unchanged = async () => {
    const now = await tab().catch(() => null);
    if (first.id !== now?.id || first.url !== now.url) {
      throw Error("Page changed. Reopen PhishVision on the tab you want to check.");
    }
  };
  update({host:url.hostname, busy:"Checking page"});
  const page = await readSummary(first.id);
  await unchanged();
  let image, incomplete;
  if (includeImage) {
    try {
      const shot = await chrome.tabs.captureVisibleTab(first.windowId, {format:"jpeg", quality:92});
      if (!/^data:image\/(jpeg|png);base64,/.test(shot)) throw Error();
      image = await (await fetch(shot)).blob();
    } catch {
      incomplete = "Chrome couldn't capture the screenshot. Visual checks were skipped.";
    }
    await unchanged();
  }
  let result;
  try {
    result = image ? await request(url, image, false, page) : await inspect(url, page);
  } catch (error) {
    if (!image) throw error;
    result = await inspect(url, page);
    incomplete = error.message;
  }
  await unchanged();
  if (!page) incomplete = "Chrome did not return a page summary. Refresh this tab and rescan. If it persists, check PhishVision’s site access.";
  const privacy = page ? await chrome.tabs.sendMessage(first.id, {type:"pv-privacy"}, {frameId:0}).catch(() => null) : null;
  const blocks = await activity(first.id,privacy?.since);
  await unchanged();
  return {...result, incomplete, privacy, blocks, hosting:hosting(result.hostname)};
}
