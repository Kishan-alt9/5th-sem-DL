import assert from "node:assert/strict";
import test from "node:test";
import {describe, parseAddress} from "./scan.js";

test("a rejected visual guess cannot drive the result", () => {
  const scan = {brand:null, candidates:[["paypal",.68]],
    site:{level:"neutral",title:"Low risk signals",reason:"Below the review cutoff."}};
  const [state, title, explanation] = describe(scan);
  assert.equal(state, "clear");
  assert.equal(title, "Low risk signals");
  assert.doesNotMatch(explanation, /PayPal|Yahoo|Microsoft|safe|%/);
  scan.incomplete = "Unable to read the active tab.";
  assert.equal(describe(scan)[0], "partial");
  scan.site.level = "alert";
  assert.equal(describe(scan)[0], "alert");
});

test("addresses use browser parsing and reject credentials and non-web protocols", () => {
  assert.equal(parseAddress("example.org/about").hostname, "example.org");
  assert.equal(parseAddress("http://example.org/").protocol, "http:");
  for (const value of ["", "not a url", "file:///tmp/path", "https://x@example.org/", "javascript:alert(1)"]) {
    assert.throws(() => parseAddress(value));
  }
});

test("a failed optional capture does not suppress browser warnings", () => {
  const site = {level:"warning", title:"Misleading address", reason:"Check the true domain."};
  assert.deepEqual(describe({site,incomplete:"No screenshot"}), ["warning", site.title, site.reason]);
});

test("a domain-only result remains partial", () => {
  assert.equal(describe({site:{level:"partial",title:"Address only"}})[0], "partial");
});
