"""Community 00001 public starter authorization. No listener or signer."""
from hashlib import sha256
import json

PROFILE = "community-00001-public-h5-v1"
CHAIN = "0c8e751c2e9bd79be58962cca8a7248a8397a2a3e5f3fd33331df40a583de566"
WITNESS = "1dfbfed4a49a363ccc0e7f4f4c62a7936dc921220b071916851fa816599aabd2"
TIP = "063a989b7442b83786aed3106572842b2a8250d82513b46b974bb442f3153e07"
SPONSOR = "f106d0db2a2e1c5ba648c33c4ecbd11bde37c19f14fc9d4b6fa4b9ba7c21fe22"
ROOT = "4bbfe5bf3f96430af885c95c066b8d3ccad68f60670f487a0ba3922deed6ac13"

def check(ok):
    if not ok:
        raise ValueError("Community 00001 public scope refused")

def pin(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def scope_for(chain, tip, witness):
    check(pin(chain)==CHAIN and pin(tip)==TIP and pin(witness)==WITNESS)
    return dict(profile=PROFILE,chain=chain,floor_height=5,floor_tip=tip,
                sponsor_policy_sha256=SPONSOR,witness_policy_pin=witness,ttl_blocks=12,
                tranche=dict(sponsor="sponsor",amount=25,fee=14,first_nonce=2,
                             max_grants=100,reserve=5671))

def capacity(nonce,balance):
    check(type(nonce) is int and type(balance) is int and 2<=nonce<=102)
    used=nonce-2
    check(balance>=9571-39*used and balance<=10000)
    return 100-used

def validate_head(head):
    accounts=head.state["accounts"]
    sponsor=accounts["sponsor"]
    check(pin(head.chain_id)==CHAIN and head.height>=5 and
          pin(sponsor["policy"])==SPONSOR and
          sum(a["balance"] for a in accounts.values())==10000)
    if head.height==5:
        check(pin(head.tip)==TIP and pin(head.state_commitment())==ROOT and
              sponsor["nonce"]==2 and sponsor["balance"]==9571)
    return capacity(sponsor["nonce"],sponsor["balance"])
