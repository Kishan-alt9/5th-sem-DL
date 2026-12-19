import assert from "node:assert/strict";
import test from "node:test";
import {describe, parseAddress} from "./scan.js";

test("a rejected brand guess on a general website never becomes a verdict", () => {
  // Replay the fields visible in the reported popup. No new inference or live request.
  const scan = {
    hostname: "www.youtube.com",
    brand: null,
    candidates: [["paypal", 0.6888], ["yahoo", 0.198], ["microsoft", 0.1036]],
    site: {feed: {state: "current", matched: false}, visual: {state: "below cutoff", score: 0.0113}}
  };
  const [state, title, explanation] = describe(scan);
  assert.equal(state, "clear");
  assert.equal(title, "No warning signs found");
  assert.doesNotMatch(explanation, /PayPal|Yahoo|Microsoft|safe|%/);
  scan.site.feed.state = "stale";
  assert.equal(describe(scan)[0], "partial");
  scan.site.feed.matched = true;
  assert.equal(describe(scan)[0], "alert");
});

test("a domain-only check never claims a clear visual result", () => {
  const site = {feed: {state: "current"}, visual: {state: "not requested"}};
  assert.equal(describe({site})[0], "partial");
  site.visual.state = "unavailable";
  assert.equal(describe({site})[0], "partial");
});

test("addresses use browser parsing and reject credentials and non-web protocols", () => {
  assert.equal(parseAddress("example.org/about").hostname, "example.org");
  assert.equal(parseAddress("http://example.org/").protocol, "http:");
  for (const value of ["", "not a url", "file:///tmp/path", "https://x@example.org/", "javascript:alert(1)"]) {
    assert.throws(() => parseAddress(value));
  }
});

test("a reviewed login with an elevated layout explains both signals", () => {
  const [state, , detail] = describe({brand: "paypal", decision: "No mismatch detected",
    site: {feed: {state: "current"}, visual: {state: "elevated"}}});
  assert.equal(state, "warning");
  assert.match(detail, /PayPal/);
  assert.match(detail, /layout resembles phishing/);
});
