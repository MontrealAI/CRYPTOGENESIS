// Upstream artifacts only. No pool, liquidity, price feed or financial asset.
const {Interface,concat,getCreateAddress,JsonRpcProvider}=require('ethers');
const assert=require('node:assert/strict');
const {localProvider}=require('../adapter.cjs');
const {createWalletClient,custom}=require('viem');
const {TEST_FROM:from,TEST_TO:other,TEST_RPC,TEST_CHAIN:chain,TEST_RUNTIME:runtime}=process.env;
const token=require('@uniswap/v2-core/build/UniswapV2ERC20.json');
const strategy=require('@aave/core-v3/artifacts/contracts/protocol/pool/DefaultReserveInterestRateStrategy.sol/DefaultReserveInterestRateStrategy.json');
const erc=new Interface(token.abi);
const aave=new Interface(strategy.abi);
const pct=10n**25n;
const address=getCreateAddress({from,nonce:0});
const rate=getCreateAddress({from,nonce:2});
const code='0x'+token.evm.deployedBytecode.object;
const steps=[
  {name:'UniswapV2ERC20',address,data:'0x'+token.bytecode,code},
  {name:'approve',to:address,data:erc.encodeFunctionData('approve',[other,73])},
  {name:'DefaultReserveInterestRateStrategy',address:rate,data:concat([strategy.bytecode,
    aave.encodeDeploy([from,...[80,1,4,60,5,60,1,2,20].map(x=>BigInt(x)*pct)])])}
];
if(process.argv.includes('--plan')) {
  console.log(JSON.stringify({steps,deploy:[steps[0].data.slice(2),steps[2].data.slice(2)],
    calls:{[code.slice(2)]:[steps[1].data.slice(2)]}}));
  return;
}
async function main(){
  const provider=new JsonRpcProvider(TEST_RPC,undefined,{batchMaxCount:1,cacheTimeout:-1});
  const cold = process.argv.includes('--replay');
  const records = cold ? JSON.parse(require('node:fs').readFileSync(0)) : [];
  const rates=[],limits=[];
  try {
    const wallet=localProvider({provider,chain,account:from,actor:'sponsor-0',runtime,feeCap:2100000,
      approve:async({body})=>{
        const step=steps[records.length];
        const input=body.payload.input;
        return body.nonce===records.length && input.data===step.data.slice(2) &&
          input.to===step.to?.slice(2).toLowerCase() && input.gas===2000000;
      }});
    const client=createWalletClient({transport:custom(wallet,{retryCount:0})});
    assert.equal(await client.request({method:'eth_chainId'}),'0x'+BigInt('0x'+chain.slice(0,16)).toString(16));
    if (!cold) for(const step of steps){
      console.error('TEST',step.name);
      const hash=await client.request({method:'eth_sendTransaction',params:[{
        from,...(step.to?{to:step.to}:{}),data:step.data,gas:'0x1e8480'}]});
      const receipt=await provider.getTransactionReceipt(hash);
      assert.equal(receipt.status,1);
      if(step.address) assert.equal(receipt.contractAddress,step.address);
      records.push({name:step.name,hash});
    }
    assert.equal(await provider.getCode(address),code);
    const allowance=await provider.call({from,to:address,data:erc.encodeFunctionData('allowance',[from,other])});
    assert.equal(BigInt(allowance),73n);
    for(const [debt,expected] of [[0,1],[80,5],[90,35],[100,65]]){
      const data=aave.encodeFunctionData('calculateInterestRates',[[0,100-debt,0,0,debt,0,0,address,other]]);
      const result=await provider.call({from,to:rate,data});
      const [liquidity,,variable]=aave.decodeFunctionResult('calculateInterestRates',result);
      assert.equal(variable,BigInt(expected)*pct);
      assert.equal(liquidity,variable*BigInt(debt)/100n);
      rates.push({debt,result,data});
    }
    for (const name of ['UniswapV2Factory','UniswapV2Pair']) {
      const art=require('@uniswap/v2-core/build/'+name+'.json');
      const data=concat(['0x'+art.bytecode,new Interface(art.abi).encodeDeploy(name.endsWith('Factory')?[from]:[])]);
      const bytes=art.evm.deployedBytecode.object.length/2;
      assert.ok(bytes*200>2000000);
      const reply=await fetch(TEST_RPC,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:1,
        method:'eth_estimateGas',params:[{from,data}]})});
      const {error}=await reply.json();
      assert.equal(error.code,3);
      limits.push({name,bytes,error});
    }
    console.log(JSON.stringify({records,rates,limits}));
  } finally {provider.destroy();}
}
main().catch(e=>{console.error(e.message.slice(0,180),e.stack.split('\n').filter(x=>x.includes(' at ')).slice(0,3));process.exitCode=1;});
