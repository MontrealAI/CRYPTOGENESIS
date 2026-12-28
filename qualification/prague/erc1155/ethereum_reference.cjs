// Run the exact alias differential and a separately signed ordinary Ethereum journey.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const {createServer} = require('node:net');
const {spawn, execFileSync} = require('node:child_process');
const {Interface, Transaction, Wallet, version} = require('./toolchain/node_modules/ethers');

const [mode, nativePath, compiledPath, anvil, output] = process.argv.slice(2);
assert.ok(['aliases', 'signed'].includes(mode));
const native = JSON.parse(fs.readFileSync(nativePath));
const artifact = JSON.parse(fs.readFileSync(compiledPath));
const registration = fs.readFileSync(`${__dirname}/protocol.json`);
const plan = JSON.parse(registration);
const sha256 = value => createHash('sha256').update(value).digest('hex');
assert.equal(sha256(registration), native.registration_sha256);
assert.equal(artifact.registration_sha256, native.registration_sha256);
assert.equal(version, '6.15.0');
const ANVIL_SHA256 = '9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2';
assert.equal(sha256(fs.readFileSync(anvil)), ANVIL_SHA256);

const compiled = plan.contracts
  ? Object.fromEntries(Object.entries(plan.contracts).map(([role, name]) => [role, artifact.compiled[name]]))
  : {token: artifact.compiled.QualificationMultiToken, receiver: artifact.compiled.QualificationBatchHolder};
const interfaces = Object.fromEntries(Object.entries(compiled).map(([role, item]) => [role, new Interface(item.abi)]));
const keys = mode === 'signed' ? {alice: Wallet.createRandom(), bob: Wallet.createRandom()} : {};
const roles = ['alice', 'bob'];
const prefixed = input => `0x${input}`;
const addresses = Object.fromEntries(roles.map(role => [role, keys[role]?.address.toLowerCase() ?? prefixed(native.addresses[role])]));
const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));

async function freePort() {
  const socket = createServer();
  await new Promise(resolve => socket.listen(0, '127.0.0.1', resolve));
  const {port} = socket.address();
  await new Promise(resolve => socket.close(resolve));
  return port;
}

function mapAddress(address) {
  const role = Object.keys(addresses).find(key => addresses[key] === address.toLowerCase());
  if (role) return prefixed(native.addresses[role]);
  assert.equal(address.toLowerCase(), '0x' + '0'.repeat(40), 'unexpected address in token comparison');
  return address;
}

function mapToNative(parameters, values) {
  return Array.from(values, (value, index) => {
    switch (parameters[index].type) {
      case 'address': return mapAddress(value);
      case 'address[]': return value.map(mapAddress);
      default: return value;
    }
  });
}

function normalizeLog(log) {
  const abi = interfaces[Object.keys(interfaces).find(role => addresses[role] === log.address.toLowerCase())];
  const parsed = abi.parseLog(log);
  assert.ok(parsed, 'unknown token log in an executed scenario');
  const normalized = abi.encodeEventLog(parsed.fragment, mapToNative(parsed.fragment.inputs, parsed.args));
  return {address: mapAddress(log.address).slice(2), topics: normalized.topics.map(value => value.slice(2)),
    data: normalized.data.slice(2)};
}

