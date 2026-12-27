"""Cross-check the private H3 manifest against native proof and original seats.
Archive verification alone never permits a retry or establishes current disks.
"""
from hashlib import sha256
from fresh_h45_provider import H3,SEATS,GENESIS,RUNTIME,digest,pin
from fresh_h45_receipts import check_floor,need
from fresh_h45_preflight_inputs import REVIEW
from cryptogenesis.submission import transaction_id

def archived(funded,manifest,receipts,manifest_pin):
    head=check_floor(funded)
    need(digest(manifest)==manifest_pin and set(manifest)=={"height","tip","id","checkpoint","verified_seats"}
         and set(receipts)==set(SEATS)==set(manifest["verified_seats"]))
    tx,=funded["seal"]["native_block"]["body"]["transactions"]
    common=dict(height=3,tip=H3,id=transaction_id(tx),checkpoint=digest(funded["retained"]))
    need(all(manifest[k]==v for k,v in common.items()))
    for seat,row in receipts.items():
        need(digest(row)==manifest["verified_seats"][seat] and pin(row["native_receipt"])
             and row==dict(common,seat=seat,state=head.state_commitment(),pending=[],
                           native_receipt=row["native_receipt"]))
    need(len({r["native_receipt"] for r in receipts.values()})==1)
    return dict(archived=4,height=3,activation=False)


def expectations(funded,review,index,index_pin,devices):
    """Use independent historical material, never values supplied by a diagnostic."""
    from field_driver import read_review
    from payment_boot_delivery import decode
    head=check_floor(funded)
    need(sha256(index).hexdigest()==index_pin and sha256(review.read_bytes()).hexdigest()==REVIEW)
    manifest,genesis,policy,roster=read_review(review,REVIEW)
    profile=funded["profile"]
    need(genesis==head.genesis and policy==profile["policy"] and digest(genesis)==GENESIS
         and manifest["chain_id"]==head.chain_id and manifest["witness_policy_pin"]==profile["pin"])
    reviewed=decode(index)
    need(reviewed["height"]==3 and reviewed["activation"] is False and
         set(roster)==set(SEATS)|{"sponsor","witness-1","witness-2","witness-3"}
         and set(manifest["seat_bindings"])==set(SEATS)==set(reviewed["seats"])==set(devices)
         and len(set(devices.values()))==4 and all(pin(x) for x in devices.values()))
    result={}
    for n in SEATS:
        identity=digest(roster[n])
        binding=digest(dict(runtime=RUNTIME,seat=n,profile=digest(profile),identity=identity))
        approval=digest(dict(schema="community-test-seat/1",decision="FOUNDER-APPROVED-PRIVATE-TEST",
               seat=n,runtime=RUNTIME,binding=binding,mode="restore",
               capacity=genesis["validator_capacity"],genesis_sha256=GENESIS,
               chain_id=head.chain_id,policy_pin=profile["pin"]))
        row=reviewed["seats"][n]
        need(row["binding"]==binding==manifest["seat_bindings"][n]
             and row["expected_existing_approval_sha256"]==approval)
        result[n]=dict(device=devices[n],package_sha256=GENESIS,review_sha256=REVIEW,identity=identity,
                       profile=digest(profile),binding=binding,chain=head.chain_id,approval_sha256=approval,
                       tip=H3,state=head.state_commitment(),stored_floor=digest(funded["retained"]))
    return result
