import {build} from "esbuild";
import {copyFileSync, existsSync, readFileSync} from "node:fs";
import {resolve} from "node:path";
import {execFileSync} from "node:child_process";

const modelFile = "../models/browser.json";
const python = process.platform === "win32" ? "../.venv/Scripts/python.exe" : "../.venv/bin/python";
if (existsSync(python) && ["phish360/hostname.keras", "page360.json", "fusion360.json"]
    .every(p => existsSync("../models/" + p))) {
  execFileSync(resolve(python), ["-B", "-m", "training.export_browser"], {cwd:resolve(".."), stdio:"inherit"});
}
const weights = existsSync(modelFile) ? readFileSync(modelFile, "utf8") : "null";
if (weights === "null") console.warn("Missing browser weights. The extension will need the local API.");

const hostModel=readFileSync("../results/metrics/infrastructure.json","utf8");
const samples = {};
for (const file of ["yahoo.png","uncertain.png"]) {
  const path = "../data/processed/demo/"+file;
  if (existsSync(path)) samples[file] = readFileSync(path).toString("base64");
}
for (const [entry, outdir] of [["dashboard.jsx", "dist"], ["../extension/popup.jsx", "../extension/dist"]]) {
  await build({
    entryPoints: [entry], outdir, bundle: true, minify: true, jsx: "automatic",
    nodePaths: [resolve("node_modules")], target: "chrome110",
    define: {__HOST_MODEL__:hostModel, __BROWSER_MODELS__: weights, __DEMO_IMAGES__: JSON.stringify(samples), "process.env.NODE_ENV": '"production"'}
  });
}
await build({
  entryPoints: ["../extension/content.js", "../extension/worker.js", "../extension/warning.js"],
  outdir: "../extension/dist", bundle: true, minify: true, target: "chrome110",
  define: {__HOST_MODEL__:hostModel, __BROWSER_MODELS__: weights}
});
copyFileSync("index.html", "dist/index.html");
