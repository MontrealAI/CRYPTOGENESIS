"""Fixed owner exchanges over a separately authenticated and pinned duplex stream.
The public HTTP layer cannot access this pipe. No arbitrary method lookup.
"""
from hashlib import sha256
from secrets import token_hex
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from community_h5_policy import check

LIMIT = 3 << 20
OPS = ("renew","admit","witness","confirm")

def encode(value):
    return canonical(value,max_bytes=LIMIT)

def parse(raw):
    check(type(raw) is bytes and 0<len(raw)<=LIMIT)
    value=loads(raw,max_bytes=LIMIT)
    check(type(value) is dict and encode(value)==raw)
    return value

def context(window,index,op,challenge):
    check(op in OPS and type(challenge) is str and len(challenge)==64 and
          all(x in "0123456789abcdef" for x in challenge))
    return dict(schema="community-public-owner/1",run=window.run,stop=window.stop,
                sequence=index,op=op,challenge=challenge)


class Client:
    def __init__(self,stream,window):
        self.stream,self.window,self.index=stream,window,0

    def ask(self,op,body):
        self.window.guard()
        index,self.index=self.index,None
        check(type(index) is int)
        ctx=context(self.window,index,op,token_hex(32))
        raw=encode(dict(context=ctx,body=body))
        self.stream.write(raw)
        reply=parse(self.stream.read(LIMIT))
        check(set(reply)=={"context","hash","result"} and encode(reply["context"])==encode(ctx) and
              reply["hash"]==sha256(raw).hexdigest())
        self.window.guard()
        self.index=index+1
        return reply["result"]


def serve_one(stream, owner, index):
    """Any exception terminates the dedicated owner process, with no retry."""
    window=owner.window
    window.guard()
    raw=stream.read(LIMIT)
    request=parse(raw)
    ctx=request["context"]
    op=ctx["op"]
    check(set(request)=={"context","body"} and
          encode(ctx)==encode(context(window,index,op,ctx["challenge"])))
    window.guard()
    check((index==0)==(op=="renew"))
    body=request["body"]
    if op=="renew":
        check(index==0 and body=={})
        cp,fragments=owner.renew()
        result=dict(checkpoint=cp,witness_fragments=fragments)
    elif op=="confirm":
        check(set(body)=={"checkpoint","proof"})
        head,_,_,cp=owner.proposed
        check(body["checkpoint"]==cp)
        owner.persistence.record(head,cp,body["proof"],getattr(owner,"pending_seal",None))
        owner.confirm(cp)
        owner.pending_seal=None
        result=dict(height=owner.head.height,tip=owner.head.tip)
    elif op=="admit":
        txid,wire=owner.admit(encode(body))
        result=dict(id=txid,item=None if wire is None else parse(wire))
    else:
        cp,fragments=owner.witness(body)
        owner.pending_seal=body
        item,=body["native_block"]["body"]["transactions"]
        result=dict(schema="community-00001-next-checkpoint/1",txid=transaction_id(item),
                    seal_digest=sha256(encode(body)).hexdigest(),checkpoint=cp,witness_fragments=fragments)
    window.guard()
    stream.write(encode(dict(context=ctx,hash=sha256(raw).hexdigest(),result=result)))


def owner_loop(stream,owner):
    index=0
    try:
        while True:
            serve_one(stream,owner,index)
            index+=1
    finally:
        owner.window.closed=True
        stream.close()
