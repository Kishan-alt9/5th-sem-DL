import {readFileSync} from "node:fs";
import {infrastructureInputs,infrastructure} from "../extension/inference.mjs";
const {hosts,snapshot,model}=JSON.parse(readFileSync(0,"utf8"));
process.stdout.write(JSON.stringify(hosts.map(h=>model ? infrastructure(h,snapshot,model)?.score : infrastructureInputs(h,snapshot))));
