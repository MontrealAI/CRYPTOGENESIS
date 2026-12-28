// Read-only wallet view over locally replayed, independently pinned native seals.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {Contract, JsonRpcProvider, formatUnits} = require('./toolchain/node_modules/ethers');
const read = name => JSON.parse(fs.readFileSync(name));
const report = read('native/report.json');
const pin = read(process.argv[2]);
const endpoint = process.argv[3];
assert.match(endpoint, /^http:\/\/127\.0\.0\.1:\d+\/$/);
const rpc = new JsonRpcProvider(endpoint);
const address = role => '0x' + report.addresses[role];

async function inspect() {
  assert.deepEqual(report.head, pin);
  assert.deepEqual((await rpc.send('sovereign_getCheckpoint', [])).native, pin);
  const logs = await rpc.send('eth_getLogs', [{fromBlock:'0x1', toBlock:'latest'}]);
  const projected = [];
  for (const step of report.steps) {
    const id = '0x' + step.id;
    const proof = await rpc.send('sovereign_getNativeReceipt', [id]);
    assert.equal(proof.nativeChainId, pin.chain_id);
    assert.equal(proof.nativeBlockId, step.block);
    assert.equal(proof.nativeTransactionId, id);
    assert.equal(proof.receipt.height, step.height);
    assert.equal(proof.receipt.fee, step.fee);
    assert.equal(proof.receipt.evm.gas_used, step.gas);
    assert.equal(Number(proof.receipt.evm.outcome === 'success'), step.status);
    assert.deepEqual(proof.receipt.evm.logs, step.logs);
    for (const event of step.logs) projected.push([id, '0x'+event.address, event.topics.map(t=>'0x'+t), '0x'+event.data]);
  }
  assert.deepEqual(logs.map(l=>[l.transactionHash,l.address,l.topics,l.data]), projected);
  const compiled = read('compiled.json').compiled;
  const units = new Contract(address('units'), compiled.TestUnits.abi, rpc);
  const nft = new Contract(address('nft'), compiled.TestCollection.abi, rpc);
  const from = address('alice'), account = address('bob');
  const decimals = await units.decimals({from});
  const balance = await units.balanceOf(account,{from});
  const total = await units.totalSupply({from});
  assert.equal(total, balance + await units.balanceOf(from,{from}));
  assert.equal(total, 975n);
  assert.equal(balance, 125n);
  assert.equal((await nft.ownerOf(7,{from})).toLowerCase(), account);
  const uri = await nft.tokenURI(7,{from});
  assert.equal(uri, 'https://example.invalid/test/7');
  const symbol = await units.symbol({from});
  assert.equal(symbol, 'VTEST');
  assert.equal(decimals, 18n);
  if (process.env.CAST) {
    const result = execFileSync(process.env.CAST, ['call', address('nft'), 'ownerOf(uint256)(address)',
      '7','--from',from,'--rpc-url',endpoint], {encoding:'utf8', timeout:15000});
    assert.equal(result.trim().toLowerCase(), account);
  }
  console.log(JSON.stringify({scope:'DISPOSABLE TEST', pin, account, units:address('units'),
    balance:formatUnits(balance,decimals), symbol, collection:address('nft'), tokenId:7, uri,
    receipts:report.steps.length, logs:logs.length, cast:Boolean(process.env.CAST)}, null, 2));
}
inspect().catch(error=>{ console.error(error); process.exitCode=1; }).finally(()=>rpc.destroy());
