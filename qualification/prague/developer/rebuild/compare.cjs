// Run from this folder. The argument is the integrity-locked markets/node_modules directory.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const root=path.resolve(process.argv[2]);
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const report=[];
for(const name of ['UniswapV2ERC20','UniswapV2Factory','UniswapV2Pair','DefaultReserveInterestRateStrategy']){
  const isUni=name.startsWith('Uniswap');
  const pkg=path.join(root,isUni?'@uniswap/v2-core':'@aave/core-v3');
  const file=isUni?'contracts/'+name+'.sol':'contracts/protocol/pool/'+name+'.sol';
  const art=require(path.join(pkg,isUni?'build/'+name+'.json':'artifacts/'+file+'/'+name+'.json'));
  const build=isUni?null:require(path.join(pkg,'artifacts/build-info/43678f55a3ef48531b5ad2350a78a276.json'));
  const meta=JSON.parse(isUni?art.metadata:build.output.contracts[file][name].metadata);
  const compiler=require(isUni?'uni':'rates');
  assert.ok(compiler.version().startsWith(meta.compiler.version));
  const sources={};
  for(const src of Object.keys(meta.sources)){
    const content=fs.readFileSync(path.join(pkg,src),'utf8');
    sources[src]={content};
    if(build) assert.equal(content,build.input.sources[src].content);
  }
  const {compilationTarget,...settings}=meta.settings;
  settings.outputSelection={'*':{'*':['evm.bytecode.object','evm.deployedBytecode.object','metadata']}};
  const result=JSON.parse(compiler.compile(JSON.stringify({language:'Solidity',sources,settings})));
  if(!result.contracts) throw Error(JSON.stringify(result.errors).slice(0,500));
  const code=result.contracts[file][name].evm;
  const create=code.bytecode.object, runtime=code.deployedBytecode.object;
  assert.ok(create===(isUni?art.bytecode:art.bytecode.slice(2)),name+' creation differs');
  assert.ok(runtime===(isUni?art.evm.deployedBytecode.object:art.deployedBytecode.slice(2)),name+' runtime differs');
  report.push({name,compiler:compiler.version(),creation:hash(Buffer.from(create,'hex')),
    runtimeTemplate:hash(Buffer.from(runtime,'hex')),sources:Object.fromEntries(Object.entries(sources).map(([k,v])=>[k,hash(v.content)]))});
}
console.log(JSON.stringify(report,null,2));
