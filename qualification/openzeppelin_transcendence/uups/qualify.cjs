/* Qualify the registered local UUPS lifecycle against authenticated upstream sources. */
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");

const argv = process.argv.slice(2);
const compileOnly = argv[0] === "--compile-only";
if (compileOnly) argv.shift();
assert.equal(argv.length, compileOnly ? 5 : 7,
  "usage: qualify.cjs [--compile-only] TOOLCHAIN CONTRACTS_GIT UPGRADEABLE_GIT VERIFIED_NPM_ROOT [LOOPBACK_RPC ENGINE] OUTPUT");
const [toolchain, contracts, upgradeable, archives, endpoint, engine] = argv;
const output = argv.at(-1);
if (!compileOnly) assert.ok(/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(endpoint));
const digest = payload => createHash("sha256").update(payload).digest("hex");
const lock = fs.readFileSync(path.join(toolchain, "package-lock.json"));
const lockSha = "57dc0588c3f6637b08c3789577909c3ee7be187a1f37e0d2983f1c73ab45e786";
assert.equal(digest(lock), lockSha);
const ethers = require(path.resolve(toolchain, "node_modules/ethers"));
const solc = require(path.resolve(toolchain, "node_modules/solc"));
assert.equal(solc.version(), "0.8.30+commit.73712a01.Emscripten.clang");
const pins = {
  "contracts": [contracts, "5fd1781b1454fd1ef8e722282f86f9293cacf256"],
  "contracts-upgradeable": [upgradeable, "7bf4727aacdbfaa0f36cbd664654d0c9e1dc52bf"],
};
const git = (repo, ...args) => execFileSync("git", ["-C", repo, ...args]);
for (const [repo, commit] of Object.values(pins)) {
  assert.equal(git(repo, "rev-parse", "HEAD").toString().trim(), commit);
}
const imported = {};
const file = "QualificationRecord.sol";
const source = fs.readFileSync(path.join(__dirname, file));
const result = JSON.parse(solc.compile(JSON.stringify({
  language: "Solidity",
  sources: {[file]: {content: source.toString()}},
  settings: {evmVersion: "prague", optimizer: {enabled: true, runs: 200},
    outputSelection: {"*": {"*": ["abi", "storageLayout", "evm.bytecode.object",
      "evm.deployedBytecode.object", "evm.deployedBytecode.immutableReferences"]}}},
}), {import: name => {
  const parsed = /^@openzeppelin\/(contracts(?:-upgradeable)?)\/((?:[A-Za-z0-9_-]+\/)*[A-Za-z0-9_][A-Za-z0-9_.-]*\.sol)$/.exec(name);
  assert.ok(parsed, `unregistered import ${name}`);
  const [, family, relative] = parsed;
  const [repo, commit] = pins[family];
  const contents = git(repo, "show", `${commit}:contracts/${relative}`);
  assert.ok(contents.equals(fs.readFileSync(path.join(archives, family, relative))),
            `npm source and upstream Git differ: ${name}`);
  imported[name] = digest(contents);
  return {contents: contents.toString()};
}}));
assert.deepEqual((result.errors ?? []).filter(entry => entry.severity === "error"), []);
const {QualificationRecordV1: v1, QualificationRecordV2: v2} = result.contracts[file];
const proxyArtifact = result.contracts["@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol"].ERC1967Proxy;
const fields = artifact => artifact.storageLayout.storage.map(({label, slot, offset, type}) => [label, slot, offset, type]);
assert.deepEqual(fields(v1), [["recordedUnits", "0", 0, "t_uint256"]]);
assert.deepEqual(fields(v2), [...fields(v1), ["sequence", "1", 0, "t_uint256"]]);
const original = 128n * 10n ** 36n;
const implementationSlot = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc";
const provenance = {
  compiler: solc.version(), fork: "prague", lock_sha256: lockSha,
  upstream: Object.fromEntries(Object.entries(pins).map(([name, [, commit]]) => [name, commit])),
  fixture_sha256: digest(source), imports: imported, v1_layout: fields(v1), v2_layout: fields(v2),
};

function save(document) {
  fs.writeFileSync(output, JSON.stringify(document, null, 2) + "\n", {flag:"wx"});
}

