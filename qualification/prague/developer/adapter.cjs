// EIP-1193 request surface for ONE pinned, trusted, local TEST wallet.
// No key material, chain switching, background permissions or raw signatures.
const {getAddress,toQuantity} = require('ethers');
const {nativeRunner} = require('./native-runner.cjs');
const reads = new Set([
  'eth_blockNumber','eth_call','eth_getLogs','eth_getTransactionReceipt','eth_getTransactionByHash',
  'eth_getBlockByHash','eth_getBlockByNumber','eth_getBlockReceipts','eth_getBlockTransactionCountByHash',
  'eth_getBlockTransactionCountByNumber','eth_getTransactionByBlockHashAndIndex',
  'eth_getTransactionByBlockNumberAndIndex','eth_getTransactionCount','eth_getBalance','eth_getCode',
  'eth_getStorageAt','eth_estimateGas','eth_gasPrice','sovereign_getNativeReceipt','sovereign_getCheckpoint'
]);
const fields = new Set(['from','to','data','input','gas','value','nonce','chainId','gasPrice','type']);
function check(ok,code,message) {
  if(!ok) throw Object.assign(Error(message),{code});
}
function localProvider(options) {
  const {provider,chain} = options;
  const runner = nativeRunner({...options});
  const account = getAddress(options.account);
  const chainId = BigInt('0x'+chain.slice(0,16));
  let busy = false;
  return Object.freeze({
    async request({method,params=[]}) {
      check(Array.isArray(params),-32602,'Expected positional params');
      if (!reads.has(method) && !['eth_chainId','eth_accounts','eth_sendTransaction'].includes(method))
        check(false,4200,'Unsupported local TEST method');
      const head = await provider.send('sovereign_getCheckpoint',[]);
      check(head.native.chain_id===chain,4901,'Different native chain');
      if(method==='eth_chainId' || method==='eth_accounts') {
        check(!params.length,-32602,'Unexpected parameters');
        return method==='eth_chainId' ? toQuantity(chainId) : [account];
      }
      if(reads.has(method)) return provider.send(method,params);
      check(!busy, -32000, 'Wait for the pending native review');
      const [tx] = params;
      check(params.length===1 && tx && Object.getPrototypeOf(tx)===Object.prototype &&
            Object.keys(tx).every(k=>fields.has(k)), -32602, 'Unsupported message');
      check(getAddress(tx.from)===account,4100,'Different native owner');
      for(const key of ['gas','value','nonce','chainId','gasPrice','type']) {
        if(Object.hasOwn(tx,key))
          check(typeof tx[key]==='string' && /^0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)$/.test(tx[key]),-32602,'Invalid quantity');
      }
      check(BigInt(tx.chainId??chainId)===chainId,4901,'Different chain projection');
      check([tx.gasPrice,tx.type,tx.value].every(v=>v===undefined || v==='0x0'),-32602,'Zero-value legacy intent only');
      const data = tx.data ?? tx.input;
      check(typeof data==='string' && /^0x(?:[a-fA-F0-9]{2})*$/.test(data) &&
            (!Object.hasOwn(tx,'input') || data===tx.input) &&
            (!Object.hasOwn(tx,'data') || data===tx.data),-32602,'Invalid calldata');
      busy = true;
      try {
        const response = await runner.sendTransaction({from:account,to:tx.to,data,gasLimit:tx.gas,
          nonce:tx.nonce,chainId});
        return response.hash;
      } finally {busy=false;}
    }
  });
}
module.exports = {localProvider};
