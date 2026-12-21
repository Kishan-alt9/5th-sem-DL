import test from "node:test";
import assert from "node:assert/strict";
import {batch, maxHosts, feeds, parseHosts, feedRules, matches, allowRule, loginWarning} from "../extension/reputation.mjs";
const hosts = Array.from({length:batch+1},(_,i)=> "bad"+i+".example.org");
for (const feed of feeds) test(feed.key+" parses, batches and limits scope",()=>{
  const format = h=>(feed.key==="malware"?"0.0.0.0 ":"")+h;
  const raw = ["# comment",...hosts.map(format),format("co.uk"),format("*.org"),format("127.0.0.1"),format("user@site.org")].join("\n");
  const list = parseHosts(raw,feed,new Set(["co.uk"]));
  assert.equal(list.length,hosts.length);
  assert.throws(()=>parseHosts("<html>",feed,new Set()));
  const rules = feedRules(feed,list,"chrome-extension://id/warning.html");
  assert.equal(rules.length,4);
  assert.equal(rules[1].action.type,"block");
  assert.deepEqual(rules[1].condition.resourceTypes,["script"]);
  assert.ok(matches("a."+hosts[0],rules,feed));
  assert.ok(!matches("not"+hosts[0],rules,feed));
});
test("trust is exact and tab exceptions stay scoped",()=>{
  const rule = allowRule("a.example.org",2,9);
  const pattern = new RegExp(rule.condition.regexFilter);
  assert.ok(pattern.test("https://a.example.org:443/"));
  for(const h of ["a.example.org@evil.org","a.example.org.evil.org","sub.a.example.org"])
    assert.ok(!pattern.test("https://"+h+"/"));
  assert.deepEqual(rule.condition.tabIds,[9]);
  assert.throws(()=>allowRule("a.*",2));
});
test("model blocks require a login indicator",()=>{
  const site={behavior:{},combined:{state:"elevated"}};
  assert.equal(loginWarning(site),null);
  site.behavior.password=true;
  assert.match(loginWarning(site),/model/);
  site.behavior.insecurePassword=true;
  assert.match(loginWarning(site),/encryption/);
});

test("two full feeds and trust rules stay below the browser regex limit",()=>{
  assert.ok(feeds.length*Math.ceil(maxHosts/batch)+100 < 1000);
});
