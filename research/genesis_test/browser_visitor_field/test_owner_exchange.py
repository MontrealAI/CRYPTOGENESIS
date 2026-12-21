"""Exact protocol shape fixtures; no credentials, valid signatures, or networking."""
import sys,unittest
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cryptogenesis import history
from cryptogenesis.codec import canonical,loads
from owner_exchange import *
R='1'*64
T='a'*96+':'+'b'*96
U='c'*96+':'+'d'*96
ID='2'*64
wire=lambda x: canonical(x,max_bytes=CAP)+b"\n"
def make_w(height,reqid=None):
    fragments=[dict(schema=history.FRAGMENT,witness=role,statement={"height":height,"block_id":U},
                    signatures={"fixture":"not a real signature"}) for role in ("x","y")]
    return dict(schema="community-00001-owner-proof/1",run_id=R,height=height,tip=U,
        txid=ID if reqid else None,request_id=reqid,checkpoint=history.assemble(fragments),
        witness_fragments=fragments)
def pair(height=3):
    seal={"native_block":{"certificate":{"a":1,"b":2,"c":3},
        "body":{"height":height,"parent_hash":T,"transactions":[{"untrusted-fixture":"placeholder"}]}}}
    blob=wire(seal)
    req=witness_request(R,height,T,ID,blob,loads,canonical)
    return blob,req
class Test(unittest.TestCase):
 def test_h2(self):
    v=make_w(2)
    self.assertEqual(owner_witness(wire(v),R,2,U,loads,canonical),v["checkpoint"])
    with self.assertRaises(ValueError): owner_witness(wire(v),'3'*64,2,U,loads,canonical)
    with self.assertRaises(ValueError): owner_witness(wire({**v,"txid":ID}),R,2,U,loads,canonical)
    for cp in ({**v["checkpoint"],"schema":"wrong"}, {k:x for k,x in v["checkpoint"].items() if k!="schema"}):
      with self.assertRaises(ValueError): owner_witness(wire({**v,"checkpoint":cp}),R,2,U,loads,canonical)
 def test_advance(self):
    for h in (3,4):
      seal,r=pair(h)
      v=make_w(h,r["request_id"])
      self.assertEqual(r["seal_sha256"],sha(seal))
      self.assertEqual(r["request_id"],sha(canonical({k:v for k,v in r.items() if k!="request_id"})))
      internal=owner_witness(wire(v),R,h,U,loads,canonical,request=r,seal_raw=seal)
      self.assertEqual(internal["seal_digest"],sha(seal[:-1]))
      self.assertNotEqual(internal["seal_digest"],r["seal_sha256"])
    with self.assertRaises(ValueError): owner_witness(wire(v),R,h,U,loads,canonical,request=r,seal_raw=seal[:-1])
 def test_swaps(self):
    seal,r=pair()
    v=make_w(3,r["request_id"])
    for bad in ({**v,"run_id":ID},{**v,"tip":T},{**v,"txid":R},{**v,"request_id":R},
                {**v,"height":4},{**v,"witness_fragments":[]},{**v,"extra":"refuse"},
                {**v,"witness_fragments":[{**v["witness_fragments"][0],"signatures":{}},v["witness_fragments"][1]]}):
       with self.assertRaises(ValueError):
          owner_witness(wire(bad),R,3,U,loads,canonical,request=r,seal_raw=seal)
    with self.assertRaises(ValueError):
       owner_witness(b" "+wire(v),R,3,U,loads,canonical,request=r,seal_raw=seal)
 def test_courier(self):
    req=dict(kind="community-test-grant-request-v1",chain=T,floor={"height":2,"tip":U},body={},proof={})
    key=sha(canonical(req))
    req["request_id"]=key
    self.assertEqual(grant_request_id(R,key,wire(req),loads,canonical),{"run_id":R,"request_id":key})
    reply=dict(kind="community-test-grant-signed-v1",chain=T,floor=req["floor"],request_id=key,txid=ID,
               envelope={"no-signatures":True})
    self.assertEqual(grant_response(wire(reply),key,wire(req),loads,canonical),reply)
    for bad in ({**reply,"request_id":R},{**reply,"floor":{"height":1}},{**reply,"extra":True}):
      with self.assertRaises(ValueError): grant_response(wire(bad),key,wire(req),loads,canonical)
unittest.main()
