import {build} from "esbuild";
import {copyFileSync} from "node:fs";
import {resolve} from "node:path";

for (const [entry, outdir] of [["dashboard.jsx", "dist"], ["../extension/popup.jsx", "../extension/dist"]]) {
  await build({
    entryPoints: [entry], outdir, bundle: true, minify: true, jsx: "automatic",
    nodePaths: [resolve("node_modules")], target: "chrome110",
    define: {"process.env.NODE_ENV": '"production"'}
  });
}
copyFileSync("index.html", "dist/index.html");
