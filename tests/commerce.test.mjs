import test from "node:test";
import assert from "node:assert/strict";
import {shopHints,paymentScriptHint} from "../extension/commerce.mjs";

test("ordinary text and a single sale do not constitute a shop warning",()=>{
  assert.deepEqual(shopHints("90% off! Only 2 left",false),[]);
  assert.equal(shopHints("Buy now, 90% off",false).length,1);
  assert.equal(shopHints("Buy now, 90% off, only 2 left",false).length,2);
  assert.equal(shopHints("Bank transfer only. Last chance",true).length,2);
});
test("payment code hint requires all three reference groups in one script",()=>{
  const tokens=["cc-number","addEventListener('change'","XMLHttpRequest"];
  assert.equal(paymentScriptHint(tokens.join(" ")),true);
  for(const item of tokens)
    assert.equal(paymentScriptHint(tokens.filter(t=>t!==item).join(" ")),false);
});
