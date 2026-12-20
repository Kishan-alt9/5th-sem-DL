import {build} from "esbuild";
import {copyFileSync, existsSync, readFileSync} from "node:fs";
import {resolve} from "node:path";

const samples = {};
for (const file of ["yahoo.png","uncertain.png"]) {
  const path = "../data/processed/demo/"+file;
  if (existsSync(path)) samples[file] = readFileSync(path).toString("base64");
}
for (const [entry, outdir] of [["dashboard.jsx", "dist"], ["../extension/popup.jsx", "../extension/dist"]]) {
  await build({
    entryPoints: [entry], outdir, bundle: true, minify: true, jsx: "automatic",
    nodePaths: [resolve("node_modules")], target: "chrome110",
    define: {__DEMO_IMAGES__: JSON.stringify(samples), "process.env.NODE_ENV": '"production"'}
  });
}
copyFileSync("index.html", "dist/index.html");
