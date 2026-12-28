// Independent Prague differential. Runs only against a new child Anvil with no funded keys.
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const {Interface} = require('ethers');
const replay = JSON.parse(fs.readFileSync(process.argv[2]));
const sleep = ms => new Promise(r=>setTimeout(r,ms));

async function main() {
  const socket = net.createServer();
  socket.listen(0,'127.0.0.1');
  await once(socket,'listening');
  const {port} = socket.address();
  await new Promise(resolve=>socket.close(resolve));
  const portability = replay.scope === 'disposable OZ portability';
  // The forwarder's immutable EIP-712 domain includes the projected chain ID.
  const markets = replay.scope === 'market components';
  const chainId = portability || markets ? BigInt('0x'+replay.pin.chain_id.slice(0,16)) : 31337n;
  const anvil = spawn('anvil',['--chain-id',String(chainId),'--silent','--host','127.0.0.1','--port',String(port),'--accounts','0','--hardfork','prague','--block-base-fee-per-gas','1']);
  let id=0;
  async function rpc(method,...params) {
    const reply = await fetch('http://127.0.0.1:'+port,{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({jsonrpc:'2.0',method,params,id:++id}),signal:AbortSignal.timeout(15000)});
    const body = await reply.json();
    assert.equal(body.id,id);
    assert.ok(!body.error,JSON.stringify(body.error));
    return body.result;
  }
  try {
    for(let i=0;i<80;i++) {
      if(anvil.exitCode!==null) throw Error('reference client stopped');
      try {if(await rpc('eth_chainId')==='0x'+chainId.toString(16)) break;} catch {}
      await sleep(50);
    }
    assert.match(await rpc('web3_clientVersion'),/anvil/i);
    const sender = replay.records[0].transaction.from;
    for(const actor of new Set(replay.records.map(entry=>entry.transaction.from))) {
      await rpc('anvil_setBalance',actor,'0x3b9aca00');
      await rpc('anvil_impersonateAccount',actor);
    }
    const cases=[];
    const events = logs => logs.map(({address,topics,data})=>({address,topics,data}));
    for (const {contract,transaction,receipt,runtime} of replay.records) {
      const {from,to,input,nonce,value} = transaction;
      const hash = await rpc('eth_sendTransaction',{from,...(to?{to}:{}),data:input,nonce,value,gas:'0x230000',gasPrice:'0x2'});
      let result;
      for(let n=0;n<100 && !result;n++){
        result=await rpc('eth_getTransactionReceipt',hash);
        if(!result) await sleep(40);
      }
      assert.ok(result,'Anvil did not mine '+hash);
      assert.equal(result.status,receipt.status);
      assert.equal(result.contractAddress,receipt.contractAddress);
      assert.deepEqual(events(result.logs),events(receipt.logs));
      assert.equal(await rpc('eth_getCode','0x'+contract,'latest'),'0x'+runtime);
      cases.push({hash,native:transaction.hash,executionGas:Number(BigInt(receipt.gasUsed)),
        ethereumTotalGas:Number(BigInt(result.gasUsed)),nativeFee:Number(BigInt(receipt.nativeFee)),logs:result.logs.length});
    }
    async function read(i,signature,values,expected) {
      const abi = new Interface(['function '+signature+' view returns (uint256)']);
      const data = abi.encodeFunctionData(signature.split('(')[0],values);
      const value = await rpc('eth_call',{from:sender,to:'0x'+replay.records[i].contract,data},'latest');
      assert.equal(BigInt(value),expected);
    }
    if (markets) {
      await read(0,'allowance(address,address)',[sender,replay.recipient],73n);
      assert.deepEqual(replay.reads.rates.map(r=>r.debt),[0,80,90,100]);
      for (const {data,result} of replay.reads.rates) {
        assert.equal(await rpc('eth_call',{from:sender,to:'0x'+replay.records[2].contract,data},'latest'),result);
      }
    } else if (portability) {
      await read(0,'balanceOf(address)',[sender],875n);
      await read(0,'balanceOf(address)',[replay.recipient],125n);
      await read(0,'allowance(address,address)',[sender,replay.recipient],0n);
      await read(1,'allowance(address,address)',[sender,replay.recipient],47n);
      await read(4,'depositsOf(address)',[replay.recipient],0n);
      await read(7,'implementation()',[],BigInt('0x'+replay.records[1].contract));
    } else if (replay.scope === 'disposable Gnosis contract account') {
      const position = address => replay.records.findIndex(entry=>'0x'+entry.contract===address);
      await read(position(replay.target),'value()',[],23n);
      await read(position(replay.account),'getConfirmationCount(uint256)',[0],2n);
    } else {
      assert.equal(replay.scope,'disposable native replay');
      await read(0,'value()',[],23n);
      await read(2,'balanceOf(address)',[sender],875n);
      await read(2,'balanceOf(address)',[replay.recipient],125n);
      await read(2,'totalSupply()',[],1000n);
      await read(4,'variance()',[],54n);
    }
    console.log(JSON.stringify({reference:await rpc('web3_clientVersion'),cases},null,2));
  } finally { anvil.kill(); }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
