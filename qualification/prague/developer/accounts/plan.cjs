const {Interface,getCreateAddress,concat}=require('ethers');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const old=require('solc');
const modern=require('../node_modules/solc');
const [path,a,b,c]=process.argv.slice(2);
const code=fs.readFileSync(path,'utf8');
assert.equal(createHash('sha256').update(code).digest('hex'),'3af8e4f195a884097a8d3e7a4c2dffa59bf2659eeab4657840ff40667fa4a855');
assert.match(old.version(),/^0\.4\.26\+/);
function compile(name,source,evmVersion,compiler) {
  const input=JSON.stringify({language:'Solidity',sources:{[name+'.sol']:{content:source}},
    settings:{optimizer:{enabled:true,runs:200},evmVersion,outputSelection:{'*':{'*':['abi','evm.bytecode.object','evm.deployedBytecode.object']}}}});
  const out=JSON.parse(compiler===old?old.compileStandardWrapper(input):modern.compile(input,{import:p=>{
    assert.equal(p,'@openzeppelin/contracts/security/ReentrancyGuard.sol');
    return {contents:fs.readFileSync('../node_modules/'+p,'utf8')};
  }}));
  assert.deepEqual((out.errors||[]).filter(x=>x.severity==='error'),[]);
  const item=out.contracts[name+'.sol'][name];
  return {abi:new Interface(item.abi),create:'0x'+item.evm.bytecode.object,runtime:item.evm.deployedBytecode.object};
}
const wallet=compile('MultiSigWallet',code,'byzantium',old);
const book=compile('GuardedJournal',fs.readFileSync('GuardedJournal.sol','utf8'),'prague',modern);
const account=getCreateAddress({from:a,nonce:0}).toLowerCase();
const target=getCreateAddress({from:b,nonce:0}).toLowerCase();
const call=(contract,name,...args)=>contract.abi.encodeFunctionData(name,args);
const set=call(book,'set',23);
const steps=[
  [a,null,concat([wallet.create,wallet.abi.encodeDeploy([[a,b],2])]),true],
  [b,null,concat([book.create,book.abi.encodeDeploy([account])]),true],
  [a,target,set,false],
  [a,account,call(wallet,'submitTransaction',target,0,set),true],
  [c,account,call(wallet,'confirmTransaction',0),false],
  [b,account,call(wallet,'confirmTransaction',0),true],
  [b,account,call(wallet,'executeTransaction',0),false]
];
console.log(JSON.stringify({account,target,runtime:{[account]:wallet.runtime,[target]:book.runtime},steps,
  reads:{[target]:call(book,'value'),[account]:call(wallet,'getConfirmationCount',0)}}));
