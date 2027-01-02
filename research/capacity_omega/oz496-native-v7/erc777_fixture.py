"""Pure ABI fixture and small independently assembled recipient hook.
Original OpenZeppelin contracts remain unmodified. Fixture contracts are
laboratory-only and have no financial authority or generalized safety claim.
"""
from ethereum.crypto.hash import keccak256

REGISTRY="1820a4b7618bde71dce8cdc73aab6c95905fad24"

def word(v):
    if isinstance(v,str):v=int(v.removeprefix("0x"),16)
    return int(v).to_bytes(32,"big")

def dynamic_bytes(x):
    if isinstance(x,str):x=x.encode()
    return word(len(x))+x+b"\0"*((-len(x))%32)

def abi(types,args):
    heads=[];tail=b""
    for t,x in zip(types,args,strict=True):
        if t in ("string","bytes","address[]"):
            heads.append(word(32*len(types)+len(tail)))
            tail+=(word(len(x))+b"".join(word(v) for v in x) if t=="address[]" else dynamic_bytes(x))
        elif t in ("address","uint256","bytes32"):heads.append(word(x))
        else:raise ValueError(t)
    return b"".join(heads)+tail

def selector(sig):return keccak256(sig.encode())[:4]
def data(sig,types,values):return selector(sig)+abi(types,values)

def push(n,value):
    return bytes([0x5f+n])+int(value).to_bytes(n,"big")

def pbytes(value):return bytes([0x5f+len(value)])+value

def creation(runtime):
    n=len(runtime)
    # 14-byte creation prefix; does not write storage or mint balances.
    return push(2,n)+push(1,14)+push(1,0)+bytes([0x39])+push(2,n)+push(1,0)+bytes([0xf3])+runtime

def hook_runtime():
    b=bytearray();labels={};fix=[]
    def op(*x):b.extend(x)
    def raw(x):b.extend(x)
    def label(name):labels[name]=len(b);op(0x5b)
    def jump(name,conditional=True):
        op(0x61);fix.append((len(b),name));op(0,0,0x57 if conditional else 0x56)
    # Dispatch exact register and tokensReceived signatures only.
    op(0x5f,0x35);raw(push(1,224));op(0x1c,0x80)
    raw(pbytes(selector("register()")));op(0x14);jump("register")
    raw(pbytes(selector("tokensReceived(address,address,address,uint256,bytes,bytes)")));op(0x14);jump("receive")
    jump("refuse",False)
    label("register");op(0x50)
    raw(pbytes(selector("setInterfaceImplementer(address,bytes32,address)")));raw(push(1,224));op(0x1b,0x5f,0x52)
    op(0x30);raw(push(1,4));op(0x52)
    raw(pbytes(keccak256(b"ERC777TokensRecipient")));raw(push(1,36));op(0x52)
    op(0x30);raw(push(1,68));op(0x52)
    # CALL(gas, registry, 0, mem[0:100], out[0:0]).
    op(0x5f,0x5f);raw(push(1,100));op(0x5f,0x5f);raw(pbytes(bytes.fromhex(REGISTRY)));op(0x5a,0xf1,0x15);jump("refuse");op(0x00)
    label("receive")
    # Exact amount word and number of callbacks in slots 0 and 1.
    raw(push(1,100));op(0x35,0x5f,0x55)
    raw(push(1,1));op(0x54);raw(push(1,1));op(0x01);raw(push(1,1));op(0x55,0x00)
    label("refuse");op(0x5f,0x5f,0xfd)
    for at,name in fix:b[at:at+2]=labels[name].to_bytes(2,"big")
    return bytes(b)
