const assert = require('node:assert/strict');
const test = require('node:test');
const {localProvider} = require('./adapter.cjs');
const account='0x'+'12'.repeat(20);
const chain='ab'.repeat(48)+':'+'cd'.repeat(48);
const tx={from:account,data:'0x01',nonce:'0x0',gas:'0x100'};
function fixture(change, approve=async()=>true, selected=chain) {
  const seen=[];
  const provider={async send(method) {
    seen.push(method);
    if(method==='sovereign_getCheckpoint') return {native:{chain_id:selected}};
    if(method==='sovereign_quote') {
      const q={head:{chain_id:chain,height:3},body:{chain_id:chain,valid_until:4,actor:'alice',
        kind:'compute',nonce:0,payload:{action:'evm_create',fee:2,input:{runtime:'TEST',gas:256,data:'01',value:0}}}};
      change(q);
      return q;
    }
    assert.fail('No submission expected');
  }};
  const client=localProvider({provider,chain,account,actor:'alice',runtime:'TEST',feeCap:2,approve});
  return {client,seen};
}
const write=(c,t=tx)=>c.request({method:'eth_sendTransaction',params:[t]});
test('denied RPC methods never reach the local wallet',async()=>{
  const {client,seen}=fixture();
  for(const method of ['eth_sign','eth_sendRawTransaction','sovereign_sendReviewed','wallet_switchEthereumChain'])
    await assert.rejects(client.request({method}),{code:4200});
  assert.deepEqual(seen,[]);
});
test('full chain check even for identical 64-bit projection',async()=>{
  await assert.rejects(write(fixture(null,undefined,chain.slice(0,-1)+'0').client),{code:4901});
});
test('unsupported fields, nonzero fees, mismatched input, wrong owner or network',async()=>{
  const {client,seen}=fixture();
  for(const edit of [{accessList:[]},{maxFeePerGas:'0x0'},{gasPrice:'0x1'},{type:'0x2'},{nonce:0},
    {value:'0x1'},{gas:'0x01'},{input:'0x02'},{chainId:'0x1'},{from:'0x'+'34'.repeat(20)}])
    await assert.rejects(write(client,{...tx,...edit}));
  assert.ok(seen.every(x=>x==='sovereign_getCheckpoint'));
});
for(const [label,change] of Object.entries({
  fee:q=>q.body.payload.fee++, expiry:q=>q.body.valid_until++, runtime:q=>q.body.payload.input.runtime='other',
  data:q=>q.body.payload.input.data='00', nonce:q=>q.body.nonce++, network:q=>q.body.chain_id+='0',
  actor:q=>q.body.actor='bob', gas:q=>q.body.payload.input.gas++
})) test('changed quote '+label,async()=>{
  const {client,seen}=fixture(change,async()=>assert.fail('review reached'));
  await assert.rejects(write(client),/wallet quote differs/);
  assert.deepEqual(seen,['sovereign_getCheckpoint','sovereign_quote']);
});
test('declined approval and overlapping review',async()=>{
  let client;
  const state=fixture(()=>{},async()=>{
    await assert.rejects(write(client),/pending native review/);
    return false;
  });
  client=state.client;
  await assert.rejects(write(client),/approval declined/);
  assert.ok(!state.seen.includes('sovereign_sendReviewed'));
});
