"""Rebuild the certified TEST registry and first draw without any signer."""
import json
import os
from pathlib import Path
import sys
from qualification import committee_rotation_campaign as c

sys.path.insert(0,str(Path(__file__).resolve().parent))
import ladder_index

PIN = '1fedd2b242ccef6943f75cc1497e27fabe0d0fda79293e807abc4fb412ea428c'


def audit(root):
    ladder_index.index(root,PIN)
    stage = root/'stage-250'
    native = stage/'native'
    genesis = c.wallet.read_json(native/'genesis.json')
    pre = c.wallet.read_json(native/'rotation-preflight.json')
    chain = c.StandardNativeLedger(genesis,c.ComponentCrypto(Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO'])))
    state = chain._state
    reg = c.ValidatorRegistry()
    for role,policy in state['validators'].items():
        reg = reg.add(c.registry_governance.member_record(
            role,policy,genesis['validator_committee_handoff']['founding_operators'][role],
            state[c.dynamic_roster_policy.FIELD][c.dynamic_roster_policy.OPERATORS][role],
            state['validator_payees'][role]))
    assert reg.summary == state[c.election.FIELD]['registry']
    count = 0
    with (native/'local-runtime-samples.jsonl').open() as stream:
        for h,line in enumerate(stream,1):
            scope = c.proof_components.anchor(chain)
            seal = c.proof_components.load(native/'seals'/f'{h:08}', 'seal', scope)['seal']
            chain = c.verify_certified(chain,seal)
            block = seal['native_block']
            item, = block['body']['transactions']
            change = item['body']['payload'].get('change',{})
            if change.get('kind') == c.registry_governance.REGISTER:
                reg = reg.add(c.registry_governance.member_record(
                    change['role'],change['signing_policy'],change['operator'],
                    change['operator_evidence'],change['payee']))
            assert reg.summary == chain._state[c.election.FIELD]['registry']
            sample = json.loads(line)
            assert h == sample['height'] == chain.height and chain.tip == sample['tip']
            roles = sample['runtimes']
            pids = {k:v['pid'] for k,v in roles.items()}
            if h == 1:
                stable = pids
            assert stable == pids and len(set(pids.values())) == 250 and sorted(roles) == pre['eligible']
            assert all((v['height'],v['tip'],v['active']) ==
                       (h,chain.tip,role in chain._state['validators']) for role,v in roles.items())
            count += len(roles)
    assert chain.height == 493 and len(list((native/'seals').iterdir())) == 493
    state = chain._state
    chosen = state[c.election.FIELD]['pending_entropy']
    excluded = c.election.exclusions(chain,state,1)
    ranks = c.committee_ordinals(reg.summary,5,chain_id=chain.chain_id,parent=chosen['parent'],
            policy=chosen['policy'],epoch=1,seed=chosen['seed'],excluded=excluded,
            priority=c.election.outstanding(chain,state,1))
    drawn = [reg.prove(rank)['member']['role'] for rank in ranks]
    outgoing = sorted(state['validators'])
    first = pre['rotations'][0]
    assert (chain.chain_id,sorted(drawn),outgoing,494) == (
        pre['chain_id'],first['incoming'],first['outgoing'],first['height'])
    return dict(status='HOLD',height=chain.height,tip=chain.tip,inventory=PIN,positions=count,
                signer_free=True,registry=reg.summary,quorum=chain.quorum,order=drawn,ranks=list(ranks),
                roles=roles,proposal_leader=c.leader(tuple(outgoing),0,494),outgoing=outgoing,
                application=sorted(block['certificate']),prevote=sorted(seal['prevotes']['signatures']),
                precommit=sorted(seal['precommits']['signatures']),forecast_only=first['tip'],
                h494=dict(certified=None,applied=None,reported=None,votes=None),
                profile=json.loads((stage/'profile-summary.json').read_bytes()))


if __name__ == '__main__':
    if not sys.flags.isolated or not __debug__:
        raise ValueError('isolated checks required')
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
