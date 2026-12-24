"""Advance only the retained witness proof. Never update a ledger or authorize a session."""
def authenticate(funded, checkpoint, expected, backend):
    from cryptogenesis import history
    from fresh_h45_receipts import check_floor, digest, need
    from fresh_h45_provider import H3, pin
    head=check_floor(funded)
    profile=funded['profile']
    policy=profile['policy']
    history.require_dual_family_witnesses(policy)
    need(pin(expected) and digest(checkpoint)==expected and
         policy['witness_threshold']==2 and len(policy['witnesses'])==3 and
         len(checkpoint['approvals'])==2)
    earlier=funded['retained']
    old,_=history.authenticate(policy,profile['pin'],earlier,backend=backend,
        minimum_height=3,at_unix=earlier['statement']['issued_at'])
    new,_=history.authenticate(policy,profile['pin'],checkpoint,backend=backend,
        minimum_height=3,previous=old,at_unix=checkpoint['statement']['issued_at'])
    need(new['issued_at']>old['issued_at'] and all(a['height']==3 and
         a['block_id']==H3==head.tip and a['state_root']==head.state_commitment()
         for a in (old,new)))
    return new


def advance(inputs,floor,record):
    from cryptogenesis import history
    from cryptogenesis.codec import canonical,loads
    from fresh_h45_recovery import read
    from fresh_h45_receipts import digest,need
    from fresh_h45_link import fingerprint as h
    from fresh_h45_provider import SEATS
    from h3_payment_readback import certified_funded_floor
    from pathlib import Path
    from copy import deepcopy
    need(set(record)=={'path','sha256'})
    raw=read(Path(record['path']),1<<20)
    cp=loads(raw,max_bytes=1<<20)
    need(raw==canonical(cp) and h(raw)==record['sha256'])
    f=inputs['funded']
    backend=inputs['backend']
    anchor=authenticate(f,cp,record['sha256'],backend)
    need(floor['head']==digest(f['retained']) and floor['tip']==f['head'].tip)
    gate=deepcopy(inputs['gate_inputs'])
    proof=gate['proof_bytes']
    owner=loads(proof['witnessed-3.json'],max_bytes=3<<20)
    need(owner['checkpoint']==f['retained'])
    # Re-encode the existing signed approvals, with no signing operation.
    parts=[dict(schema=history.FRAGMENT,witness=k,statement=cp['statement'],signatures=v)
           for k,v in sorted(cp['approvals'].items())]
    need(history.assemble(parts)==cp)
    proof['witnessed-3.json']=canonical(dict(owner,checkpoint=cp,witness_fragments=parts))+b'\n'
    pins=loads(proof['proof-pins.json'])
    pins['owner_proof']=h(proof['witnessed-3.json'])
    proof['proof-pins.json']=canonical(pins)+b'\n'
    verified=certified_funded_floor(proof['public-profile.json'],
        [proof[f'seal-{i}.json'] for i in (1,2,3)],proof['witnessed-3.json'],pins,backend)
    need(verified['anchor']==anchor and verified['grant_account']==f['grant_account']
         and verified['seal']==f['seal'] and verified['retained']==cp)
    verified['prior_checkpoint']=cp
    names=[line.split('  ',1)[1] for line in proof['SHA256SUMS'].decode().splitlines()]
    proof['SHA256SUMS']=''.join(h(proof[n])+'  '+n+'\n' for n in names).encode()
    gate['proof_manifest_sha']=h(proof['SHA256SUMS'])
    index=loads(gate['seat_index_bytes'])
    rows=deepcopy(inputs['expected'])
    need(set(rows)==set(index['seats'])==set(SEATS))
    for seat,row in rows.items():
        need(row['stored_floor']==floor['head'] and row['binding']==index['seats'][seat]['binding'])
        row['stored_floor']=digest(cp)
        plan=dict(schema='community-00001-h3-readback/1',seat=seat,binding=row['binding'],pins=pins)
        index['seats'][seat]['readback_plan_sha256']=h(canonical(plan)+b'\n')
    gate['seat_index_bytes']=canonical(index)+b'\n'
    gate['seat_index_sha']=h(gate['seat_index_bytes'])
    return dict(inputs,funded=verified,gate_inputs=gate,expected=rows,expected_pin=digest(rows)),dict(floor,head=digest(cp))
