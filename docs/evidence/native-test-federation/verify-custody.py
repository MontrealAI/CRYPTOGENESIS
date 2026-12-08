"""Read verified public TEST histories through the production custody and state validators."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from cryptogenesis import native_federation, sdk, wallet
from cryptogenesis.codec import digest
from qualification import proof_components as proofs
from qualification.checkpoint_sync import _validate_state
from qualification.component_consensus import ComponentCrypto
from qualification.consensus_scale_ramp import checkpoint, source_identity
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger

public = Path(sys.argv[1]).resolve(strict=True)
expected = sys.argv[2]
provider = Path(sys.argv[3]).resolve(strict=True)
pin = wallet.read_json(public / 'public-pins.json')
assert digest('test-federation-checkpoints-v1', pin) == expected
chains, rows = [], []
for slot, terminal in enumerate(pin['cuts']['terminal']['checkpoints']):
    folder = public / f'domain-{slot:04}'
    genesis = wallet.read_json(folder / 'genesis.json')
    chain = initial = StandardNativeLedger(genesis, ComponentCrypto(provider))
    for height in range(1, terminal['height'] + 1):
        seal = proofs.load(folder / 'seals' / f'{height:08}', 'seal', proofs.anchor(chain))['seal']
        chain = verify_certified(chain, seal)
    assert checkpoint(chain) == terminal
    state = chain.state
    _validate_state(initial, state, chain.height)
    supply = sdk.native_supply(chain)
    chains.append(chain)
    rows.append({'domain': slot, 'balances': supply, 'certified_checkpoint': terminal})
total = native_federation.reconcile(chains, pin['registry'])
assert sum(int(row['balances']['total']) for row in rows) == total['spendable'] + total['application_escrow']
source, tree = source_identity()
result = {
    'source': source, 'tree': tree, 'public_pin': expected, 'certificates': sum(chain.height for chain in chains),
    'validated_domain_checkpoints': len(rows), 'global_conservation': total, 'local_readbacks': rows,
    'libcrypto_sha256': sha256(provider.read_bytes()).hexdigest(),
}
print(json.dumps(result, sort_keys=True, indent=2))
