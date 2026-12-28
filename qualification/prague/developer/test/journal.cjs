const assert = require('node:assert/strict');
const {Interface} = require('ethers');
const {artifacts,network} = require('hardhat');
describe('Native certified Journal', function () {
  this.timeout(90000);
  it('matches the Forge deployment and reads the Cast write', async function () {
    assert.equal(network.name,'native');
    const request = (method,params=[]) => network.provider.send(method,params);
    const checkpoint = await request('sovereign_getCheckpoint');
    assert.equal(checkpoint.native.chain_id,process.env.TEST_CHAIN);
    const deployed = await request('eth_getTransactionReceipt',[process.env.FORGE_TX]);
    const code = await request('eth_getCode',[deployed.contractAddress,'latest']);
    assert.equal(code,require('../out/Journal.sol/Journal.json').deployedBytecode.object);
    const abi = new Interface((await artifacts.readArtifact('Journal')).abi);
    const data = abi.encodeFunctionData('value',[]);
    const v = await request('eth_call',[{from:process.env.TEST_FROM,to:deployed.contractAddress,data},'latest']);
    assert.equal(abi.decodeFunctionResult('value',v)[0],17n);
  });
});
