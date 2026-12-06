const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const solc = require("solc");

const proxy = "@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol";
const fixture = "GovernedCounter.sol";
const paths = new Map();
const sources = {};

function enroll(name, content) {
  if (Object.hasOwn(sources, name)) return;
  sources[name] = { content };
  for (const match of content.matchAll(/^\s*import\s+(?:[^;]*?\sfrom\s+)?["']([^"']+)["']\s*;/gm)) {
    const imported = match[1].startsWith(".") ? path.posix.join(path.posix.dirname(name), match[1]) : match[1];
    if (Object.hasOwn(sources, imported)) continue;
    loadSource(imported);
  }
}

function loadSource(name) {
  assert.equal(path.posix.normalize(name), name);
  assert.match(name, /^@openzeppelin\/contracts(?:-upgradeable)?\/[a-zA-Z0-9_./-]+\.sol$/);
  const content = fs.readFileSync(path.join(__dirname, "node_modules", name), "utf8");
  paths.set(name, createHash("sha256").update(content).digest("hex"));
  enroll(name, content);
}

assert.match(solc.version(), /^0\.8\.35\+/);
const source = fs.readFileSync(path.join(__dirname, fixture), "utf8");
enroll(fixture, source);
if (!Object.hasOwn(sources, proxy)) loadSource(proxy);
const input = {
  language: "Solidity",
  sources,
  settings: {
    evmVersion: "prague",
    optimizer: { enabled: true, runs: 200 },
    metadata: { bytecodeHash: "none", appendCBOR: false },
    outputSelection: { "*": { "*": ["abi", "evm.bytecode.object", "evm.deployedBytecode.object"] } },
  },
};
const result = JSON.parse(solc.compile(JSON.stringify(input)));
const errors = (result.errors || []).filter(error => error.severity === "error");
assert.equal(errors.length, 0, errors.map(error => error.formattedMessage).join("\n"));
const artifacts = {};
for (const [file, name] of [[fixture, "GovernedCounter"], [fixture, "GovernedCounterV2"], [proxy, "ERC1967Proxy"]]) {
  const contract = result.contracts[file][name];
  artifacts[name] = { abi: contract.abi, creation: contract.evm.bytecode.object,
    runtime: contract.evm.deployedBytecode.object };
}
const report = { schema: "sovereign-uups-qualification-compilation.v1", solc: solc.version(), fork: "prague",
  fixture_sha256: createHash("sha256").update(source).digest("hex"),
  sources: Object.fromEntries([...paths.entries()].sort(([a], [b]) => a.localeCompare(b))), artifacts };
fs.writeFileSync(process.argv[2], JSON.stringify(report, null, 2) + "\n", { flag: "wx" });
