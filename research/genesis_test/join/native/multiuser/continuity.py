"""Signer-free inventory and continuity check. Offline authority is never a live route."""
import argparse,json,time
from pathlib import Path
import port
from cryptogenesis import history
from inspect_chain import require,raw_cid

def inspect(data, bootstrap, *, prior=None,now=None):
    now=int(time.time()) if now is None else now
    require(bootstrap["chain"]==data["chain"] and bootstrap["pin"]==data["pin"],'wrong authority')
    g=data['genesis']
    require(g['native_asset']['symbol']=='TEST' and g['launch_profile']=='pq-only-valueless-v1'
            and g['round_protocol']=='standard-dual-pq-rounds-v2','unexpected profile')
    h=bootstrap['height']
    require(1<=h<=len(data['seals'])==len(data['checkpoints']),'incomplete')
    require(port.digest(data['checkpoints'][h-1])==bootstrap['head'],'wrong checkpoint')
    if prior is not None:
        k=prior['height']
        require(h<=k<=len(data['seals']),'retained height rollback')
        old=history.retained_anchor(data['checkpoints'][k-1]['statement'])
        require(old==prior,'retained checkpoint is missing or conflicting')
    chain,latest,rows=port.replay(data,False,recover=True)
    require(rows[h-1]['receipt']['block_hash']==bootstrap['tip'],'conflicting bootstrap')
    cp=data['checkpoints'][-1]
    deadline=cp['statement']['valid_until']
    try:
        checked,_=history.authenticate(data['policy'],bootstrap['pin'],cp,at_unix=now,
                                       minimum_height=chain.height,previous=prior,backend=port.c)
        require(checked==latest,'authority changed during replay')
        freshness='within signed validity interval'
    except history.HistoryError:
        # Historical replay already checked every endorsement at issuance.
        if now>=deadline:freshness='expired'
        elif now<latest['issued_at']:freshness='future'
        else:raise
    admitted=chain.compute_config()
    progression=g.get('valueless_profile_progression',{})
    active=[r['stage'] for r in chain.state.get('profile_reviews',[])]
    compute='active' if admitted else 'staged' if 'compute' in progression else 'absent'
    return dict(anchor=latest,valid_until=deadline,verification_time=now,freshness=freshness,
                history='verified',latest_live_head='unknown',live_quorum='unobserved',
                action='read only',genesis_sha256=port.digest(g),launch=g['launch_profile'],
                consensus=g['round_protocol'],compute=compute,compute_profile=(admitted or {}).get('profile'),
                stage_policies=sorted(progression),activated=active,
                replacement='validator_membership' in g,expansion=chain.validator_roster_limit is not None,
                capability_registry='evolution_registry' in g,
                outstanding_escrow=sum(j['escrow'] for j in chain.state.get('compute',{}).get('jobs',{}).values()))
def read_raw(path,root):
    left=64<<20
    def get(k):
        nonlocal left
        import re
        require(type(k)==str and re.fullmatch('bafkrei[a-z2-7]{52}',k),'bad CID')
        with (path/k).open('rb') as stream:raw=stream.read(min(1048577,left+1))
        require(0<len(raw)<=min(left,1048576) and raw_cid(raw)==k,'raw block mismatch')
        left-=len(raw)
        return raw.decode()
    m=json.loads(get(root))
    require(m['schema']=='join-native-history-1','manifest')
    keys=('seals','checkpoints','receipts')
    require(all(type(m[k])==list for k in keys) and len(m['seals'])==len(m['checkpoints'])==len(m['receipts']),'incomplete')
    return port.decode_parts(dict(profile=get(m['profile']),**{k:[get(x) for x in m[k]] for k in keys}))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('cid')
    parser.add_argument('trusted_anchor',type=Path)
    parser.add_argument('--prior-report',type=Path)
    a=parser.parse_args()
    prev=json.loads(a.prior_report.read_bytes())['anchor'] if a.prior_report else None
    print(json.dumps(inspect(read_raw(a.raw,a.cid),json.loads(a.trusted_anchor.read_bytes()),prior=prev),indent=2))
