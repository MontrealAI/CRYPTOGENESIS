"""Exercise public read paths against disposable witness policies and actual native seals."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis import archive, history, history_renewal, ledger, public_explorer, sdk, wallet
from cryptogenesis.codec import digest
from qualification import proof_components as proofs
from qualification.checkpoint_sync import page_name, publish, restore_ledger, state_head
from qualification.component_consensus import ComponentCrypto
from qualification.consensus_scale_ramp import checkpoint, source_identity
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger

public, expected, provider = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
pin = wallet.read_json(public / 'public-pins.json')
assert digest('test-federation-checkpoints-v1', pin) == expected
now = int(time())
results = []
for slot in (0, 1):
    folder = public / f'domain-{slot:04}'
    target = pin['cuts']['terminal']['checkpoints'][slot]
    genesis = wallet.read_json(folder / 'genesis.json')
    backend = ComponentCrypto(provider)
    chain = StandardNativeLedger(genesis, backend)
    with TemporaryDirectory(prefix='verified-test-custody-') as temp:
        root = Path(temp)
        bodies = []
        for height in range(1, target['height'] + 1):
            proof = proofs.load(folder / 'seals' / f'{height:08}', 'seal', proofs.anchor(chain))['seal']
            wallet.write_json(root / f'{height:08}.json', proof)
            chain = verify_certified(chain, proof)
            bodies.append(proof['native_block'])
        assert checkpoint(chain) == target
        policy, fixture_keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, backend)
        policy_pin = history.policy_digest(policy)
        plain = root / 'archive.jsonl'
        archive.write_archive(plain, genesis, bodies)
        statement = history.create_statement(plain, policy, policy_pin, expected_tip=chain.tip,
                                             issued_at=now, valid_until=now + 900, backend=backend)
        witness = history.assemble([history._sign(name, secret, statement, policy, backend)
                                   for name, secret in list(fixture_keys.items())[:policy['witness_threshold']]])
        history_renewal.bootstrap(root / 'trust', plain, policy, policy_pin, witness, at_unix=now)
        explorer = public_explorer.snapshot(folder / 'genesis.json', root / 'trust', now=now, seals=root)
        assert explorer['supply_buckets_base_units'] == sdk.native_supply(chain)
        assert explorer['state_root'] == chain.state_commitment()
        assert all(explorer['supply'] in public_explorer.render(explorer, lang) for lang in ('en', 'fr'))
        manifest = publish(chain, root / 'state')
        restored, _ = restore_ledger(genesis, chain.chain_id, policy, policy_pin, witness, manifest,
                                     lambda part: wallet.read_json(root / 'state' / 'pages' / page_name(part)),
                                     at_unix=now, backend=backend)
        assert state_head(chain) == state_head(restored) and sdk.native_supply(chain) == sdk.native_supply(restored)
        results.append({'domain': slot, 'checkpoint': state_head(restored), 'local_supply': explorer['supply'],
                        'bilingual_public_render': True, 'authenticated_public_state_restoration': True})
source, tree = source_identity()
print(json.dumps({'source': source,'tree': tree,'pin': expected,'witness_scope':'disposable local TEST fixture',
                  'domains': results},sort_keys=True,indent=2))
