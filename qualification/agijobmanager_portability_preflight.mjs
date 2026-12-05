// Source-pinned static qualification only. No network, transaction or signing authority.
// Usage: node qualification/agijobmanager_portability_preflight.mjs <validation.md> <AGIJobManager.sol> <evm.py> <prague_worker.py>
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
const pins = [
  {
    "repo": "MontrealAI/AGIJobManager",
    "ref": "ed5369094c6ff277f74b077b3cb26f86afa16a67",
    "path": "docs/releases/v0.8.0/VALIDATION.md",
    "blob": "2765667914b31e00e06e9fcbbf91d8d578ff9e45"
  },
  {
    "repo": "MontrealAI/AGIJobManager",
    "ref": "ed5369094c6ff277f74b077b3cb26f86afa16a67",
    "path": "contracts/AGIJobManager.sol",
    "blob": "790d1c2f1e065ac91a9fd55457578f4164787307"
  },
  {
    "repo": "MontrealAI/CRYPTOGENESIS",
    "ref": "4c0d79cc1a5766e151ebe001aa6554a8da9dffe5",
    "path": "sovereign_compute/evm.py",
    "blob": "78375a49e3e1320b4fbfd2cc93c3322db428255a"
  },
  {
    "repo": "MontrealAI/CRYPTOGENESIS",
    "ref": "4c0d79cc1a5766e151ebe001aa6554a8da9dffe5",
    "path": "sovereign_compute/prague_worker.py",
    "blob": "4b53d5f2c87915843034dd12143f042f2ef6d24f"
  }
];
function audit(report,contract,evm,worker) {
  const capture=(source,re,label)=>{const m=source.match(re);if(!m)throw Error("Unrecognized pinned source: "+label);return m[1]};
  const read=k=>BigInt(capture(evm,new RegExp("^"+k+" = ([0-9_]+)$","m"),k).replaceAll("_",""));
  const bytes=BigInt(capture(report,/Runtime:\s*([0-9,]+) bytes, under EIP-170/,"published runtime size").replaceAll(",",""));
  const cap=read("MAX_GAS"),code=read("MAX_CODE_BYTES"),gas=bytes*200n;
  if(!contract.includes("if (block.chainid == 1)")||!contract.includes("else if (block.chainid == 11155111)")||!/else if \(block\.chainid != 1337 && block\.chainid != 31337\)\s*\{\s*revert InvalidParameters\(\);/.test(contract)||!contract.includes("IERC20Metadata(usdcTokenAddress).decimals() != 6"))throw Error("Unrecognized constructor policy");
  if(!worker.includes('U64(int(request["chain"][:16], 16))'))throw Error("Unrecognized native chain-id derivation");
  const stringify=n=>n.toString();
  return {status:"STATIC_PREFLIGHT_ONLY",deployment_executed:false,runtime_size_source:"published v0.8.0 validation retained at v0.9.0; v0.9.0 release states production Solidity/compiler settings unchanged; not locally recompiled",runtime_bytes:stringify(bytes),runtime_cap_bytes:stringify(code),fits_code_limit:bytes<=code,code_deposit_gas:stringify(gas),message_gas_cap:stringify(cap),deposit_exceeds_cap:gas>cap,additional_deposit_gas_needed:stringify(gas>cap?gas-cap:0n),max_accounts:stringify(read("MAX_ACCOUNTS")),max_storage_slots:stringify(read("MAX_SLOTS")),max_initcode_bytes:stringify(read("MAX_INPUT")),worker_timeout_seconds:capture(evm,/timeout=(\d+)\)/,"worker timeout"),native_chain_id_derivation:"first 64 bits of native chain identity",constructor_chain_ids:[1,11155111,1337,31337],constructor_token_decimals:6,constructor_chain_policy:"mainnet and Sepolia require specific canonical token addresses; other chain IDs except 1337 and 31337 are refused",verdict:gas>cap||bytes>code?"STATIC_BLOCKER":"NO_SIZE_OR_DEPOSIT_GAS_BLOCKER_ESTABLISHED"};
}
function controls(audit,inputs) {
 const expect=(v,label)=>{if(!v)throw Error("failed control "+label)};
 const [report,contract,evm,worker]=inputs;
 const out=audit(...inputs);
 expect(out.code_deposit_gas==="4907400","exact code gas");
 expect(out.additional_deposit_gas_needed==="2907400","exact deficit");
 expect(out.deposit_exceeds_cap&&out.fits_code_limit,"independent gas and code bounds");
 expect(audit(report,contract,evm.replace("MAX_GAS = 2_000_000","MAX_GAS = 4_907_400"),worker).deposit_exceeds_cap===false,"deposit equality not sufficient for constructor");
 expect(audit(report.replace("24,537 bytes, under EIP-170","24,577 bytes, under EIP-170"),contract,evm,worker).fits_code_limit===false,"oversize runtime");
 for(const [idx,changed] of [[0,report.replace("Runtime:","Altered runtime:")],[1,contract.replace("block.chainid != 31337","block.chainid != 42")],[2,evm.replace("MAX_GAS =","MISSING_GAS =")],[3,worker.replace('U64(int(request["chain"][:16], 16))',"0")]]) {
   const x=[...inputs];x[idx]=changed;let refused=false;try{audit(...x)}catch{refused=true}expect(refused,"unrecognized source "+idx);
 }
 return 9;
}
const paths=process.argv.slice(2);
if(paths.length!==pins.length) throw Error('Provide the four exact pinned source files in order: '+JSON.stringify(pins));
const inputs=paths.map((path,i)=>{const bytes=readFileSync(path);const hash=createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');if(hash!==pins[i].blob)throw Error('Source blob mismatch: '+pins[i].path);return bytes.toString('utf8')});
console.log(JSON.stringify({...audit(...inputs),controls_passed:controls(audit,inputs),pins},null,2));