async function test() {
  const runner = new ethers.JsonRpcProvider(endpoint, undefined, {cacheTimeout: -1});
  const owner = await runner.getSigner(0);
  const second = await runner.getSigner(1);
  const ownerAddress = await owner.getAddress();
  const rows = [];
  const factory = artifact => new ethers.ContractFactory(artifact.abi, "0x" + artifact.evm.bytecode.object, owner);

  async function deploy(name, artifact, ...inputs) {
    const instance = await factory(artifact).deploy(...inputs, {gasLimit: 2_000_000});
    const receipt = await instance.deploymentTransaction().wait();
    assert.equal(receipt.status, 1);
    rows.push({name, success: true, gas: receipt.gasUsed.toString()});
    return instance;
  }

  async function submit(name, accepted, send) {
    const tx = await send();
    let receipt;
    try {
      receipt = await tx.wait();
    } catch (error) {
      receipt = error.receipt;
      if (!receipt) throw error;
    }
    assert.equal(receipt.status, Number(accepted), name);
    rows.push({name, success: accepted, gas: receipt.gasUsed.toString()});
    return receipt;
  }

  async function refuse(name, instance, method, inputs, errorName, errorInputs = []) {
    const expected = instance.interface.encodeErrorResult(errorName, errorInputs);
    await assert.rejects(() => instance[method].staticCall(...inputs),
      error => error.code === "CALL_EXCEPTION" && error.data === expected, name);
    await submit(name, false, () => instance[method](...inputs, {gasLimit: 500_000}));
    rows.at(-1).refusal = {error: errorName, selector: expected.slice(0, 10)};
  }

  try {
    const first = await deploy("deploy_v1", v1);
    const next = await deploy("deploy_v2", v2);
    await refuse("implementation_initializer_refused", first, "initialize",
      [ownerAddress, original], "InvalidInitialization");
    const boot = first.interface.encodeFunctionData("initialize", [ownerAddress, original]);
    const proxy = await deploy("deploy_proxy_and_initialize", proxyArtifact, await first.getAddress(), boot);
    const proxyAddress = await proxy.getAddress();
    const active = new ethers.Contract(proxyAddress, v1.abi, owner);
    const implementation = async () =>
      ethers.getAddress("0x" + (await runner.getStorage(proxyAddress, implementationSlot)).slice(-40));
    assert.equal(await implementation(), await first.getAddress());
    assert.equal(await active.owner(), ownerAddress);
    assert.equal(await active.recordedUnits(), original);
    const reinitialize = next.interface.encodeFunctionData("initializeV2", [37]);
    const nextAddress = await next.getAddress();
    await refuse("proxy_initializer_replay_refused", active, "initialize",
      [ownerAddress, original], "InvalidInitialization");
    await refuse("non_owner_upgrade_refused", active.connect(second), "upgradeToAndCall",
      [nextAddress, reinitialize], "OwnableUnauthorizedAccount", [await second.getAddress()]);
    assert.equal(await implementation(), await first.getAddress());
    assert.equal(await active.recordedUnits(), original);
    const upgraded = await submit("owner_upgrade_and_reinitialize", true,
      () => active.upgradeToAndCall(nextAddress, reinitialize, {gasLimit: 500_000}));
    assert.equal(await implementation(), nextAddress);
    assert.ok(upgraded.logs.some(log => log.topics[0] === ethers.id("Upgraded(address)") &&
      ethers.getAddress("0x" + log.topics[1].slice(-40)) === nextAddress));
    const final = new ethers.Contract(proxyAddress, v2.abi, owner);
    assert.equal(await final.owner(), ownerAddress);
    assert.equal(await final.sequence(), 37n);
    assert.equal(await final.recordedUnits(), original);
    await refuse("proxy_reinitializer_replay_refused", final, "initializeV2", [99], "InvalidInitialization");
    assert.equal(await final.sequence(), 37n);
    assert.equal(await final.recordedUnits(), original);
    save({
      schema: "sovereign.qualification.openzeppelin-uups.v1",
      engine, ...provenance,
      retained_units: original.toString(), retained_unit_bits: original.toString(2).length, sequence: "37",
      same_proxy: true, same_owner: true, cases: rows,
      scope: "Local EVM reference. Source-identical OpenZeppelin imports and a purpose-built fixture.",
    });
    console.log(`Verified ${rows.length} UUPS operations and retained ${original.toString(2).length}-bit state.`);
  } finally {
    runner.destroy();
  }
}

if (compileOnly) {
  const bytecode = ([name, artifact]) => [name, {
    creation: artifact.evm.bytecode.object, runtime: artifact.evm.deployedBytecode.object,
    immutables: Object.values(artifact.evm.deployedBytecode.immutableReferences).flat(),
  }];
  save({schema: "sovereign.qualification.openzeppelin-uups-compiled.v1", ...provenance,
    code: Object.fromEntries(Object.entries({v1, v2, proxy: proxyArtifact}).map(bytecode))});
} else {
  test().catch(error => { console.error(error); process.exitCode = 1; });
}
