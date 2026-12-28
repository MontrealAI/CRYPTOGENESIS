// Disposable TEST only. Compile with Hardhat before running this client.
const assert = require('node:assert/strict');
const {Interface, JsonRpcProvider, getCreateAddress, getAddress, concat, id, keccak256} = require('ethers');
const {nativeRunner} = require('./native-runner.cjs');
const {TEST_RPC, TEST_FROM:from, TEST_TO:other, TEST_CHAIN:chain, TEST_RUNTIME:runtime} = process.env;
const steps = [], calls = {}, deploy = [];
function create(path, args=[]) {
  const name = path.split('/').pop();
  const art = require('./artifacts/@openzeppelin/contracts/'+path+'.sol/'+name+'.json');
  const abi = new Interface(art.abi);
  const address = getCreateAddress({from,nonce:steps.length});
  const data = concat([art.bytecode,abi.encodeDeploy(args)]);
  steps.push({name,data,address,code:art.deployedBytecode});
  deploy.push(data.slice(2));
  return {address,abi,code:art.deployedBytecode};
}
function invoke(target, name, args, event) {
  const data = target.abi.encodeFunctionData(name,args);
  steps.push({name,data,to:target.address,event:target.abi.getEvent(event).topicHash});
  (calls[target.code.slice(2)] ??= []).push(data.slice(2));
}
const token = create('token/ERC20/presets/ERC20PresetFixedSupply',['Test only','LAB',1000n,from]);
const proxy = create('proxy/ERC1967/ERC1967Proxy',[token.address,'0x']);
invoke({...proxy,abi:token.abi},'approve',[other,47n],'Approval');
invoke(token,'transfer',[other,125n],'Transfer');
const escrow = create('utils/escrow/Escrow');
invoke(escrow,'deposit',[other],'Deposited');
invoke(escrow,'withdraw',[other],'Withdrawn');
const beacon = create('proxy/beacon/UpgradeableBeacon',[token.address]);
invoke(beacon,'upgradeTo',[proxy.address],'Upgraded');
const forwarder = create('metatx/MinimalForwarder');
if (process.argv.includes('--plan')) {
  console.log(JSON.stringify({deploy,calls,steps}));
  return;
}
async function batch(rows) {
  const body = rows.map(([method,params=[]],i)=>({jsonrpc:'2.0',id:i+1,method,params}));
  const r = await fetch(TEST_RPC,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
  assert.equal(r.status,200);
  const results = await r.json();
  if (!Array.isArray(results)) return results;
  assert.equal(results.length,rows.length);
  return body.map(q=>results.find(a=>a.id===q.id));
}
async function main() {
  const provider = new JsonRpcProvider(TEST_RPC,undefined,{batchMaxCount:1,cacheTimeout:-1});
  const cold = process.argv.includes('--replay');
  const records = cold ? JSON.parse(require('node:fs').readFileSync(0)) : [];
  try {
    const runner = nativeRunner({provider,chain,account:from,actor:'sponsor-0',runtime,feeCap:2100000,
      approve:async ({body}) => {
        const s = steps[records.length];
        const input = body.payload.input;
        return body.nonce===records.length && input.data===s.data.slice(2) &&
          input.to===s.to?.slice(2).toLowerCase() && input.gas===2000000;
      }});
    const start = cold ? 2 : Number(BigInt(await provider.send('eth_blockNumber',[])));
    const finish = cold ? null : await require('./stream.cjs').observe(process.env.TEST_STREAM,
      proxy.address,token.abi.getEvent('Approval').topicHash);
    if (!cold) for(const s of steps) {
      console.error('TEST',s.name);
      const response = await runner.sendTransaction({data:s.data,to:s.to});
      const receipt = await response.wait(1,90000);
      assert.equal(receipt.status,1);
      assert.equal(receipt.blockNumber,start+records.length+1);
      if(s.address) {
        assert.equal(receipt.contractAddress,s.address);
        // MinimalForwarder has constructor-bound EIP-712 immutables.
        if(s.address!==forwarder.address)
          assert.equal(await provider.getCode(s.address),s.code);
      } else {
        assert.ok(receipt.logs.some(l=>l.address===s.to && l.topics[0]===s.event));
      }
      records.push({name:s.name,hash:response.hash,height:receipt.blockNumber,blockHash:receipt.blockHash,
        gas:receipt.gasUsed.toString(),inputHash:keccak256(s.data)});
    }
    const stream = finish ? await finish(records) : null;
    const call = (target,abi,name,args=[],tag='latest') =>
      ['eth_call',[{from,to:target.address,data:abi.encodeFunctionData(name,args)},tag]];
    const allowance = (target,tag)=>call(target,token.abi,'allowance',[from,other],tag);
    const before = {blockHash:records[1].blockHash,requireCanonical:true};
    const pair = await batch([allowance(proxy,before),allowance(proxy),['eth_getBlockReceipts',[records[2].blockHash]],
      ['eth_getTransactionByBlockNumberAndIndex',['0x'+records[2].height.toString(16),'0x0']],
      ['eth_getLogs',[{blockHash:records[2].blockHash,address:proxy.address}]]]);
    assert.equal(BigInt(pair[0].result),0n);
    assert.equal(BigInt(pair[1].result),47n);
    assert.equal(pair[2].result[0].transactionHash,records[2].hash);
    assert.equal(pair[3].result.hash,records[2].hash);
    assert.equal(pair[4].result[0].transactionHash,records[2].hash);
    const balances = await batch([allowance(token),call(token,token.abi,'balanceOf',[other])]);
    assert.equal(BigInt(balances[0].result),0n);
    assert.equal(BigInt(balances[1].result),125n);
    const registry = await batch([call(beacon,beacon.abi,'implementation',[],{blockNumber:'0x'+records[7].height.toString(16)}),
      call(beacon,beacon.abi,'implementation')]);
    assert.deepEqual(registry.map(r=>getAddress('0x'+r.result.slice(-40))),[token.address,proxy.address]);
    const invalid = call(forwarder,forwarder.abi,'verify',[[from,other,0,10000,0,'0x'],'0x']);
    const [bad,good] = await batch([invalid,call(escrow,escrow.abi,'depositsOf',[other])]);
    assert.equal(bad.error.code,3);
    assert.equal(bad.error.data,id('Error(string)').slice(0,10)+new Interface(['error Error(string)'])
      .encodeErrorResult('Error',['ECDSA: invalid signature length']).slice(10));
    assert.equal(BigInt(good.result),0n);
    const [est] = await batch([['eth_estimateGas',[invalid[1][0]]]]);
    assert.deepEqual(est.error,bad.error);
    const restricted = await batch([['eth_sendTransaction'],['sovereign_sendReviewed'],['eth_sendRawTransaction',['0x01']],
      ['eth_newBlockFilter'],['eth_getFilterChanges',['0x1']],['eth_blockNumber']]);
    assert.ok(restricted.slice(0,5).every(x=>x.error.code===-32601));
    assert.equal(Number(restricted[5].result),start+steps.length);
    assert.equal((await batch([invalid,invalid,invalid])).error.code,-32005);
    const replacement = new JsonRpcProvider(TEST_RPC,undefined,{cacheTimeout:-1});
    try {
      const [code,tx] = await Promise.all([replacement.getCode(proxy.address),replacement.getTransactionReceipt(records[2].hash)]);
      assert.equal(code,proxy.code);
      assert.equal(tx.blockHash,records[2].blockHash);
    } finally {replacement.destroy();}
    console.log(JSON.stringify({records,stream,revert:bad.error,scope:cold?'cold native replay, new read-only server':'local TEST client reconnect, same server'}));
  } finally {provider.destroy();}
}
main().catch(e=>{console.error(e.message.split(' (')[0].slice(0,240),e.stack.split('\n').filter(x=>x.includes(' at ')).slice(0,3));process.exit(1);});
