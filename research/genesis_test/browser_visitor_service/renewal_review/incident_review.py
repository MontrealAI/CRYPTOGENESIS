"""H5 only. Hosted by the measured controller or owner under its existing lock.

Inputs stay on their respective hosts. An exception means an unresolved
discrepancy. Neither result authorizes submission, clearance or operation.
"""
import json
import os
import re
import stat

from reboot_guard import retained_locked, snapshot
from retained_reconciliation import LAST, START, STOP, historical_match, need


def owner_locked(root, descriptor, archive):
    """Verify the H5 archive and all six pinned owner checkpoints at issuance."""
    from community_h5_policy import scope_for
    from cryptogenesis import history
    from cryptogenesis.crypto import OpenSSLCrypto
    from recover_h5 import recover, replay

    before = snapshot(root)
    profile, rows = recover(archive)
    need(len(rows) == 5)
    replay(profile, rows)
    prior = history.retained_anchor(rows[-1][1]["statement"])
    scope = scope_for(profile["chain"], prior["block_id"], profile["pin"])
    runs, checkpoints = retained_locked(root, descriptor, scope)
    backend = OpenSSLCrypto()
    for i, cp in enumerate(checkpoints):
        issued = cp["statement"]["issued_at"]
        need(issued > prior["issued_at"] and len(cp["approvals"]) == 2)
        anchor, _ = history.authenticate(profile["policy"], profile["pin"], cp,
            at_unix=issued, minimum_height=5, previous=prior, backend=backend)
        need(anchor == dict(prior, issued_at=issued))
        need(START + i*3200 <= issued < START + i*3200 + 3300 < cp["statement"]["valid_until"])
        prior = anchor
    need(snapshot(root) == before)
    return dict(height=5, supply=10000, checkpoint=LAST, historical_reports=len(runs),
                grant_nonce_rows=0, journal_rows=0, reservations=0, browser_dispatch="unknown",
                retry=False, signing=False, stop=STOP)


def _gateway_snapshot(directory, tip):
    need(directory.resolve(strict=True) == directory)
    st = directory.stat()
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and not st.st_mode & 0o077)
    # Require positive evidence of the original restore. An empty or
    # unrelated directory is never evidence of non-admission.
    claim = directory / "public-restore-claimed.json"
    cs = claim.lstat()
    need(stat.S_ISREG(cs.st_mode) and cs.st_nlink == 1 and cs.st_uid == os.getuid()
         and not cs.st_mode & 0o077 and cs.st_size <= 4096)
    expected = dict(height=5, tip=tip)
    need(claim.read_bytes() == json.dumps(expected, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    for p in directory.iterdir():
        match = re.match(r"h([0-9]+)-", p.name)
        need(not match or int(match[1]) <= 5)
    return tuple((s.st_dev, s.st_ino, s.st_ctime_ns) for s in (st, cs))


def gateway_locked(directory, checkpoint, acks, completed, publication, now):
    """Read the original fenced PublicRound directory, never a copied subset."""
    tip = checkpoint["statement"]["block_id"]
    before = _gateway_snapshot(directory, tip)
    result = historical_match(checkpoint, acks, completed, publication, now)
    need(_gateway_snapshot(directory, tip) == before)
    return dict(result, checkpoint=LAST, historical_seats=4, admission_claim="absent",
                browser_dispatch="unknown", retry=False)
