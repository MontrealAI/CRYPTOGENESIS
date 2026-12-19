"""Check one already-committed native block after an interruption.

Read-only evidence review. Supply a previously authenticated native Python
environment. This function never opens a signing store, creates a wallet,
updates a floor, accepts a command or authorizes a restore. The independent
custodian still has to account for the actual signing journal and vote locks.
"""
import hashlib
from cryptogenesis import history
from cryptogenesis.codec import canonical
from qualification.unified_network import verify_certified


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(item):
    return hashlib.sha256(canonical(item)).hexdigest()


def matches(ledger, anchor):
    return (ledger.chain_id, ledger.height, ledger.tip, ledger.state_commitment()) == (
        anchor['chain_id'], anchor['height'], anchor['block_id'], anchor['state_root'])


def inspect_transition(parent, stored, stored_block, policy, pin, floor, retained,
                       seal, checkpoint, *, backend, now):
    """Compare authenticated replay through the old floor to the cold database head."""
    require(digest(retained) == floor, 'wrong retained floor')
    history.require_dual_family_witnesses(policy)
    old, keys = history.authenticate(policy, pin, retained,
        at_unix=retained['statement']['issued_at'], minimum_height=1, backend=backend)
    require(matches(parent, old), 'old witnessed state differs from parent')
    target = old['height'] + 1
    require(stored.height == target, 'only one already committed block can be examined')
    current, fresh_keys = history.authenticate(policy, pin, checkpoint,
        at_unix=now, minimum_height=target, previous=old, backend=backend)
    require(keys == fresh_keys and current['height'] == target, 'incorrect witnessed successor')
    require(matches(stored, current), 'stored block differs from witnessed successor')
    require(canonical(stored_block) == canonical(seal['native_block']), 'stored certificate mismatch')
    canonical(seal, max_bytes=parent.round_envelope_budget)
    history._observes_history(keys, old)(parent, None)
    advanced = verify_certified(parent, seal, witness_keys=keys)
    history._observes_history(keys, current)(advanced, stored_block)
    require(matches(advanced, current), 'transition verification failed')
    return {'scope': 'single committed successor comparison', 'previous': old['height'],
            'stored': target, 'matches': True, 'signer_state_verified': False,
            'floor_written': False, 'restore_authorized': False}
