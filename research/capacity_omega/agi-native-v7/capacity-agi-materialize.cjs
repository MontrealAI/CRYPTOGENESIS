// Rebuild exact public-source compiler artifacts for valueless native TEST only.
// npm dependencies: solc@0.8.37 and @openzeppelin/contracts@4.9.6, integrity-verified.
"use strict";
const fs=require("node:fs"), path=require("node:path"), cp=require("node:child_process"), crypto=require("node:crypto");
const {createRequire}=require("node:module");
const [manifestPath,agiPath,dependencyPath,outPath]=process.argv.slice(2);
if(![manifestPath,agiPath,dependencyPath,outPath].every(Boolean))throw Error("Usage: node materialize_agi.cjs manifest.json AGI_CHECKOUT npm_PROJECT OUTPUT_NEW");
const m=JSON.parse(fs.readFileSync(manifestPath,"utf8")),repo=path.resolve(agiPath),deps=path.resolve(dependencyPath),out=path.resolve(outPath);
const req=createRequire(path.join(deps,"package.json")),solc=req("solc");
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
function requireExact(ok,message){if(!ok)throw Error(message);}
requireExact(m.schema==="sovereign-agi-public-reconstruction-v1","manifest schema");
requireExact(cp.execFileSync("git",["-C",repo,"rev-parse","HEAD"],{encoding:"utf8"}).trim()===m.commit,"exact upstream source");
requireExact(solc.version()===m.solc,"exact compiler version");
const ozroot=path.join(deps,"node_modules","@openzeppelin","contracts");
requireExact(JSON.parse(fs.readFileSync(path.join(ozroot,"package.json"),"utf8")).version===m.openzeppelin,"exact OpenZeppelin version");
const patch=require(path.join(repo,"scripts/security/patch-openzeppelin-compiler.cjs"));
const sources={};
for(const row of m.sources){
 const n=row.path;
 const base=n.startsWith("@openzeppelin/contracts/")?ozroot:repo;
 const relative=n.startsWith("@openzeppelin/contracts/")?n.slice("@openzeppelin/contracts/".length):n;
 requireExact(!path.isAbsolute(relative)&&!relative.split("/").includes(".."),"source path");
 let raw=fs.readFileSync(path.join(base,relative));
 if(base===ozroot && patch.manifest.files[relative])raw=patch.patchSource(relative,raw);
 requireExact(sha(raw)===row.sha256,"exact source bytes: "+n);
 sources[n]={content:raw.toString("utf8")};
}
requireExact(Object.keys(sources).length===249,"complete ordered source list");
const input={language:"Solidity",sources,settings:m.compiler_settings};
function bytes(obj){return Buffer.from(JSON.stringify(obj),"utf8");}
function checkFile(name,raw){
 const pin=m.files[name];
 requireExact(raw.length===pin.bytes&&sha(raw)===pin.sha256,"byte-identical artifact: "+name);
 return raw;
}
function compileVariant(prefix,value){
 const i=checkFile(prefix+"-standard-input.json",bytes(value));
 const output=JSON.parse(solc.compile(i.toString("utf8")));
 requireExact(!(output.errors||[]).some(x=>x.severity==="error"),"compiler errors");
 const o=checkFile(prefix+"-standard-output.json",bytes(output));
 return {i,o,output};
}
const original=compileVariant("agi",input);
// Apply only the documented constructor-only native TEST port; no upstream changes.
let changed=sources["contracts/AGIJobManager.sol"].content;
function replaceOnce(from,to){
 requireExact(changed.split(from).length===2,"exact port boundary");
 changed=changed.replace(from,to);
}
replaceOnce("        address initialGovernor\n    ) ERC721(\"AGIJobs\", \"Job\") {\n        if (initialGovernor == address(0)) revert InvalidParameters();",
"        address initialGovernor,\n        uint256 sovereignChainId\n    ) ERC721(\"AGIJobs\", \"Job\") {\n        if (initialGovernor == address(0)) revert InvalidParameters();\n        if ((block.chainid == 1 || block.chainid == 11155111) && sovereignChainId != 0) revert InvalidParameters();");
replaceOnce("        } else if (block.chainid != 1337 && block.chainid != 31337) {",
"        } else if (block.chainid == 1337 || block.chainid == 31337) {\n            if (sovereignChainId != 0) revert InvalidParameters();\n        } else if (sovereignChainId == 0 || block.chainid != sovereignChainId) {");
requireExact(sha(changed)===m.port_source_sha256,"exact constructor-only port");
const variant={...input,sources:{...sources,"contracts/AGIJobManager.sol":{content:changed}}};
const port=compileVariant("agi-port",variant);
const originalCode=original.output.contracts["contracts/AGIJobManager.sol"].AGIJobManager.evm.deployedBytecode.object;
const portCode=port.output.contracts["contracts/AGIJobManager.sol"].AGIJobManager.evm.deployedBytecode.object;
requireExact(originalCode===portCode&&originalCode.length===24477*2,"runtime template exact");
fs.mkdirSync(out,{mode:0o700});
for(const [name,raw] of [["agi-standard-input.json",original.i],["agi-standard-output.json",original.o],["agi-port-standard-input.json",port.i],["agi-port-standard-output.json",port.o]])
 fs.writeFileSync(path.join(out,name),raw,{flag:"wx"});
console.log("PASS: 249 source units; four exact compiler artifacts; constructor-only port runtime template identical, "+(originalCode.length/2)+" bytes.");
