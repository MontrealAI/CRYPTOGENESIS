const fs=require('node:fs');
const solc=require(process.argv[2]+'/node_modules/solc');
if(!solc.version().startsWith('0.8.30+commit.73712a01')) throw Error('compiler');
const input={language:'Solidity',sources:{'PairBootstrap.sol':{content:fs.readFileSync(__dirname+'/PairBootstrap.sol','utf8')}},
  settings:{optimizer:{enabled:true,runs:200},evmVersion:'prague',outputSelection:{'*':{'*':['evm.bytecode.object']}}}};
console.log(JSON.parse(solc.compile(JSON.stringify(input))).contracts['PairBootstrap.sol'].PairBootstrap.evm.bytecode.object);
