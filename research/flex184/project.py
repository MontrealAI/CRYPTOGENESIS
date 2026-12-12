"""One-shot TEST intent projection. No node or validator keys are imported."""
from dataclasses import dataclass
from common import (LIB, ComponentCrypto, StandardNativeLedger, native, rotating,
                    schedule, check, c, ledger, pin)
from cryptogenesis import wallet
from qualification.unified_rules import Routes
from sovereign_compute import native as compute
from repro import ACCOUNTS


@dataclass(frozen=True)
class Handle:
    role: str
    algorithm: str
    public_key: str


class FixtureCrypto(ComponentCrypto):
    """Supply public handles for the first n wallets in cam.fixture (the roles)."""
    def __init__(self, policies, approve):
        super().__init__(LIB)
        self.pending = iter(Handle(r,a,policies[r]['keys'][a])
                            for r in policies for a in ledger.PQ_ONLY_ALGORITHMS)
        self.approve = approve

    def generate(self, algorithm):
        handle = next(self.pending, None)
        if handle is None:
            return super().generate(algorithm)
        check(handle.algorithm == algorithm,'fixture order')
        return handle

    def sign(self, key, message):
        if isinstance(key,Handle):
            return self.approve(key.role, key.algorithm, message.decode('ascii'))
        return super().sign(key,message)


def material(p, policies, approve, work):
    n,k = p['n'],p['committee']
    names = native.names(n)
    gov = [f'governor-{i}' for i in range(4)]
    if k == n:
        crypto = ComponentCrypto(LIB)
        keys = {a:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for a in (*ACCOUNTS,*gov)}
        pub = {a:ledger.make_policy(key.values()) for a,key in keys.items()}
        g = ledger.make_genesis({a:dict(policy=pub[a],balance=100000) for a in ACCOUNTS}, policies,
                pq_only=True,validator_replacement=True,native_rounds=True,sustained_rounds=True,
                validator_capacity=ledger.COMPONENT_TEST_PROFILE, native_asset=dict(symbol='TEST',decimals=0),
                governors={a:pub[a] for a in gov},native_fees=dict(collector='collector',transfer=2,registration=5),
                native_compute=dict(profile=compute.PROFILE,base_fee=2,fuel_price=1))
        return (StandardNativeLedger(g,crypto),keys), None
    from qualification import committee_rotation_campaign as cam
    lab = cam.lab_transport(work/'transport',cam.reserve(names))
    tls = cam.CommitteeTestTransport(lab.endpoints,lab.allowed_clients)
    crypto = FixtureCrypto(policies,approve)
    g,keys,pub,ev,records,registry = cam.fixture(crypto,tls,tuple(names[:4]),incremental_payees=True,
                      committee_size=k,eligibility_rules=cam.election.SINGLE_POOL_COVERAGE)
    check({r:pub[r] for r in names} == policies, 'signer policy mismatch')
    del g['accounts']['fees']
    for a in ACCOUNTS:
        if a not in keys:
            keys[a] = wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
        g['accounts'][a] = dict(policy=ledger.make_policy(keys[a].values()),balance=100000)
    g['native_fees'] = dict(collector='collector',transfer=2,registration=5)
    g['native_compute'] = dict(profile=compute.PROFILE,base_fee=2,fuel_price=1)
    return (StandardNativeLedger(g,crypto),keys,pub,ev,records,registry),tls


def project(root,p,rows,policies,approve):
    """Only block commitments and public transactions survive projection."""
    ctx,tls = material(p,policies,approve,root)
    parent = ctx[0]
    c.write(root/'genesis',parent.genesis)
    def stage(chain, tx):
        if tls:
            tls.check_intent(chain,tx)
        body = chain.prepare_block([tx])
        rules = Routes(chain,[body],prepared_timeouts=True)
        child,rec = chain._preview(body)
        c.write(root/f"intent-{rec['height']}",dict(body=body,anchor=rules.anchor,
                                                  roles=sorted(chain._state['validators'])))
        chain._state, chain._height, chain._tip = child, rec['height'], rec['block_hash']
        chain._proposal_execution = None
        return chain
    if tls:
        ctx = rotating.enroll(ctx,tls,stage)
    for label,data in schedule(p,rows):
        if label=='commit':
            parent = rotating.rotate(parent,ctx,tls,data,stage)
        if label=='work':
            parent = stage(parent,rotating.application(parent,ctx[1],data[1]))
    check(parent.height == len(list(schedule(p,rows))), 'incomplete projection')
