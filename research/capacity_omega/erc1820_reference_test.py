from ethereum_rlp import rlp
from ethereum_types.numeric import Uint,U256,U64
from ethereum_types.bytes import Bytes20,Bytes32
from ethereum.prague import transactions as T,vm,fork_types,state,fork,trie
from ethereum.prague.utils.address import compute_contract_address
from ethereum.crypto.hash import keccak256
from hashlib import sha256
from sovereign_compute import erc1820_predeploy as Registry
raw=bytes.fromhex(Registry.RAW)
tx=rlp.decode_to(T.LegacyTransaction,raw)
assert rlp.encode(tx)==raw
chain=U64(987654321)
sender=T.recover_sender(chain,tx)
target=compute_contract_address(sender,Uint(tx.nonce))
assert sender.hex()=="a990077c3205cbdf861e17fa532eeb069ce9ff96"
assert target.hex()=="1820a4b7618bde71dce8cdc73aab6c95905fad24"
assert int(tx.v)==27 and int(tx.nonce)==0 and not tx.to and not tx.value
st=state.State(); state.set_account(st,sender,fork_types.Account(Uint(0),U256(8*10**16),b""))
coinbase=Bytes20(bytes.fromhex("11"*20))
env=vm.BlockEnvironment(chain,st,Uint(8000000),[],coinbase,Uint(1),Uint(0),U256(1800000000),Bytes32(bytes(32)),U64(0),Bytes32(bytes(32)))
out=vm.BlockOutput()
fork.process_transaction(env,out,tx,Uint(0))
row=state.get_account(st,target);receipt=trie.trie_get(out.receipts_trie,rlp.encode(Uint(0)))
assert receipt.succeeded and int(out.block_gas_used)==591701 and row.code.hex()==Registry.CODE and row.nonce==1 and row.balance==0
assert not st._storage_tries.get(target)
try:fork.process_transaction(env,vm.BlockOutput(),tx,Uint(1))
except Exception as exc:assert type(exc).__name__=="InvalidBlock"
else:raise AssertionError("duplicate raw registry transaction")
print("canonical raw EIP1820 reference deployment PASS",target.hex(),int(out.block_gas_used))

from erc777_fixture import abi, data, creation, hook_runtime, word

import zipfile,glob,json
from coincurve import PrivateKey
from pathlib import Path
import argparse
parser=argparse.ArgumentParser()
parser.add_argument("oz_input",type=Path);parser.add_argument("oz_output",type=Path)
args=parser.parse_args()
inp=args.oz_input.read_bytes();compiled=args.oz_output.read_bytes()
assert sha256(inp).hexdigest()=="b00d18dfab36e8813368a18e3f4dbcab1b981d51c2005c56ce3d4102eeffd95a"
assert sha256(compiled).hexdigest()=="73862e61242e86b30e5c3833a2c1dee7a63b7fbd8537b9bc1b4da1e787807b66"
contracts=json.loads(compiled)["contracts"]; sources=json.loads(inp)["sources"]
root="@openzeppelin/contracts/token/ERC777/"
a=contracts[root+"ERC777.sol"]["ERC777"]; b=contracts[root+"presets/ERC777PresetFixedSupply.sol"]["ERC777PresetFixedSupply"]
assert sha256(sources[root+"ERC777.sol"]["content"].encode()).hexdigest()=="756b39685c5eb9c314c19ec0df0c94daf8937a90898e5c92fcb6e42bd9b5b0c6"
assert sha256(sources[root+"presets/ERC777PresetFixedSupply.sol"]["content"].encode()).hexdigest()=="6ee7893572d1f0c036ec73805b121a6cf92fd8f9ec0ebd9bbe6bbde55e7d2a82"
key=PrivateKey.from_int(1); other=PrivateKey.from_int(2)
def addr(k):return Bytes20(keccak256(k.public_key.format(compressed=False)[1:])[-20:])
owner=addr(key); receiver=addr(other)
for actor in [owner,receiver]:
 state.set_account(st,actor,fork_types.Account(Uint(0),U256(10**19),b""))
