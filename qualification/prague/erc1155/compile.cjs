const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const solc = require('./toolchain/node_modules/solc');

const root = __dirname;
const registration = fs.readFileSync(path.join(root, 'protocol.json'));
const plan = JSON.parse(registration);
const sourceName = plan.schema === 'sovereign.launch-assets.v1' ? 'LaunchAssets.sol' : 'QualificationMultiToken.sol';
const source = fs.readFileSync(path.join(root, sourceName), 'utf8');
const hash = value => createHash('sha256').update(value).digest('hex');
const lock = fs.readFileSync(path.join(root, 'toolchain/package-lock.json'));
assert.deepEqual(lock, fs.readFileSync(path.join(root, 'source/qualification/prague/toolchain/package-lock.json')));
assert.equal(solc.version(), plan.compiler);
assert.equal(require('./toolchain/node_modules/@openzeppelin/contracts/package.json').version, plan.openzeppelin);

const imported = new Map();
function imports(name) {
  assert.ok(name.startsWith('@openzeppelin/contracts/') && !name.split('/').includes('..'));
  const contents = fs.readFileSync(path.join(root, 'toolchain/node_modules', name), 'utf8');
  imported.set(name, hash(contents));
  return {contents};
}
const settings = {evmVersion: 'prague', optimizer: {enabled: true, runs: 200},
  outputSelection: {'*': {'*': ['abi', 'evm.bytecode.object', 'evm.deployedBytecode.object', 'evm.methodIdentifiers']}}};
const output = JSON.parse(solc.compile(JSON.stringify({language: 'Solidity', sources: {[sourceName]: {content: source}},
  settings}), {import: imports}));
assert.deepEqual((output.errors || []).filter(item => item.severity === 'error'), []);
const compiled = {};
for (const [name, value] of Object.entries(output.contracts[sourceName])) {
  compiled[name] = {abi: value.abi, creation: value.evm.bytecode.object,
    runtime: value.evm.deployedBytecode.object, selectors: value.evm.methodIdentifiers};
}
if (plan.contracts?.variance === 'Variance') {
  const vyper = JSON.parse(fs.readFileSync(path.join(root, 'source/qualification/prague/variance-vyper.json')));
  assert.equal(vyper.source_sha256, hash(fs.readFileSync(path.join(root, 'source/qualification/prague/Variance.vy'))));
  compiled.Variance = {...vyper, creation: vyper.create};
}
const report = {compiler: solc.version(), package: `@openzeppelin/contracts@${plan.openzeppelin}`,
  source_sha256: hash(source), registration_sha256: hash(registration), lock_sha256: hash(lock),
  import_sha256: Object.fromEntries([...imported].sort(([a], [b]) => a.localeCompare(b))), settings, compiled};
fs.writeFileSync(process.argv[2], JSON.stringify(report, null, 2) + '\n', {flag: 'wx'});
