"""Signed isolated C1 derivative. The hypothetical parameters are NOT proposed launch values."""
from engine import *
from prospective_policy import screen,verified_progress
EXPERIMENT={"designation":"voluntary-optional demonstration only","R0_atoms":6000,"H":1,
            "optional_refs":["ECO"],"other_refs":"not classified optional by this fixture",
            "funding":"existing C1 synthetic fixture only"}
class ExperimentChain(Chain):
    def _apply(self,s,item,h):
        b=item['body']; p=s['potential'];a=b.get('action')
        if a=='reserve':
            ref=b['payload']['ref']
            purpose=PURPOSE.get(ref)
            # Capture pre-state. The original native path independently verifies authority,
            # procurement book, escrow, limits and authenticated approval before this extra veto.
            prior=deepcopy(p)
            super()._apply(s,item,h)
            if ref in EXPERIMENT['optional_refs']:
                q=verified_progress(prior['progress'],delivery('AB'))
                amount=terms(ref)['winner']['atoms']
                outcome,cap=screen(amount=amount,purpose=purpose,classification='voluntary-optional',
                   progress=q,base=EXPERIMENT['R0_atoms'],half_life=EXPERIMENT['H'],
                   issued=prior['issued'][purpose],reserved=prior['reserved'][purpose],
                   purpose_cap=CAP[purpose],lifetime_used=OPEN+sum(prior['issued'].values())+sum(prior['reserved'].values()),
                   lifetime_cap=10**18,baseline_valid=True,secured=True)
                require(outcome=='baseline-governed','TEST optional prospective ceiling')
            return
        # Measure has no monetary effect; neither settlement nor previously reserved
        # amounts can be repriced by the optional rule.
        return super()._apply(s,item,h)
class ExperimentReplica(Replica):
    _ledger_type=ExperimentChain
