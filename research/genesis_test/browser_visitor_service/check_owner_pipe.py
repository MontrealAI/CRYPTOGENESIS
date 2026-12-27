"""Offline protocol and interruption checks. No keys or live authority."""
from types import SimpleNamespace
from community_owner_pipe import Client,serve_one,parse,encode
from community_public_coordinator import Coordinator
from threading import Lock

def refuse(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("accepted")

class Link:
    def write(self,data):
        self.frame=data
    def read(self,limit):
        return self.frame

class TestPeer(Link):
    def read(self,limit):
        self.saved=self.frame
        link=Link()
        link.frame=self.frame
        serve_one(link,owner,self.sequence)
        self.frame=link.frame
        self.sequence+=1
        return self.change(self.frame)
    sequence=0
    change=staticmethod(lambda x:x)

calls=[]
window=SimpleNamespace(run="b"*64,stop=100,guard=lambda:10)
owner=SimpleNamespace(window=window,renew=lambda:(calls.append(1),[]))
peer=TestPeer()
client=Client(peer,window)
assert client.ask("renew",{})==dict(checkpoint=None,witness_fragments=[])
saved=peer.saved
peer=Link()
peer.saved=saved
peer.frame=peer.saved
refuse(lambda:serve_one(peer,owner,1))
for k,v in (("run","c"*64),("stop",99),("sequence",False),("op","sign")):
    req=parse(peer.saved)
    req["context"][k]=v
    peer.frame=encode(req)
    refuse(lambda:serve_one(peer,owner,0))
assert calls==[1]
for k in ("hash","context"):
    peer=TestPeer()
    def change(raw):
        reply=parse(raw)
        if k=="hash": reply[k]="a"*64
        else: reply[k]["sequence"]=False
        return encode(reply)
    peer.change=change
    client=Client(peer,window)
    refuse(lambda:client.ask("renew",{}))
    refuse(lambda:client.ask("renew",{}))
assert len(calls)==3
print("PASS context, sequence, replay, altered response and retry refusal")
c=Coordinator.__new__(Coordinator)
c.lock=Lock()
c.state="ready"
c.head=None
c.owner=SimpleNamespace(window=window,ask=lambda *args: (_ for _ in ()).throw(ValueError("lost")))
c.screen=lambda *args:False
wire=encode(dict(body=dict(kind="transfer")))
refuse(lambda:c.transact("pay",wire))
assert c.state=="ready"
c.screen=lambda *args:True
refuse(lambda:c.transact("pay",wire))
assert c.state=="hold"
refuse(lambda:c.transact("pay",wire))
print("PASS screening refusal remains ready, lost owner response holds")
