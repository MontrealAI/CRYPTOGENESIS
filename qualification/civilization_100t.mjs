// SOVEREIGN Ω civilization-scale exact arithmetic model. No external services or keys.
import { writeFileSync, readFileSync, statSync } from "node:fs";
// Local experiment artifact budget, not a protocol or population limit.
const EVIDENCE_MAX_BYTES=1024*1024;
import { check, dec, run } from "./civilization_100t_workbench/model.mjs";
const data=dec(run());
check(Buffer.byteLength(data, "utf8")<=EVIDENCE_MAX_BYTES,"local model report exceeds its 1 MiB evidence budget");
const args=process.argv.slice(2);
if(args[0]==="--verify" && args.length===2){check(statSync(args[1]).size<=EVIDENCE_MAX_BYTES,"reference report exceeds local evidence budget");check(readFileSync(args[1],"utf8")===data,"committed model results differ");console.log("PASS_MODEL_ONLY: exact model results reproduced");}
else if(args[0]==="--output" && args.length===2){writeFileSync(args[1],data,{flag:"wx"});console.log("PASS_MODEL_ONLY: model report created");}
else if(!args.length){process.stdout.write(data);}
else throw Error("usage: node civilization_100t.mjs [--verify FILE | --output NEWFILE]");
