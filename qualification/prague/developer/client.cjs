const assert = require('node:assert/strict');
const fs = require('node:fs');
const {ContractFactory, Interface, JsonRpcProvider, getCreateAddress} = require('ethers');
const {createPublicClient, http} = require('viem');
const {nativeRunner} = require('./native-runner.cjs');
const {Web3} = require('web3');
const hre = require('hardhat');

const owner = process.env.TEST_FROM;
const endpoint = process.env.TEST_RPC;
const gas = '0x1e8480';
const read = path => JSON.parse(fs.readFileSync(path));
const variance = read('../variance-vyper.json');
const journal = read('./out/Journal.sol/Journal.json');
const token = read('./artifacts/@openzeppelin/contracts/token/ERC20/presets/ERC20PresetFixedSupply.sol/ERC20PresetFixedSupply.json');
const tokenABI = new Interface(token.abi);
const vyperABI = new Interface(variance.abi);
const journalABI = new Interface(journal.abi);
const recipient = process.env.TEST_TO;
const args = ['Qualification TEST','QTEST',1000n,owner];
const encode = (abi,name,values) => abi.encodeFunctionData(name,values);
const raw = hex => hex.slice(2);

async function main() {
  const deploy = await new ContractFactory(token.abi,token.bytecode).getDeployTransaction(...args);
  const vy = await new ContractFactory(variance.abi,'0x'+variance.create).getDeployTransaction();
  if (process.argv.includes('--plan')) {
    console.log(JSON.stringify({
      deploy:[raw(journal.bytecode.object),raw(deploy.data),raw(vy.data)],
      calls:{
        [raw(journal.deployedBytecode.object)]:[raw(encode(journalABI,'record',[17])),raw(encode(journalABI,'record',[23]))],
        [raw(token.deployedBytecode)]:[raw(encode(tokenABI,'transfer',[recipient,125]))],
        [variance.runtime]:[raw(encode(vyperABI,'record',[7,13,9]))]
      }
    }));
    return;
  }
  assert.equal(hre.network.name,'native');
  const rpc = new JsonRpcProvider(endpoint, undefined, {batchMaxCount:1,cacheTimeout:-1});
  const viem = createPublicClient({transport:http(endpoint,{retryCount:0,timeout:90000})});
  const web = new Web3(endpoint);
  const results = [];
  try {
    const native = await rpc.send('sovereign_getCheckpoint',[]);
    assert.equal(native.native.chain_id, process.env.TEST_CHAIN);
    const send = (method,params) => hre.network.provider.send(method,params);
    assert.equal((await send('sovereign_getCheckpoint',[])).native.chain_id,native.native.chain_id);
    const check = async (client, hash, nonce, code) => {
      const receipt = await rpc.getTransactionReceipt(hash);
      assert.equal(receipt.status,1);
      const proof = await rpc.send('sovereign_getNativeReceipt',[hash]);
      const tx = await rpc.send('eth_getTransactionByHash',[hash]);
      assert.equal(proof.nativeChainId,native.native.chain_id);
      assert.equal(tx.hash,hash);
      assert.equal(BigInt(tx.nonce),BigInt(nonce));
      assert.equal(receipt.gasUsed,BigInt(proof.receipt.evm.gas_used));
      if(code) {
        assert.equal(receipt.contractAddress,getCreateAddress({from:owner,nonce}));
        assert.equal(await send('eth_getCode',[receipt.contractAddress,'latest']),code);
      }
      results.push({client,hash,contract:receipt.contractAddress,height:receipt.blockNumber,logs:receipt.logs.length});
      console.error(client,hash);
      return receipt;
    };
    await check('forge',process.env.FORGE_TX,0,journal.deployedBytecode.object);
    await check('cast',process.env.CAST_TX,1);
    const journalAddress = results[0].contract;
    const readValue = {from:owner,to:journalAddress,data:encode(journalABI,'value',[])};
    assert.equal(BigInt(await rpc.call(readValue)),17n);
    assert.equal(BigInt(await send('eth_call',[readValue,'0x'+results[0].height.toString(16)])),0n);
    const art = await hre.artifacts.readArtifact('ERC20PresetFixedSupply');
    assert.equal(art.bytecode,token.bytecode);
    const creation = {from:owner,data:deploy.data,gas,gasPrice:'0x0',nonce:'0x2'};
    const quote = await send('sovereign_quote',[creation]);
    assert.equal(quote.body.nonce,2);
    await assert.rejects(send('sovereign_sendReviewed',[creation,{head:quote.head,
      body:{...quote.body,valid_until:quote.body.valid_until+1}}]));
    const estimate = BigInt(await send('eth_estimateGas',[creation]));
    assert.ok(estimate >= BigInt(quote.simulatedGas) && estimate <= BigInt(gas));
    const blocks = await rpc.send('eth_newBlockFilter',[]);
    const filter = await rpc.send('eth_newFilter',[{topics:[tokenABI.getEvent('Transfer').topicHash]}]);
    const hash = await send('eth_sendTransaction',[creation]);
    const tokenAddress = (await check('hardhat',hash,2,token.deployedBytecode)).contractAddress;
    assert.equal(await send('eth_sendTransaction',[creation]),hash);
    await assert.rejects(send('eth_sendTransaction',[{...creation,value:'0x1'}]));
    const transfer = {from:owner,to:tokenAddress,data:encode(tokenABI,'transfer',[recipient,125]),gas,nonce:'0x3'};
    const moved = await viem.request({method:'eth_sendTransaction',params:[transfer]});
    await check('viem',moved,3);
    assert.equal((await viem.getTransactionReceipt({hash:moved})).status,'success');
    assert.equal(await viem.readContract({address:tokenAddress,abi:token.abi,functionName:'balanceOf',args:[recipient],account:owner}),125n);
    assert.equal((await rpc.send('eth_getFilterChanges',[filter])).length,2);
    assert.deepEqual(await rpc.send('eth_getFilterChanges',[filter]),[]);
    assert.equal(await rpc.send('eth_uninstallFilter',[filter]),true);
    const runner = nativeRunner({provider:rpc, chain:process.env.TEST_CHAIN, account:owner,
      actor:'sponsor-0',feeCap:2100000,runtime:process.env.TEST_RUNTIME,
      // This disposable wallet has precisely one pre-approved Vyper creation.
      approve:async ({body}) => body.nonce===4 && body.payload.input.data===raw(vy.data)});
    const factory = new ContractFactory(variance.abi,'0x'+variance.create,runner);
    const deployed = await factory.deploy();
    const pending = deployed.deploymentTransaction();
    assert.equal(pending.signature,null);
    const finalized = await pending.wait(1,90000);
    const vhash = finalized.hash;
    assert.equal(await deployed.getAddress(),finalized.contractAddress);
    const contract = (await check('ethers',vhash,4,'0x'+variance.runtime)).contractAddress;
    const update = {from:owner,to:contract,data:encode(vyperABI,'record',[7,13,9]),gas,nonce:'0x5'};
    const whash = await web.requestManager.send({method:'eth_sendTransaction',params:[update]});
    await check('web3',whash,5);
    assert.equal((await web.eth.getTransactionReceipt(whash)).status,1n);
    assert.equal(BigInt(await web.eth.call({from:owner,to:contract,data:encode(vyperABI,'variance',[])})),54n);
    const last = await rpc.send('eth_getBlockByNumber',['latest',true]);
    assert.equal(last.transactions[0].hash,whash);
    const block = await rpc.send('eth_getBlockByHash',[last.hash,false]);
    assert.deepEqual(block.transactions,[whash]);
    assert.equal(await rpc.send('eth_getBlockTransactionCountByHash',[last.hash]),'0x1');
    assert.equal(await rpc.send('eth_getBlockTransactionCountByNumber',[last.number]),'0x1');
    assert.equal((await rpc.send('eth_getTransactionByBlockHashAndIndex',[last.hash,'0x0'])).hash,whash);
    assert.equal(await rpc.send('eth_getTransactionByBlockNumberAndIndex',[last.number,'0x1']),null);
    assert.equal((await rpc.send('eth_getBlockReceipts',[last.number]))[0].transactionHash,whash);
    const hashes = await rpc.send('eth_getFilterChanges',[blocks]);
    assert.equal(hashes.length,4);
    assert.equal(hashes.at(-1),last.hash);
    assert.deepEqual(await rpc.send('eth_getFilterChanges',[blocks]),[]);
    assert.equal(await rpc.send('eth_uninstallFilter',[blocks]),true);
    const lookup = {from:owner,to:tokenAddress,data:encode(tokenABI,'balanceOf',[recipient])};
    assert.equal(BigInt(await rpc.send('eth_call',[lookup,{blockHash:hashes[0],requireCanonical:true}])),0n);
    assert.equal(BigInt(await rpc.send('eth_call',[lookup,{blockHash:hashes[1]}])),125n);
    await assert.rejects(rpc.send('eth_call',[lookup,{blockHash:hashes[1],blockNumber:last.number}]));
    const logs = await rpc.getLogs({address:tokenAddress,fromBlock:results[0].height-1,toBlock:'latest'});
    assert.equal(logs.length,2);
    assert.equal(tokenABI.parseLog(logs[1]).args.value,125n);
    console.log(JSON.stringify(results,null,2));
  } finally {
    rpc.destroy();
  }
}
main().catch(e=>{console.error(e); process.exitCode=1;});
