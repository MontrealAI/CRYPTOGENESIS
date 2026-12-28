const assert = require('node:assert/strict');
const {network} = require('hardhat');
const {Interface} = require('./toolchain/node_modules/ethers');
const {addresses, head} = require('./native/report.json');
const abi = new Interface(require('./compiled.json').compiled.TestCollection.abi);

async function main() {
  const rpc = network.provider;
  assert.equal(network.name, 'checkpoint');
  assert.deepEqual((await rpc.send('sovereign_getCheckpoint', [])).native, head);
  const message = {from:'0x'+addresses.alice, to:'0x'+addresses.nft, data:abi.encodeFunctionData('ownerOf',[7])};
  const data = await rpc.send('eth_call',[message,'latest']);
  assert.equal(abi.decodeFunctionResult('ownerOf',data)[0].toLowerCase(), '0x'+addresses.bob);
  console.error('Hardhat checkpoint and ERC-721 owner verified');
}
main().catch(error=>{ console.error(error); process.exitCode=1; });
