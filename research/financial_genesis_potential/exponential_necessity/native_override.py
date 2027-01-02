"""Separate C1 research derivative: fresh scoped ordinary reapproval; no authority extension."""
from derivative import *

def reapproval_terms(ref,progress):
    return dict(ref=ref,terms=digest('order',terms(ref)),benchmark=digest('benchmark-record',progress),
                disposition='ordinary-procurement-fallback-TEST-only')
class OverrideChain(ExperimentChain):
    def _apply(self,s,item,h):
        b=item['body'];m=s['potential'];a=b.get('action');d=b.get('payload',{})
        if a=='optional-reapproval':
            if h>LIMIT and m['phase']=='B':self._end(m,h)
            L._object(item,{'body','approvals'})
            require(canonical(b)==canonical(reqbody(self,a,d)),'predecessor or field mismatch')
            ref=d['ref']
            require(ref in EXPERIMENT['optional_refs'] and ref not in m['claims'] and
                    m['phase'] in ('B','G') and m['progress'] is not None,'no eligible optional reapproval')
            require(d==reapproval_terms(ref,m['progress']),'incorrect reapproval scope')
            require(verified_progress(m['progress'],delivery('AB'))>0,'unproved benchmark')
            require(terms(ref)['winner']['atoms']>__import__('prospective_policy').atom_floor(EXPERIMENT['R0_atoms'],verified_progress(m['progress'],delivery('AB')),EXPERIMENT['H']),'not a cap exception')
            require(not m.get('optional-reapproval'),'one fixture reapproval only')
            roles=['Operator','Supplier','Buyer','F'];groups=[(RS,3)]
            if m['phase']=='B':roles+=['B']
            else:groups+=[(GS,3)]
            self._check(item['approvals'],'act',b,roles,groups)
            m['optional-reapproval']=dict(at=h,scope=d,consumed=False)
            # No reservation, balance, award, escrow or monetary authorization is created.
            return
        if a=='reserve' and d['ref'] in EXPERIMENT['optional_refs']:
            marker=m.get('optional-reapproval')
            if marker and not marker['consumed'] and marker['at']==h-1 and marker['scope']==reapproval_terms(d['ref'],m['progress']):
                # Full original native authority, competitive menu, escrow and capacity checks
                # apply unchanged. Marker only waives experimental optional veto.
                Chain._apply(self,s,item,h)
                m['optional-reapproval']['consumed']=True
                return
        return super()._apply(s,item,h)
class OverrideReplica(Replica):
    _ledger_type=OverrideChain
