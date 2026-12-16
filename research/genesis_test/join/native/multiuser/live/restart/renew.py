# Loaded only by the private synthetic witness worker after fixture_recovery.py.
private_dispatch = dispatch


def dispatch(name, op, *args):
    if name!='gov' or op!='renew_confirmed_tip':
        return private_dispatch(name,op,*args)
    council=fixtures[name]
    current=council.current
    if args!=(current.tip,) or not browser_access.test_network(current):
        raise ValueError('Unrecognized TEST tip')
    policy=council.wp
    now=int(time.time())
    statement=dict(schema=history.STATEMENT,chain_id=current.chain_id,
                   policy_digest=history.policy_digest(policy),policy_version=policy['version'],
                   height=current.height,block_id=current.tip,state_root=current.state_commitment(),
                   issued_at=now,valid_until=now+policy['maximum_age_seconds'])
    names=list(council.wk)[:policy['witness_threshold']]
    return history.assemble([history._sign(n,council.wk[n],statement,policy,c) for n in names])
