// ethers v6 ContractRunner for a local TEST wallet. No Ethereum signing key.
const {TransactionResponse, getAddress, toQuantity} = require('ethers');

function requireTest(condition, reason) {
  if (!condition) throw new Error(reason);
}

function nativeRunner({provider, chain, account, actor, runtime, feeCap, approve}) {
  const from = getAddress(account);
  const chainId = BigInt('0x'+chain.slice(0,16));
  requireTest(typeof approve === 'function' && Number.isSafeInteger(feeCap) && feeCap>=0,
              'a wallet review callback and fee cap are required');
  const send = (method,params) => provider.send(method,params);
  const fields = new Set(['from','to','data','value','gasLimit','nonce','chainId']);
  return {
    provider,
    getAddress: async () => from,
    async call(tx) {
      requireTest(!tx.from || getAddress(tx.from)===from,'wrong account');
      return provider.call({...tx,from});
    },
    async sendTransaction(tx) {
      requireTest(Object.keys(tx).every(k => fields.has(k)) && BigInt(tx.value ?? 0)===0n,
                  'only zero-value TEST requests without Ethereum fee or signing fields');
      requireTest((tx.from==null || getAddress(tx.from)===from) && BigInt(tx.chainId ?? chainId)===chainId,
                  'unexpected sender or network');
      const nonce = BigInt(tx.nonce ?? await send('eth_getTransactionCount',[from,'latest']));
      const gas = BigInt(tx.gasLimit ?? 2000000);
      const to = tx.to==null ? null : getAddress(tx.to);
      const message = {from,data:tx.data,gas:toQuantity(gas),nonce:toQuantity(nonce),chainId:toQuantity(chainId)};
      if (to) message.to=to;
      const {body,head} = await send('sovereign_quote',[message]);
      const {input,fee,action} = body.payload;
      requireTest(body.chain_id===chain && head.chain_id===chain && body.actor===actor &&
                  body.kind==='compute' && body.valid_until===head.height+1 &&
                  action===(to?'evm_call':'evm_create') && input.runtime===runtime &&
                  input.value===0 && Number.isSafeInteger(fee) && fee>0 && fee<=feeCap &&
                  BigInt(body.nonce)===nonce && BigInt(input.gas)===gas &&
                  '0x'+input.data===message.data.toLowerCase() &&
                  (to ? getAddress('0x'+input.to)===to : input.to==null),'wallet quote differs');
      requireTest(await approve(structuredClone({body,head,from}))===true,'approval declined');
      const hash = await send('sovereign_sendReviewed',[message,{body,head}]);
      const receipt = await send('eth_getTransactionReceipt',[hash]);
      requireTest(receipt.nativeChainId===chain && receipt.transactionHash===hash &&
                  BigInt(receipt.nativeFee)===BigInt(fee) && getAddress(receipt.from)===from &&
                  BigInt(receipt.blockNumber)===BigInt(body.valid_until),'inconsistent native receipt');
      // ethers uses the hash, block and nonce for deployment accounting and wait().
      // There is no ECDSA signature to expose or serialize.
      return new TransactionResponse({hash,from,to,chainId,nonce:Number(nonce),data:message.data,
        gasLimit:gas,value:0n,gasPrice:0n,signature:null,type:Number(receipt.type),
        blockNumber:Number(receipt.blockNumber),blockHash:receipt.blockHash,
        index:Number(receipt.transactionIndex)},provider);
    }
  };
}
module.exports = {nativeRunner};
