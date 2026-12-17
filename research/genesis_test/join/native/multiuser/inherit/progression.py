"""Optional successor rehearsal, installed before commissioning, never on an old chain."""
from cryptogenesis import application_storage as store_rules, evolution_registry as registry, evolution_constitution

class StagedCouncil(Council):
    def __init__(self,members,public):
        super().__init__(members,public)
        # No first-chain block or checkpoint has been issued. Bind the final
        # TEST configuration and regenerate authority for that chain only.
        components={**registry.BASE,store_rules.COMPONENT:store_rules.GENESIS}
        self.reviewers={name:fresh() for name in components}
        self.genesis['evolution_registry']=dict(
            constitution=evolution_constitution.pin(),
            reviewers={name:policy(keys) for name,keys in self.reviewers.items()},
            active={slot:registry.descriptor(implementation,RELEASE,
                dual('join-core-1',[RELEASE,'61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd']),
                dual('join-slot-1',[slot,implementation]),dual('join-laboratory-only-1',[slot,RELEASE]))
                for slot,implementation in components.items()})
        self.current=StandardNativeLedger(self.genesis,c)
        self.wp,self.wk=history_renewal._fixture_policy(self.current.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)

    def grow(self):
        ch=self.current
        spec=ch.state['compute']['storage']
        tx=store_rules.prepare(ch,pages=spec['pages']+1,
            reserved_bytes=spec['reserved_bytes']+state_pages.RECORD_RESERVES['contracts'],
            source=RELEASE,dependencies=dual('join-store-native-1',[RELEASE,store_rules.PROFILE]),
            evidence=dual('join-storage-lab-1',[ch.tip,spec]))
        proof=wallet.sign_message(c,self.reviewers[store_rules.COMPONENT],ledger.proof_message(tx))
        return self.approve(tx,proof)

    def status(self):
        result=super().status()
        result['storage']=self.current.state.get('compute',{}).get('storage')
        return result

prior_registry=dispatch
def dispatch(op,*args):
    global actor
    if op=='council' and actor is None:
        actor=StagedCouncil(*args)
        return actor.profile()
    if op=='grow' and isinstance(actor,StagedCouncil):
        return actor.grow()
    return prior_registry(op,*args)
