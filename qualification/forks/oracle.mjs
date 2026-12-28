// Execute the same bare Prague message using independent EthereumJS semantics.
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
const require = createRequire(new URL('../prague/differential/package.json',import.meta.url));
const {createVM} = require('@ethereumjs/vm');
const {createCustomCommon, Mainnet, Hardfork} = require('@ethereumjs/common');
const {SimpleStateManager} = require('@ethereumjs/statemanager');
const {createAddressFromString, createAccount, hexToBytes} = require('@ethereumjs/util');

import { KZG } from 'micro-eth-signer/advanced/kzg.js';
import { trustedSetup } from '@paulmillr/trusted-setups/fast-kzg.js';
const kzg = new KZG(trustedSetup);
const results = [];
for (const q of JSON.parse(readFileSync(0, 'utf8'))) {
const chainId = BigInt('0x'+q.chain.slice(0,16));
const common = createCustomCommon({chainId: chainId.toString()}, Mainnet, {hardfork: Hardfork.Prague, customCrypto: {kzg}});
const state = new SimpleStateManager({common});
const vm = await createVM({common,stateManager:state});
const prefix = 'ff'.repeat(11)+'01';
function exactNumber(value) {
  const number = Number(value);
  if (!Number.isSafeInteger(number) || BigInt(number) !== value) throw Error("reference JSON integer exceeds safe range");
  return number;
}
const addr = value => createAddressFromString('0x'+value);
const hex = bytes => Buffer.from(bytes).toString('hex');
const alias = n => prefix+n.toString(16).padStart(16,'0');
const input = q.accounts.join('');
for (let p=0; p<input.length; p+=32) {
  await state.putAccount(addr(alias(p/32+1)),createAccount({balance:BigInt('0x'+input.slice(p,p+16)),
                                                        nonce:BigInt('0x'+input.slice(p+16,p+32))}));
}
for (const [address,record] of Object.entries(q.evm)) {
  const a = addr(address);
  await state.putAccount(a,createAccount({balance:BigInt(record.balance),nonce:BigInt(record.nonce)}));
  await state.putCode(a,hexToBytes('0x'+record.code));
  for (const [slot,value] of Object.entries(record.storage)) {
    await state.putStorage(a,hexToBytes('0x'+slot),hexToBytes('0x'+value));
  }
}
const sender = addr(alias(q.actor));
const msg = q.message;
// runCall is a bare interpreter entry point. Match EELS prepare_message and the
// EIP-2929 initial warm set for this Prague message before comparing gas.
for (const address of vm.evm.precompiles.keys()) vm.evm.journal.addAlwaysWarmAddress(address);
vm.evm.journal.addAlwaysWarmAddress(sender.toString());
if (msg.to) vm.evm.journal.addAlwaysWarmAddress(msg.to);
vm.evm.journal.addAlwaysWarmAddress('00'.repeat(20));
const tx = await vm.evm.runCall({caller:sender,origin:sender,to:msg.to ? addr(msg.to) : undefined,
  value:BigInt(msg.value),gasLimit:BigInt(msg.gas),data:hexToBytes('0x'+msg.data),isStatic:q.static});
const r = tx.execResult;
const receipt = {address:msg.to ?? tx.createdAddress?.toString().slice(2),outcome:r.exceptionError ? 'reverted':'success',
  output:hex(r.returnValue),gas_used:Number(r.executionGasUsed),logs:(r.logs??[]).map(([a,t,data])=>({address:hex(a),topics:t.map(hex),data:hex(data)}))};
// Apply EIP-6780 end-of-transaction cleanup outside runCall.
for (const deleted of r.selfdestruct?.keys() ?? []) {
  if (r.createdAddresses?.has(deleted)) await vm.evm.journal.deleteAccount(createAddressFromString(deleted));
}
const records={},balances={};
if (receipt.outcome==='success') {
  for (const [key,account] of state.topAccountStack()) {
    if (!account) continue;
    const address=key.slice(2);
    if (address.startsWith(prefix)) {
      const index=Number(BigInt('0x'+address.slice(prefix.length)));
      const prior=BigInt('0x'+input.slice((index-1)*32,(index-1)*32+16));
      if (account.balance!==prior) balances[index]=exactNumber(account.balance);
      continue;
    }
    const code=hex(await state.getCode(addr(address)));
    if (!code && account.balance===0n && account.nonce===0n) continue;
    const storage={};
    for (const [entry,bytes] of state.topStorageStack()) {
      if (entry.startsWith(key+'_') && bytes.some(byte=>byte!==0)) storage[entry.slice(key.length+3)]=hex(bytes).padStart(64,'0');
    }
    records[address]={code,nonce:exactNumber(account.nonce),balance:exactNumber(account.balance),storage};
  }
}
results.push({receipt,records,balances});
}
console.log(JSON.stringify(results));
