"""Compare five separately supplied public policies with the proposed TEST profile.
No network, wallet, secret, signing, operator identity or authority is needed or inferred.
"""
import argparse
from hashlib import sha256
from pathlib import Path

from cryptogenesis import browser_access, codec, history, ledger, wallet, wallet_network
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check(profile, expected, policies, incoming):
    require(wallet_network.inspect_profile(profile,expected)=='research','TEST profile')
    backend = StandardCrypto()
    chain = StandardNativeLedger(profile['genesis'],backend)
    g = chain.genesis
    active = g['validators']
    require(browser_access.test_network(chain) and g['native_asset']==dict(symbol='TEST',decimals=0)
            and g['validator_membership']=='fixed-cardinality-replacement-v1'
            and len(active)==len(g['governors'])==4 and profile['minimum_height']==1
            and g['native_fees']['transfer']==9 and g['native_fees']['registration']==14
            and {'sponsor','recipient'}<=set(g['accounts']),'pilot profile')
    ledger._identifier(incoming,'incoming')
    require(incoming not in {*active,*g['governors'],*g['accounts'],'governance'}
            and set(policies)=={*active,incoming},'exactly four seats + one new identity')
    used = set(history.validate_policy(profile['witness_policy'],profile['witness_pin'],backend))
    for group in (g['governors'],{n:a['policy'] for n,a in g['accounts'].items()},policies):
        for name,policy in group.items():
            chain._policy(policy,[],1,admitted=chain.active_algorithms)
            keys = policy['keys']
            require(set(keys)==set(ledger.PQ_ONLY_ALGORITHMS) and policy['threshold']==2 and
                    not used.intersection(keys.values()),'distinct dual-family policies')
            used.update(keys.values())
    require(all(policies[n]==p for n,p in active.items()),'operator public policy mismatch')
    return {name:sha256(codec.canonical(p)+b'\n').hexdigest() for name,p in policies.items()}


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('profile',type=Path)
    p.add_argument('profile_pin')
    p.add_argument('incoming')
    p.add_argument('--policy',nargs=3,action='append',required=True,metavar=('NAME','PUBLIC_FILE','SHA256'))
    args = p.parse_args()
    public = {}
    for name,file,pin in args.policy:
        raw = Path(file).read_bytes()
        require(name not in public and sha256(raw).hexdigest()==pin,'operator policy file')
        policy = codec.loads(raw)
        require(raw==codec.canonical(policy)+b'\n','noncanonical operator file')
        public[name] = policy
    pins = check(wallet.read_json(args.profile),args.profile_pin,public,args.incoming)
    print('TEST · public policies only / politiques publiques seulement')
    for name in sorted(pins):
        print('standby' if name==args.incoming else 'active',name,pins[name])
