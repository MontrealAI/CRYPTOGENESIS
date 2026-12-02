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
};
const profile = process.argv[3] || "commerce";
if (!Object.hasOwn(profiles, profile)) throw Error("unknown example profile");
const [filename, output] = profiles[profile];
const source = fs.readFileSync(path.join(__dirname, filename), "utf8");
const settings = {optimizer: {enabled:true, runs:200}, evmVersion:"prague", metadata:{bytecodeHash:"none"},
                  outputSelection:{"*":{"*":["abi","evm.bytecode.object","evm.deployedBytecode.object","evm.methodIdentifiers"]}}};
const input = {language:"Solidity", sources:{[filename]:{content:source}}, settings};
const result = JSON.parse(solc.compile(JSON.stringify(input)));
for (const diagnostic of result.errors || []) {
  if (diagnostic.severity === "error") throw Error(diagnostic.formattedMessage);
}
const artifacts = {};
for (const [name, entry] of Object.entries(result.contracts[filename])) {
  artifacts[name] = {abi:entry.abi, create:entry.evm.bytecode.object, runtime:entry.evm.deployedBytecode.object,
                     selectors:entry.evm.methodIdentifiers};
}
const bundle = {compiler:solc.version(), settings, source_sha256:crypto.createHash("sha256").update(source).digest("hex"), artifacts};
fs.writeFileSync(path.join(__dirname, output), JSON.stringify(bundle,null,2)+"\n");
