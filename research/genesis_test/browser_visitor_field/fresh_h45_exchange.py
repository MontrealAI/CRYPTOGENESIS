"""H45 owner/controller messages for an independently authenticated duplex channel.
No trust in transport contents. Caller supplies a durable claim store, an
independent Safari observer and a previously validated decision and deadline.
No credential or vault transport. Never retransmit ambiguous operations.
"""
from secrets import token_hex
from hashlib import sha256
from cryptogenesis.codec import canonical,loads
from cryptogenesis import history,ledger,wallet
from fresh_h45_owner import Owner
from fresh_h45_receipts import need,digest
from fresh_h45_provider import pin
from owner_local_h4 import WITNESSES, CAP

ORDER=("renew","sponsor","registration","payment")
FIELDS=(set(),{"body","proof"},{"native_block"},{"native_block"})


def encode(d):
    return canonical(d,max_bytes=CAP)


def parse(raw):
    need(type(raw) is bytes and 0<len(raw)<=CAP)
    data=loads(raw,max_bytes=CAP)
    need(type(data) is dict and encode(data)==raw)
    return data


def context(run,decision,stop,index,challenge):
    need(pin(run) and pin(decision) and pin(challenge) and type(stop) is int
         and type(index) is int and 0<=index<4)
    return dict(schema="community-00001-owner-h45/1",run=run,decision=decision,
                stop=stop,index=index,op=ORDER[index],challenge=challenge)


class RemoteOwner:
    """Controller-side operations for run_once. Exchange must enforce its timeout."""
    def __init__(self,run,decision,stop,exchange,clock):
        self.run,self.decision,self.stop=run,decision,stop
        self.exchange,self.clock=exchange,clock
        self.cursor=0

    def _request(self,index,ref,payload,stop):
        need(self.cursor==index and pin(ref) and self.clock()<stop==self.stop)
        self.cursor=None
        ctx=context(self.run,self.decision,stop,index,token_hex(32))
        raw=encode(dict(context=ctx,ref=ref,payload=payload))
        answer=parse(self.exchange(raw,stop))
        need(self.clock()<stop and set(answer)=={"context","request","result"}
             and encode(answer["context"])==encode(ctx)
             and answer["request"]==sha256(raw).hexdigest() and type(answer["result"]) is dict)
        self.cursor=index+1
        return answer["result"]

    def renewal(self,run,stop):
        need(run==self.run)
        return self._request(0,self.decision,{},stop)

    def owner_sponsor(self,grant,grant_id,stop):
        need(digest(grant)==grant_id)
        return self._request(1,grant_id,grant,stop)

    def owner_witness(self,height,seal,txid,stop):
        need(type(height) is int and height in (4,5))
        return self._request(height-2,txid,seal,stop)


def local_session(owner,bindings,directory,unlocked,observe):
    """Run only in the existing attended, isolated Ubuntu custody process.
    observe(kind, deadline) gets no proposed ID. It must use independent evidence.
    """
    from fresh_h45_journal import held_journal
    need(isinstance(owner,Owner) and owner.phase=="renew")
    owner.window()
    need(unlocked["schema"]=="community-00001-ubuntu-wallets/1")
    enrolled=unlocked["wallets"]
    sign=bindings[0]({"wallets":{"sponsor":enrolled["accounts"]["sponsor"]}},
                     owner.backend,owner.bank["sponsor_policy_sha256"])
    keys={}
    for name in WITNESSES:
        k=wallet.validate_wallet(enrolled["witnesses"][name],owner.backend)
        policy=ledger.make_policy(k.values())
        need({x:policy[x] for x in ("keys","threshold")}==owner.policy["witnesses"][name])
        keys[name]=k
    del enrolled,unlocked
    journal=held_journal(owner,directory,bindings,sign)
    cursor=0

    def answer(raw):
        nonlocal cursor
        owner.window()
        request=parse(raw)
        index=cursor
        ctx=context(owner.run,owner.authority,owner.stop,index,request["context"]["challenge"])
        need(set(request)=={"context","ref","payload"} and encode(request["context"])==encode(ctx)
             and owner.phase==ORDER[index] and pin(request["ref"]))
        ref,payload=request["ref"],request["payload"]
        need(type(payload) is dict and FIELDS[index]<=set(payload))
        cursor=None
        def fragments(head,now):
            owner.window()
            maximum=owner.policy["maximum_age_seconds"]
            need(head.chain_id==owner.floor.chain_id and head.height==(3 if index==0 else index+2)
                 and index in (0,2,3) and now<owner.stop<now+maximum)
            stmt=dict(schema=history.STATEMENT,chain_id=head.chain_id,policy_digest=owner.profile["pin"],
                      policy_version=owner.policy["version"],height=head.height,block_id=head.tip,
                      state_root=head.state_commitment(),issued_at=now,valid_until=now+maximum)
            return [history._sign(n,keys[n],stmt,owner.policy,owner.backend) for n in WITNESSES]
        if index==0:
            need(payload=={} and ref==owner.authority)
            result=owner.renew(fragments)
        elif index==1:
            need(set(payload)==FIELDS[1] and digest(payload)==ref==observe("grant",owner.stop))
            result=owner.sponsor(payload,ref,journal)
        else:
            if index==2:
                need(ref==owner.sponsor_id)
            else:
                need(owner.grant_id==observe("registration-verified",owner.stop))
                need(ref==observe("payment",owner.stop))
            result=owner.witness(index+2,payload,ref,fragments)
        owner.window()
        response=encode(dict(context=ctx,request=sha256(raw).hexdigest(),result=result))
        cursor=index+1
        return response
    return answer
