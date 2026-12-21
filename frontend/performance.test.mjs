import test from "node:test";
import assert from "node:assert/strict";
import {matchesReport, points, replay, review, strict, percent, screening} from "./performance.js";

test("all operating points preserve counts, including unseen brands", () => {
  assert.equal(points.length, 1001);
  assert.equal(matchesReport, true);
  assert.equal(points[review].withheld, screening.advisory.unseen_flagged);
  assert.equal(points[strict].withheld, screening.unseen_flagged);
  for (const [i,p] of points.entries()) {
    assert.equal(p.tp + p.fn + p.fp + p.tn, screening.test);
    for (const key of ["tp","fp","withheld"]) {
      assert.ok(Number.isInteger(p[key]) && p[key] >= 0);
      if (i) assert.ok(p[key] <= points[i-1][key]);
    }
    assert.ok(p.withheld <= p.tp);
  }
});

test("precision is unavailable when nothing triggered", () => {
  assert.equal(percent(replay(1000).precision), "—");
  assert.equal(replay(0).warned, screening.test);
  for (const value of [-1, 1001, 0.1, NaN]) assert.throws(() => replay(value), RangeError);
});

test("the review and strict presets use the correct denominators", () => {
  assert.equal(percent(points[review].recall), "78.2%");
  assert.equal(percent(points[review].falseRate), "15.6%");
  assert.equal(percent(points[review].precision), "71.7%");
  assert.equal(percent(points[strict].recall), "34.9%");
  assert.equal(percent(points[strict].falseRate), "1.7%");
});
