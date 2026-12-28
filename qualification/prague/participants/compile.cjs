const fs = require('node:fs')
const solc = require('solc')
if (!solc.version().startsWith('0.8.30+commit.73712a01')) throw Error('solc 0.8.30 required')
const source = fs.readFileSync(__dirname+'/Mandate.sol','utf8')
const result = JSON.parse(solc.compile(JSON.stringify({
  language:'Solidity', sources:{'Mandate.sol':{content:source}},
  settings:{evmVersion:'prague',optimizer:{enabled:true,runs:200},
    outputSelection:{'*':{'*':['abi','evm.bytecode.object','evm.deployedBytecode.object']}}}
})))
if(result.errors) console.error(result.errors)
console.log(JSON.stringify(result.contracts['Mandate.sol']))
