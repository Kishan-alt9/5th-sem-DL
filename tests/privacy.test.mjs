import test from "node:test";
import assert from "node:assert/strict";
import {collectResources} from "../extension/privacy.mjs";

test("service matches use hostname boundaries, paths and unique names", () => {
  const scan = collectResources();
  const add = (...names) => scan.add(names.map(name => ({name})));
  add("https://notgoogle-analytics.com", "https://hotjar.com.invalid/",
    "https://facebook.com/profile", "https://googletagmanager.com/gtm.js",
    "https://example.invalid/?next=https://doubleclick.net");
  assert.deepEqual(scan.report(), {ads:[],trackers:[]});
  add("https://a.google-analytics.com/private-token", "https://google-analytics.com/",
    "https://facebook.com/tr/?id=private-token", "https://ad.doubleclick.net/test");
  assert.deepEqual(scan.report(), {trackers:["Google Analytics","Meta Pixel"],ads:["Google DoubleClick"]});
});
