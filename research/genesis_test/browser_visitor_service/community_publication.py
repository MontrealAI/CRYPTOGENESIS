"""Publish only the linked native objects. Never serve a filesystem directory."""
from hashlib import sha256
import io,json,tarfile,time
from cryptogenesis import wallet, history
from cryptogenesis.submission import transaction_id, browser_settlement
from community_owner_pipe import encode,parse,LIMIT
from community_h5_policy import check,validate_head
from guarded_h2_round import SEATS
from public_visitor_application import raw_cid
from recover_h5 import ARCHIVE


def initial_archive(path):
    check(path.is_file() and not path.is_symlink() and path.stat().st_size<8<<20)
    data=path.read_bytes()
    check(sha256(data).hexdigest()==ARCHIVE)
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as tar:
        feed=json.load(tar.extractfile("feed.json"))
        entry,=feed["entries"]
        cursor=entry["cid"]
        objects={}
        def get(cid):
            if cid not in objects:
                raw=tar.extractfile("objects/"+cid).read()
                check(raw_cid(raw)==cid)
                objects[cid]=raw
            return json.loads(objects[cid])
        ids=set()
        for h in range(5,0,-1):
            item=get(cursor)
            check(item["height"]==h and item["schema"]=="node-native-chunk-1")
            for name in ("profile","seals","receipts","checkpoints"):
                get(item[name])
            for tx in get(item["seals"])["native_block"]["body"]["transactions"]:
                ident=transaction_id(tx)
                check(ident not in ids)
                ids.add(ident)
            cursor=item["previous"]
        check(cursor is None)
    return entry,objects,ids


def renewed_receipts(head, old, new, block, ids, original_raw, now, *, profile):
    """Rebuild only the published H5 proof. Archive and block stay immutable."""
    policy,pin=profile["policy"],profile["pin"]
    check(profile["chain"]==head.chain_id and head.height==5)
    history.require_dual_family_witnesses(policy)
    body=block["body"]
    tx,=body["transactions"]
    check(ids==[transaction_id(tx)] and body["height"]==head.height)
    old_time=old["statement"]["issued_at"]
    check(old_time<new["statement"]["issued_at"]<=now)
    def proof(cp,when,prior):
        anchor,keys=history.authenticate(policy,pin,cp,at_unix=when,minimum_height=5,
                                         previous=prior,backend=head.crypto)
        history._observes_history(keys,anchor)(head,block)
        packet=browser_settlement(head,cp,lambda h:body,ids[0],head.height,at_unix=when)
        return anchor,[dict(packet=packet,certificate=block["certificate"])]
    retained,original=proof(old,old_time,None)
    check(encode(original)==original_raw)
    _,result=proof(new,now,retained)
    return result


class Publication:
    def __init__(self,path,directory,window,deliver):
        self.entry,self.objects,self.ids=initial_archive(path)
        self.directory,self.window,self.deliver=directory,window,deliver
        self.ready=False

    def lookup(self,ident):
        self.window.guard()
        check(self.ready)
        return dict(id=ident,status="Finalized" if ident in self.ids else "Unknown")

    def __call__(self,head,cp,seal,receipt):
        now=self.window.guard()
        validate_head(head)
        stmt=cp["statement"]
        check(stmt["block_id"]==head.tip and stmt["chain_id"]==head.chain_id and
              stmt["state_root"]==head.state_commitment() and stmt["height"]==head.height
              and stmt["issued_at"]<=now<self.window.stop<stmt["valid_until"])
        prior=self.entry
        chunk=parse(self.objects[prior["cid"]])
        changes={}
        def add(obj):
            raw=encode(obj)
            check(len(raw)<=1048576)
            cid=raw_cid(raw)
            changes[cid]=raw
            return cid
        if not self.ready:
            check(seal is None and receipt is None and head.height==prior["height"]==5
                  and prior["chain"]==head.chain_id and prior["tip"]==head.tip)
            old=parse(self.objects[chunk["checkpoints"]])
            check(stmt["issued_at"]>old["statement"]["issued_at"])
            changes=dict(self.objects)
            del changes[prior["cid"]],changes[chunk["checkpoints"]]
            ids=prior["ids"]
            block=parse(self.objects[chunk["seals"]])["native_block"]
            profile=parse(self.objects[chunk["profile"]])
            prior_receipts=chunk["receipts"]
            fresh=renewed_receipts(head,old,cp,block,ids,self.objects[prior_receipts],
                                   now,profile=profile)
            del changes[prior_receipts]
            chunk["receipts"]=add(fresh)
        else:
            check(head.height==prior["height"]+1 and receipt["parent_tip"]==prior["tip"]
                  and receipt["tip"]==head.tip and receipt["supply"]==10000)
            tx,=seal["native_block"]["body"]["transactions"]
            ident=transaction_id(tx)
            check(ident==receipt["id"] and ident not in self.ids)
            ids=[ident]
            proofs=None
            for seat in SEATS:
                path=self.directory/("h"+str(head.height)+"-"+seat+"-accepted.json")
                result=wallet._read_regular(path,private=True,max_bytes=head.round_envelope_budget)
                check(sha256(encode(result)).hexdigest()==receipt["acceptance_pins"][seat]
                      and result["checkpoint"]==cp and result["ids"]==ids)
                if proofs is None:proofs=result["receipts"]
                check(proofs==result["receipts"] and len(proofs)==1)
            chunk=dict(chunk,height=head.height,previous=prior["cid"],
                       seals=add(seal),receipts=add(proofs))
        chunk["checkpoints"]=add(cp)
        entry=dict(prior,cid=add(chunk),height=head.height,ids=ids,tip=head.tip)
        feed=encode(dict(schema="node-native-feed-2",entries=[entry]))
        self.window.guard()
        check(self.deliver(feed,changes) is True)
        self.window.guard()
        self.entry=entry
        self.objects=changes if not self.ready else {**self.objects,**changes}
        self.ids.update(ids)
        self.ready=True
        return True


def send(stream,feed,changes):
    header=encode(dict(feed=parse(feed),objects=sorted(changes)))
    stream.write(header)
    for cid in sorted(changes):
        check(raw_cid(changes[cid])==cid)
        stream.write(changes[cid])
    return stream.read(64)==sha256(header).hexdigest().encode()


class PublicView:
    def __init__(self):
        self.value=None
    def snapshot(self):
        check(self.value is not None)
        return self.value
    def receive(self,stream):
        header=stream.read(16384)
        body=parse(header)
        check(set(body)=={"feed","objects"})
        names=body["objects"]
        check(names==sorted(set(names)) and 0<len(names)<=22)
        objects={} if self.value is None else self.value[1].copy()
        for cid in names:
            raw=stream.read(1048576)
            check(raw_cid(raw)==cid)
            objects[cid]=raw
        feed=body["feed"]
        entry,=feed["entries"]
        chunk=parse(objects[entry["cid"]])
        check(entry["height"]==chunk["height"] and feed["schema"]=="node-native-feed-2")
        if self.value is None:
            check(entry["height"]==5)
        else:
            parent,=parse(self.value[0])["entries"]
            check(entry["height"]==parent["height"]+1 and chunk["previous"]==parent["cid"]
                  and entry["chain"]==parent["chain"])
        check(all(chunk[k] in objects for k in ("profile","receipts","seals","checkpoints")))
        self.value=(encode(feed),objects)
        stream.write(sha256(header).hexdigest().encode())
