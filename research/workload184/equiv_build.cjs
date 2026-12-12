// npm install --prefix /tmp/solc184 --ignore-scripts --no-fund --no-audit solc@0.8.30
// NODE_PATH=/tmp/solc184/node_modules node equiv_build.cjs > regenerated.json
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const solc = require('solc');
const version = solc.version();
if (version !== '0.8.30+commit.73712a01.Emscripten.clang') throw Error(version);
const hash = b => crypto.createHash('sha256').update(b).digest('hex');
const compiler = hash(fs.readFileSync(require.resolve('solc/soljson.js')));
const name = 'Escrow184.sol', content = fs.readFileSync(path.join(__dirname, name), 'utf8');
const settings = {optimizer: {enabled: true, runs: 200}, evmVersion: 'prague',
    outputSelection: {'*': {'*': ['abi', 'evm.bytecode.object', 'evm.deployedBytecode.object']}}};
const result = JSON.parse(solc.compile(JSON.stringify({language: 'Solidity',
    sources: {[name]: {content}}, settings})));
if (result.errors?.length) throw Error(JSON.stringify(result.errors));
const {abi, evm} = result.contracts[name].Escrow184;
const runtime = hash(Buffer.from(evm.deployedBytecode.object, 'hex'));
process.stdout.write(JSON.stringify({version, compiler, settings, source: hash(content),
    abi, creation: '0x' + evm.bytecode.object, runtime}) + '\n');
