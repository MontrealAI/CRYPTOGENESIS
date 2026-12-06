const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");

const [toolchain, upstream, output] = process.argv.slice(2).map(p => path.resolve(p));
const solc = require(path.join(toolchain, "node_modules/solc"));
const plan = fs.readFileSync(path.join(__dirname, "protocol.json"));
const registration = JSON.parse(plan);
const digest = value => createHash("sha256").update(value).digest("hex");
const lock = fs.readFileSync(path.join(toolchain, "package-lock.json"));
const packageLock = "57dc0588c3f6637b08c3789577909c3ee7be187a1f37e0d2983f1c73ab45e786";
assert.equal(digest(lock), packageLock);
assert.equal(solc.version(), registration.compiler);
assert.equal(execFileSync("git", ["-C", upstream, "rev-parse", "HEAD"], {encoding: "utf8"}).trim(),
  registration.openzeppelin_commit);

const filename = "QualificationVault.sol";
const source = fs.readFileSync(path.join(__dirname, filename), "utf8");
const imports = {};
const settings = {evmVersion: registration.evm, optimizer: {enabled: true, runs: 200},
  outputSelection: {"*": {"": ["ast"], "*": ["abi", "evm.bytecode.object",
    "evm.deployedBytecode.object", "evm.deployedBytecode.immutableReferences", "evm.methodIdentifiers"]}}};
const result = JSON.parse(solc.compile(JSON.stringify({
  language: "Solidity", sources: {[filename]: {content: source}}, settings,
}), {import: name => {
  const prefix = "@openzeppelin/contracts/";
  assert.ok(name.startsWith(prefix) && !name.split("/").includes(".."));
  const repoPath = "contracts/" + name.slice(prefix.length);
  const contents = execFileSync("git", ["-C", upstream, "show", registration.openzeppelin_commit + ":" + repoPath],
    {encoding: "utf8"});
  imports[name] = digest(contents);
  return {contents};
}}));
assert.deepEqual((result.errors ?? []).filter(entry => entry.severity === "error"), []);

const declarations = new Map();
function findImmutables(value) {
  if (value && typeof value === "object") {
    if (value.nodeType === "VariableDeclaration" && value.mutability === "immutable") {
      declarations.set(String(value.id), value.name);
    }
    for (const entry of Object.values(value)) findImmutables(entry);
  }
}
for (const entry of Object.values(result.sources)) findImmutables(entry.ast);
const artifacts = Object.fromEntries(Object.entries(result.contracts[filename]).map(([name, value]) => {
  const runtime = value.evm.deployedBytecode;
  const immutables = Object.entries(runtime.immutableReferences).flatMap(([id, places]) => {
    assert.ok(declarations.has(id));
    return places.map(place => ({...place, variable: declarations.get(id)}));
  });
  return [name, {creation: value.evm.bytecode.object, runtime: runtime.object, immutables,
    selectors: value.evm.methodIdentifiers, abi: value.abi}];
}));
fs.writeFileSync(output, JSON.stringify({compiler: solc.version(), toolchain_lock_sha256: packageLock, settings,
  source_sha256: digest(source), protocol_sha256: digest(plan), upstream_commit: registration.openzeppelin_commit,
  import_sha256: Object.fromEntries(Object.entries(imports).sort()), artifacts}, null, 2) + "\n", {flag: "wx"});
