import {localScan} from "./inference.mjs";
import {request} from "../frontend/scan.js";

// The build loads local learned weights. Only the optional JPEG needs Python.
const models = __BROWSER_MODELS__;
export async function inspect(url, page = null) {
  return models ? localScan(url, page, models) : request(url, null, false, page);
}
