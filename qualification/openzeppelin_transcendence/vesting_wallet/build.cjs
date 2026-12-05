// Rebuild the public example with npm-installed solc@0.8.30.
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const solc = require(path.resolve(process.argv[2], "solc"));
if (solc.version() !== "0.8.30+commit.73712a01.Emscripten.clang") throw Error("unexpected Solidity toolchain");
const profiles = {
  commerce: ["NativeCommerce.sol", "contracts.json"],
  commission: ["CommissionPool.sol", "commission-pool.json"],
  frames: ["FrameCalibration.sol", "frame-calibration.json"],
  universal: ["UniversalTape.sol", "universal-tape-solidity.json"],
  splitter: ["@openzeppelin/contracts/finance/VestingWallet.sol", "vesting-wallet-solidity.json"],
};
const profile = process.argv[3] || "commerce";
if (!Object.hasOwn(profiles, profile)) throw Error("unknown example profile");
const [filename, output] = profiles[profile];
const prefix = "@openzeppelin/contracts/";
const modules = path.resolve(process.argv[2]);
const upstream = filename.startsWith(prefix);
if (upstream && require(path.join(modules, prefix, "package.json")).version !== "5.6.1") {
  throw Error("unexpected OpenZeppelin release");
}
const source = fs.readFileSync(path.join(upstream ? modules : __dirname, filename), "utf8");
const dependencies = {};
const settings = {optimizer: {enabled:true, runs:200}, evmVersion:"prague", metadata:{bytecodeHash:"none"},
                  outputSelection:{"*":{"*":["abi","evm.bytecode.object","evm.deployedBytecode.object","evm.deployedBytecode.immutableReferences","evm.methodIdentifiers"]}}};
const input = {language:"Solidity", sources:{[filename]:{content:source}}, settings};
const result = JSON.parse(solc.compile(JSON.stringify(input), {import(name) {
  if (!upstream || !name.startsWith(prefix) || name.split("/").includes("..")) return {error:"unsupported import"};
  const contents = fs.readFileSync(path.join(modules, name), "utf8");
  dependencies[name] = crypto.createHash("sha256").update(contents).digest("hex");
  return {contents};
}}));
for (const diagnostic of result.errors || []) {
  if (diagnostic.severity === "error") throw Error(diagnostic.formattedMessage);
}
const artifacts = {};
for (const [name, entry] of Object.entries(result.contracts[filename])) {
  const template = Buffer.from(entry.evm.deployedBytecode.object, "hex");
  const deployed = Buffer.from(template);
  const immutables = entry.evm.deployedBytecode.immutableReferences;
  if (Object.keys(immutables).length !== 2) throw Error("unexpected source immutable roster");
  for (const ref of Object.values(immutables).flat()) {
    if (ref.length !== 32 || template.subarray(ref.start, ref.start + ref.length).some(n => n !== 0))
      throw Error("unexpected immutable encoding");
    deployed[ref.start + 31] = 1;
  }
  artifacts[name] = {abi:entry.abi, create:entry.evm.bytecode.object, runtime:deployed.toString("hex"),
                     runtime_template:template.toString("hex"), immutable_references:immutables,
                     constructor_schedule:{start:1,duration:1}, selectors:entry.evm.methodIdentifiers};
}
const bundle = {compiler:solc.version(), settings, source_sha256:crypto.createHash("sha256").update(source).digest("hex"), artifacts};
if (upstream) bundle.upstream = {name:"@openzeppelin/contracts", version:"5.6.1", source:filename,
                                 dependencies:Object.fromEntries(Object.entries(dependencies).sort())};
fs.writeFileSync(path.join(__dirname, output), JSON.stringify(bundle,null,2)+"\n");
