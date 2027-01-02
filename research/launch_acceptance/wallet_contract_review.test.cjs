const vm=require('node:vm'),assert=require('node:assert/strict'),crypto=require('node:crypto'),fs=require('node:fs');
const candidate=fs.readFileSync(process.argv[2] || 'cryptogenesis/wallet_web/wallet.js','utf8');
function render(code,review) {
 const start=code.indexOf('function reviewFields() {'),end=code.indexOf('\nfunction openReview(',start);
 const fn=code.slice(start,end);
 function node(){return {children:[],classList:{add(){}},append(...x){this.children.push(...x)},replaceChildren(){this.children=[]}};}
 const facts=node();
 const context={draft:{review},latest:{native_symbol:"TEST"},get:()=>facts,number:v=>String(v),units:v=>String(v),translate:v=>v,nativeRights:v=>v,yesNo:v=>v,document:{createElement:node}};
 vm.runInNewContext(fn+'\nreviewFields();',context);
 return Object.fromEntries(facts.children.map(row=>[row.children[0].textContent,row.children[1].textContent]));
}
const testReview={operation:"compute",actor:"disposable",amount:null,fee:"7",total:null,expires:"2",chain_id:"fixture-chain",tip:"fixture-tip",approval:"fixture-approval",compute:"exact raw input",evm_action:"evm_call",evm_runtime:"fixture-runtime",evm_method:"Enrolled.approve(address,uint256)",evm_arguments:"recipient = <tag>\namount = 340282366920938463463374607431768211455",evm_address:"ab".repeat(20),evm_code:"fixture-code",evm_selector:"095ea7b3",evm_input:"fixture-input",evm_bytes:"68",evm_gas:"10000",evm_value:"0",evm_native_debit:"7"};
new vm.Script(candidate);
const next=render(candidate,testReview);
assert.equal(next.evmMethod,testReview.evm_method);
assert.equal(next.evmArguments,testReview.evm_arguments);
assert.equal(next.evmAddress,'0x'+testReview.evm_address);
assert.equal(next.evmDebit,'7');
assert.equal(next.evmSelector,testReview.evm_selector);
assert.equal(next.evmReviewCaution,'evmDecoded');
const opaque=render(candidate,{...testReview,evm_method:undefined,evm_arguments:undefined});
assert.equal(opaque.evmReviewCaution,'evmOpaque');
assert.equal(opaque.evmMethod,undefined);
assert.equal(opaque.evmInput,'fixture-input');
const plain=render(candidate,{operation:"transfer",actor:"disposable",amount:"2",fee:"7",total:"9",expires:"2",chain_id:"fixture-chain",tip:"fixture-tip",approval:"fixture-approval"});
assert.equal(plain.evmReviewCaution,undefined);
assert.equal(plain.total,"9");
assert.ok(candidate.includes("N’autorisez pas une demande inattendue ou inconnue."));
console.log(JSON.stringify({candidate:crypto.createHash('sha256').update(candidate).digest('hex'),checks:13,verdict:"PASS; actual UI function VM+DOM fixture, not physical browser"}));
