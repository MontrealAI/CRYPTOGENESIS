const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
const {Interface} = require('ethers');
const http = require('node:http');
const fs = require('node:fs');
const abi = new Interface(require('./out/Journal.sol/Journal.json').abi);
const url = process.env.TEST_RPC;
assert.match(url,/^http:\/\/127\.0\.0\.1:\d+\/[A-Za-z0-9_-]+$/);
const session = {account:process.env.TEST_FROM,contract:process.env.TEST_JOURNAL,chain:process.env.TEST_CHAIN,
  data:abi.encodeFunctionData('record',[23]),getter:abi.encodeFunctionData('value',[])};
let id=0;
async function request({method,params}) {
  const body = JSON.stringify({jsonrpc:'2.0',id:++id,method,params});
  const headers = {'content-type':'application/json','content-length':String(Buffer.byteLength(body))};
  if(method==='eth_sendTransaction') {
    assert.deepEqual(params,[{from:session.account,to:session.contract,nonce:'0x6',data:session.data,gas:'0x1e8480'}]);
    // Drop the original HTTP connection after transmitting the complete request.
    await new Promise((resolve,reject)=>{
      const first=http.request(url,{method:'POST',headers});
      first.once('error',reject);
      first.end(body,()=>{first.destroy();resolve();});
    });
    // The local provider serializes calls. Require proof the lost request already finalized.
    const next = await request({method:'eth_getTransactionCount',params:[session.account,'latest']});
    assert.equal(next,'0x7');
  }
  const reply=await fetch(url,{method:'POST',headers,body,signal:AbortSignal.timeout(90000)});
  const value=await reply.json();
  assert.equal(value.id,JSON.parse(body).id);
  assert.ok(!value.error,JSON.stringify(value.error));
  return value.result;
}
async function main() {
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM,headless:true});
  try {
    const page=await browser.newPage({viewport:{width:390,height:844}});
    await page.route('**/*',route=>route.abort());
    await page.exposeFunction('requestNative',request);
    await page.evaluate(info=>{window.testSession=info;window.ethereum={request:window.requestNative};},session);
    await page.setContent(fs.readFileSync('journal.html','utf8'));
    await page.getByRole('button').click({timeout:30000});
    await page.waitForSelector('output[data-id]',{timeout:110000});
    const hash=await page.locator('output').getAttribute('data-id');
    const receipt=await request({method:'eth_getTransactionReceipt',params:[hash]});
    const height=Number(process.env.TEST_OPENING)+7;
    assert.equal(receipt.blockNumber,'0x'+height.toString(16));
    assert.equal(receipt.logs.length,1);
    assert.equal(abi.parseLog(receipt.logs[0]).args.current,23n);
    assert.equal(await request({method:'eth_getTransactionCount',params:[session.account,'latest']}),'0x7');
    console.log(JSON.stringify({client:'chromium',version:browser.version(),hash,height,contract:null,logs:1,lostReply:true}));
  } finally {await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