async function main() {
  const port = await freePort();
  const child = spawn(anvil, ['--host', '127.0.0.1', '--port', String(port), '--hardfork', 'prague',
    '--accounts', '0', '--chain-id', '31337', '--block-base-fee-per-gas', '1', '--silent'],
  {stdio: ['ignore', 'ignore', 'pipe']});
  const errors = [];
  child.stderr.on('data', data => errors.push(data.toString()));
  const stopped = new Promise((resolve, reject) => {
    child.once('exit', resolve);
    child.once('error', reject);
  });
  let id = 0;
  async function request(method, params) {
    const sequence = ++id;
    const response = await fetch(`http://127.0.0.1:${port}`, {method:'POST', headers:{'content-type':'application/json'},
      body:JSON.stringify({jsonrpc:'2.0', id:sequence, method, params}), signal:AbortSignal.timeout(8000)});
    const reply = await response.json();
    assert.equal(reply.id, sequence);
    return reply;
  }
  async function rpc(method, ...params) {
    const reply = await request(method, params);
    assert.ok(!reply.error && Object.hasOwn(reply, 'result'), `${method}: ${JSON.stringify(reply.error)}`);
    return reply.result;
  }
  const nonce = owner => rpc('eth_getTransactionCount', owner, 'latest').then(value => Number(value));
  const balance = owner => rpc('eth_getBalance', owner, 'latest').then(BigInt);
  const steps = [], checkpoints = {};

  async function transaction(role, input, expectedStatus) {
    const owner = addresses[role];
    const number = await nonce(owner);
    const before = await balance(owner);
    let raw = null;
    let txid;
    if (mode === 'signed') {
      raw = await keys[role].signTransaction({...input, nonce: number, value: 0n, type: 2,
        chainId: 31337n, gasLimit: 2100000n, maxFeePerGas: 2n, maxPriorityFeePerGas: 1n});
      const signed = Transaction.from(raw);
      assert.equal(signed.from.toLowerCase(), owner);
      txid = await rpc('eth_sendRawTransaction', raw);
      assert.equal(txid, signed.hash);
    } else {
      txid = await rpc('eth_sendTransaction', {...input, from: owner, value: '0x0', gas: '0x200b20', gasPrice: '0x2'});
    }
    let receipt;
    for (let retry = 0; retry < 60 && !receipt; retry++) {
      receipt = await rpc('eth_getTransactionReceipt', txid);
      if (!receipt) await wait(40);
    }
    assert.ok(receipt, 'Ethereum transaction was not mined');
    assert.equal(Number(receipt.status), expectedStatus);
    assert.equal(await nonce(owner), number + 1);
    assert.equal(before - await balance(owner), BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice));
    const recorded = await rpc('eth_getTransactionByHash', txid);
    assert.equal(recorded.input, input.data);
    assert.equal(recorded.from.toLowerCase(), owner);
    return {receipt, raw, recorded, nonce: number};
  }

  function referenceAddress(value) {
    const role = Object.keys(native.addresses).find(name => prefixed(native.addresses[name]) === value.toLowerCase());
    assert.ok(role, 'the native calldata names an unexpected role');
    return addresses[role];
  }

  function observationalCall(nativeData, target) {
    const targetInterface = interfaces[target];
    const decoded = targetInterface.parseTransaction({data: prefixed(nativeData)});
    assert.ok(decoded);
    const args = Array.from(decoded.args, (value, index) => {
      switch (decoded.fragment.inputs[index].type) {
        case 'address': return referenceAddress(value);
        case 'address[]': return value.map(referenceAddress);
        default: return value;
      }
    });
    return {data:targetInterface.encodeFunctionData(decoded.fragment, args), method:decoded.fragment};
  }

  async function reads(expectations) {
    const results = {};
    for (const [name, expected] of Object.entries(expectations)) {
      const target = expected.contract;
      const targetInterface = interfaces[target];
      const request = observationalCall(expected.data, target);
      if (mode === 'aliases') assert.equal(request.data, prefixed(expected.data));
      const raw = await rpc('eth_call', {from:addresses.alice, to:addresses[target], data:request.data}, 'latest');
      const decoded = targetInterface.decodeFunctionResult(request.method, raw);
      const mapped = targetInterface.encodeFunctionResult(request.method, mapToNative(request.method.outputs, decoded));
      assert.equal(mapped, prefixed(expected.raw), name);
      if (mode === 'aliases') assert.equal(raw, prefixed(expected.raw), name);
      results[name] = {target, raw, normalized:mapped, value:expected.value};
    }
    return results;
  }

  try {
    let ready = false;
    for (let attempt = 0; attempt < 60 && !ready; attempt++) {
      try { ready = await rpc('eth_chainId') === '0x7a69'; }
      catch (error) { if (child.exitCode !== null) throw error; }
      if (!ready) await wait(50);
    }
    assert.ok(ready, 'loopback Anvil unavailable');
    for (const role of roles) {
      const address = addresses[role];
      await rpc('anvil_setBalance', address, '0x3b9aca00');
      if (native.starting_nonces[role]) await rpc('anvil_setNonce', address, '0x' + native.starting_nonces[role].toString(16));
      if (mode === 'aliases') await rpc('anvil_impersonateAccount', address);
    }
    for (const [index, spec] of plan.steps.entries()) {
      const [label, role, target, method, args, status] = spec;
      const reference = native.steps[index];
      assert.equal(reference.label, label);
      const deploy = method === 'deploy';
      const normalizedParams = args.map(arg => typeof arg === 'string' && Object.hasOwn(addresses, arg) ? addresses[arg] : arg);
      const targetInterface = interfaces[target];
      const input = deploy ? {data: prefixed(compiled[target].creation)} :
        {to:addresses[target], data:targetInterface.encodeFunctionData(method, normalizedParams)};
      if (deploy || mode === 'aliases') assert.equal(input.data, prefixed(reference.data));
      if (!deploy) {
        const parsed = targetInterface.parseTransaction(input);
        assert.equal(targetInterface.encodeFunctionData(parsed.fragment, mapToNative(parsed.fragment.inputs, parsed.args)), prefixed(reference.data));
      }
      let revert = null;
      if (status === 0) {
        const simulation = await request('eth_call', [{...input, from:addresses[role]}, 'latest']);
        assert.ok(simulation.error, `expected ordinary call rejection: ${label}`);
        assert.equal(simulation.error.data, prefixed(reference.output), label);
        revert = simulation.error;
      }
      const result = await transaction(role, input, status);
      assert.equal(result.nonce, reference.nonce);
      if (deploy) {
        addresses[target] = result.receipt.contractAddress.toLowerCase();
        if (mode === 'aliases') assert.equal(addresses[target], prefixed(native.addresses[target]));
        assert.equal(await rpc('eth_getCode', addresses[target], 'latest'), prefixed(compiled[target].runtime));
      }
      assert.deepEqual(result.receipt.logs.map(normalizeLog), reference.logs, label);
      if (mode === 'aliases') assert.deepEqual(result.receipt.logs.map(log => ({address:log.address.slice(2),
        topics:log.topics.map(topic => topic.slice(2)), data:log.data.slice(2)})), reference.logs, label);
      steps.push({label, status, exposed_nonce:result.nonce, receipt:result.receipt, transaction:result.recorded,
        raw_signed_transaction:result.raw, prestate_revert:revert, gas_delta_vs_native:Number(BigInt(result.receipt.gasUsed)) - reference.gas});
      if (Object.hasOwn(native.checkpoints, label)) checkpoints[label] = await reads(native.checkpoints[label]);
    }
    const final = await reads(native.final);
    const report = {status:'PASS', scope:mode === 'signed' ? 'ordinary secp256k1 EIP-1559 transactions' :
      'same projected aliases in an isolated state-matched differential', mode, reference:execFileSync(anvil, ['--version'], {encoding:'utf8'}).trim(),
      anvil_sha256:ANVIL_SHA256, registration_sha256:native.registration_sha256, sdk:version,
      external_backing:false, addresses, steps, checkpoints, final};
    fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n', {flag:'wx'});
    console.log(JSON.stringify({status:'PASS', mode, transactions:steps.length, terminal_reads:Object.keys(final).length}));
  } finally {
    if (child.exitCode === null) child.kill();
    await stopped;
    if (errors.length) console.error(errors.join(''));
  }
}

main().catch(error => {console.error(error); process.exitCode = 1;});