def transact(k,dest,payload,expected=True):
    actor=addr(k);nonce=state.get_account(st,actor).nonce; gas=Uint(6_000_000);price=Uint(1)
    unsigned=[U256(nonce),price,gas,dest,U256(0),payload,U64(chain),U256(0),U256(0)]
    sig=k.sign_recoverable(keccak256(rlp.encode(unsigned)),hasher=None)
    tx=T.LegacyTransaction(U256(nonce),price,gas,dest,U256(0),payload,U256(35+2*int(chain)+sig[64]),U256(int.from_bytes(sig[:32],"big")),U256(int.from_bytes(sig[32:64],"big")))
    assert T.recover_sender(chain,tx)==actor
    out=vm.BlockOutput();fork.process_transaction(env,out,tx,Uint(0))
    rec=trie.trie_get(out.receipts_trie,rlp.encode(Uint(0)))
    assert bool(rec.succeeded)==expected,(rec.succeeded,expected,payload[:4].hex())
    return (compute_contract_address(actor,nonce) if len(dest)==0 else dest),int(out.block_gas_used),out
from ethereum_types.bytes import Bytes0
def deploy(c,types=(),args=()):
    raw=bytes.fromhex(c["evm"]["bytecode"]["object"])+abi(types,args)
    d,gas,o=transact(key,Bytes0(b""),raw)
    assert state.get_account(st,d).code.hex()==c["evm"]["deployedBytecode"]["object"]
    return d,gas
def call(d,sig,types=(),args=(),expected=True,k=key):
    _,g,o=transact(k,d,data(sig,types,args),expected); return g,o
def slot(d,n):return int(state.get_storage(st,d,Bytes32(word(n))))
def mapping(d,actor,slotidx):return slot(d,int.from_bytes(keccak256(word(actor.hex())+word(slotidx)),"big"))
base,dgas=deploy(a,("string","string","address[]"),("TEST777","T7",[]))
token,pgas=deploy(b,("string","string","address[]","uint256","address"),("TEST777","T7",[],1000,owner.hex()))
assert slot(token,1)==1000 and mapping(token,owner,0)==1000
print("original base deployment",base.hex(),dgas,"preset",token.hex(),pgas,"supply",slot(token,1))
hook,gg,_=transact(key,Bytes0(b""),creation(hook_runtime()))
blank,_,_=transact(key,Bytes0(b""),creation(b"\x00"))
print("hook len",len(hook_runtime()))
call(hook,"register()")
# map interfaces[hook][hash] nested mapping slot0.
h=keccak256(word(hook.hex())+word(0));loc=keccak256(keccak256(b"ERC777TokensRecipient")+h)
assert slot(target,int.from_bytes(loc,"big"))==int(hook.hex(),16)
_,o=call(token,"send(address,uint256,bytes)",("address","uint256","bytes"),(hook.hex(),11,b"hello"))
assert slot(hook,0)==11 and slot(hook,1)==1 and mapping(token,hook,0)==11 and mapping(token,owner,0)==989
call(token,"send(address,uint256,bytes)",("address","uint256","bytes"),(blank.hex(),7,b""),expected=False)
assert mapping(token,blank,0)==0 and mapping(token,owner,0)==989
call(token,"send(address,uint256,bytes)",("address","uint256","bytes"),(receiver.hex(),17,b""))
assert mapping(token,receiver,0)==17 and mapping(token,owner,0)==972
call(token,"burn(uint256,bytes)",("uint256","bytes"),(3,b""))
assert slot(token,1)==997 and mapping(token,owner,0)==969
print("reference behavior PASS",dict(hook_amount=slot(hook,0),hook_calls=slot(hook,1),owner=mapping(token,owner,0),recipient=mapping(token,receiver,0),hook=mapping(token,hook,0),supply=slot(token,1)))
