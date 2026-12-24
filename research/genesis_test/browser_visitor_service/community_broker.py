"""Duplex proof and submission connection over dedicated authenticated stdio."""
from hashlib import sha256
from types import SimpleNamespace
import re
from community_h5_policy import check,pin,TIP,WITNESS
from community_publication import PublicView,send,encode,parse
from community_public_relay import VisitorRelay
from public_visitor_application import CommunityVisitorApplication
from community_public_render import render

def distribute(stream,feed,changes):
    stream.write(b"stage")
    return send(stream,feed,changes)

def control(stream,coordinator,window):
    """Start after connect returns, including the independent owner confirmation."""
    def commit():
        window.guard()
        check(coordinator.state=="ready")
        stream.write(encode(dict(height=coordinator.head.height,tip=coordinator.head.tip)))
    commit()
    while True:
        window.guard()
        kind=stream.read(8).decode("ascii")
        check(kind in ("status","grant","pay"))
        wire=stream.read(131072)
        window.guard()
        check(coordinator.state=="ready")
        try:
            if kind=="status":
                check(re.fullmatch(b"[a-f0-9]{64}",wire))
                result=coordinator.lookup(wire.decode("ascii"))
            else:
                result=coordinator.transact(kind,wire)
        except (ValueError,KeyError,TypeError,IndexError,OverflowError,RecursionError):
            # Never treat an uncertain dispatch as an admission refusal.
            check(coordinator.state=="ready")
            window.guard()
            stream.write(b"refused")
            continue
        window.guard()
        stream.write(b"reply")
        commit()
        stream.write(encode(result))

class Edge:
    def __init__(self,stream,protected):
        self.stream,self.protected=stream,protected
        self.live=None
        self.failed=False

    def active(self):
        return not self.failed and self.protected() is True

    def confirm(self,view):
        body,=parse(view.snapshot()[0])["entries"]
        check(self.active() and parse(self.stream.read(1024))==
              dict(height=body["height"],tip=body["tip"]))
        self.live=view
        return body

    def initialize(self):
        check(self.live is None and self.active() and self.stream.read(8)==b"stage")
        view=PublicView()
        view.receive(self.stream)
        entry=self.confirm(view)
        check(entry["height"]==5 and pin(entry["tip"])==TIP)
        return entry

    def head(self):
        entry,=parse(self.live.snapshot()[0])["entries"]
        return SimpleNamespace(height=entry["height"],tip=entry["tip"])

    def exchange(self,kind,wire):
        check(self.active() and self.live is not None)
        try:
            self.stream.write(kind.encode("ascii"))
            self.stream.write(wire)
            tag=self.stream.read(8)
            staged=PublicView()
            staged.value=self.live.snapshot()
            if tag==b"stage":
                check(kind!="status")
                staged.receive(self.stream)
                tag=self.stream.read(8)
                check(tag==b"reply")
            if tag!=b"refused":
                check(tag==b"reply")
                self.confirm(staged)
                return self.stream.read(512)
        except BaseException:
            self.failed=True
            self.stream.close()
            raise
        raise ValueError("visitor request refused")

    def application(self,root,modules,module_pin,ip,room,admit_budget):
        entry=self.initialize()
        objects=self.live.snapshot()[1]
        checkpoint=parse(objects[parse(objects[entry["cid"]])["checkpoints"]])
        profile=parse(objects[parse(objects[entry["cid"]])["profile"]])
        check(pin(profile["pin"])==WITNESS)
        floor=dict(chain=entry["chain"],height=5,head=pin(checkpoint),tip=entry["tip"],
                   cid=entry["cid"],pin=profile["pin"])
        doc,assets=render(root,modules,module_pin,ip,room,floor)
        relay=VisitorRelay(entry["chain"],verified_head=self.head,protected=self.active,
                           exchange=self.exchange,admit_budget=admit_budget)
        app=CommunityVisitorApplication(profile=doc,expected_profile_sha256=pin(doc),
            assets=assets,admission=relay,snapshot=lambda:self.live.snapshot(),enabled=True)
        app._feed()
        return app
