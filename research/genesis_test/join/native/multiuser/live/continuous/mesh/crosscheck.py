"""Adapt JOIN-1 public proofs to the pinned community wallet and NODE engines."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import history, wallet_network
from proof_mirror import publish, raw, require

sys.path.insert(0, str(Path(__file__).resolve().parent/'.vendor'))
import engine
import worker


def observe(pins, doc, rows):
    profile = dict(schema=wallet_network.PROFILE, chain_id=pins['chain'], genesis=doc['genesis'],
                   witness_policy=doc['policy'], witness_pin=pins['pin'], minimum_height=1)
    # These fields already passed anchored native replay. Do not derive trust from a peer.
    pin = wallet_network.profile_pin(profile)
    with TemporaryDirectory() as tmp:
        feed = Path(tmp)
        publish(feed/'profile.json', raw(profile))
        publish(feed/'1.json', raw(doc['checkpoints'][0]))
        try:
            checked, _ = worker.identified(feed, pin, pins['head'])
            legacy = 'profile recognized'
        except ValueError as exc:
            # Do not relax the old gateway's admission policy. Only JOIN-1 can
            # interpret the evolving v4 archive. This adapter has no write path.
            if (str(exc) != 'unsupported Job profile' or
                    doc['genesis'].get('native_compute', {}).get('profile') !=
                    'sovereign-native-compute-valueless-v4'):
                raise
            legacy = 'refused v4'
            checked = profile
    observer = engine.Node(None, dict(profile=checked, pin=pin, first=pins['head']))
    head = doc['checkpoints'][-1]
    tip, keys = observer.authenticate(head, archived=True)
    history._observes_history(keys)(observer.chain, None)
    for i, (cp, seal, row) in enumerate(zip(doc['checkpoints'], doc['seals'], rows, strict=True), 1):
        observer.advance(i, cp, seal, keys)
        require(observer.chain.tip == row['receipt']['block_hash'] and
                all(observer.seen[tx] == i for tx in row['ids']), 'Observer divergence')
    observer.finish(head, tip)
    return pin, observer.moves, legacy
