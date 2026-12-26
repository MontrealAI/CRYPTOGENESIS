"""Derive the four expected original rows before opening any live seat stream."""
from fresh_h45_provider import H3,GENESIS,SEATS,RUNTIME,digest,pin
from fresh_h45_receipts import check_floor,need
from fresh_h45_preflight_inputs import REVIEW
from fresh_h45_link import fingerprint
from payment_h4_report_barrier import EXPECTED
from io import BytesIO
import json,zipfile


def original(funded,index_bytes,index_pin,review,devices):
    head=check_floor(funded)
    need(fingerprint(index_bytes)==index_pin and fingerprint(review)==REVIEW
         and set(devices)==set(SEATS) and len(set(devices.values()))==4)
    index=json.loads(index_bytes)
    need(index['height']==3 and index['activation'] is False and set(index['seats'])==set(SEATS))
    with zipfile.ZipFile(BytesIO(review)) as z:
        roster=json.loads(z.read('public-role-policies.json'))
    profile=digest(funded['profile'])
    state=head.state_commitment()
    retained=digest(funded['retained'])
    rows={}
    for seat in SEATS:
        identity=digest(roster[seat])
        binding=digest(dict(runtime=RUNTIME,seat=seat,profile=profile,identity=identity))
        record=index['seats'][seat]
        approval=record['expected_existing_approval_sha256']
        need(binding==record['binding'] and pin(approval) and pin(devices[seat]))
        rows[seat]=dict(device=devices[seat],package_sha256=GENESIS,review_sha256=REVIEW,
                        identity=identity,profile=profile,binding=binding,chain=head.chain_id,
                        approval_sha256=approval,tip=H3,state=state,stored_floor=retained)
        need(set(rows[seat])==EXPECTED)
    for field in ('identity','binding','approval_sha256'):
        need(len({r[field] for r in rows.values()})==4)
    return rows,digest(rows)
