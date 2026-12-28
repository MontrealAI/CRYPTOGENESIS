// Native Node 24 WebSocket. Never send a signing request to the event channel.
const assert = require('node:assert/strict');
const {once} = require('node:events');
async function observe(url, address, topic) {
  const ws = new WebSocket(url);
  const messages = [], requests = new Map();
  let serial = 0;
  ws.onmessage = ({data}) => {
    const msg = JSON.parse(data);
    if (msg.method === 'eth_subscription') messages.push(msg.params);
    else requests.get(msg.id)(msg);
  };
  const request = (method,params) => new Promise((resolve,reject)=>{
    const id = ++serial;
    const timer = setTimeout(()=>reject(Error('Subscription timeout')),10000);
    requests.set(id, response=>{clearTimeout(timer);requests.delete(id);resolve(response);});
    ws.send(JSON.stringify({jsonrpc:'2.0',method,params,id}));
  });
  await once(ws,'open');
  const heads = (await request('eth_subscribe',['newHeads'])).result;
  const logs = (await request('eth_subscribe',['logs',{address,topics:[topic]}])).result;
  assert.ok(heads && logs && logs!==heads);
  assert.equal((await request('eth_sendRawTransaction',['0x01'])).error.code,-32601);
  return async records => {
    try {
      for(let i=0;i<100 && messages.length<records.length+1;i++)
        await new Promise(resolve=>setTimeout(resolve,50));
      for(const key of [heads,logs]) {
        assert.equal((await request('eth_unsubscribe',[key])).result,true);
        assert.equal((await request('eth_unsubscribe',[key])).result,false);
      }
      const hashes = messages.filter(x=>x.subscription===heads).map(x=>x.result.hash);
      const events = messages.filter(x=>x.subscription===logs).map(x=>x.result.transactionHash);
      assert.deepEqual(hashes,records.map(r=>r.blockHash));
      assert.deepEqual(events,[records[2].hash]);
      return {hashes,events};
    } finally {ws.close();}
  };
}
module.exports = {observe};
