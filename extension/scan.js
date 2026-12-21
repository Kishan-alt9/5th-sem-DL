import {localScan,infrastructure} from "./inference.mjs";
import {request} from "../frontend/scan.js";

// The build loads local learned weights. Only the optional JPEG needs Python.
const models = __BROWSER_MODELS__;
export async function inspect(url, page = null) {
  return models ? localScan(url, page, models) : request(url, null, false, page);
}

// A missing bundle must never turn hovering into a server request.
const cache=new Map();
export function preview(origin) {
  const url=new URL(origin);
  if (!models || origin!==url.origin || !/^https?:$/.test(url.protocol) || url.hostname.length>253) return null;
  if (cache.has(origin)) return cache.get(origin);
  const {site}=localScan(url,null,models);
  const label=site.nested ? "Misleading address" : site.http ? "Unencrypted link" :
    site.address.state==="elevated" ? "Suspicious address" :
    site.address.state==="review" ? "Check the address" : "No obvious address warning";
  const result={label,warn:!!(site.nested || site.http || site.address.state!=="below cutoff")};
  if(cache.size>=128) cache.delete(cache.keys().next().value);
  cache.set(origin,result);
  return result;
}

export function hosting(host) {
  return models && infrastructure(host,models.suffixes,__HOST_MODEL__);
}
