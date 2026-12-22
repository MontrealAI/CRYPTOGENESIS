"""Local owner witness stage for the one Community TEST H3→H4 payment.

The operator is responsible for the isolated no-swap process, authenticating
the decision and transport, and binding only the two approved local witness
identities before supplying sign_witnesses. No vault, sponsor or payment keys,
transport, gateway, resource startup or spending interface is provided here.
"""
import os
import re
import stat
from hashlib import sha256
from pathlib import Path

from cryptogenesis import history, wallet
from cryptogenesis.codec import canonical
from h3_payment_readback import verified_h3_renewal, verified_h4_for_witness


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def witnessed_payment_once(root, funded, renewed, *, retained_pin, scope, scope_pin,
                            request, seal_raw, backend, clock, verify_window, sign_witnesses):
    """Return the public, verified two-signature response, once per private run.

    The caller must use the transaction ID independently observed at the
    authorized browser receipt boundary, not copy it from the witness request.
    The callback returns public fragments only. Preserve the durable claim if
    signing is interrupted; reconcile, never silently sign a second time.
    """
    root = Path(root)
    meta = root.lstat()
    require(root.is_absolute() and root.resolve(strict=True) == root
            and stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.geteuid()
            and stat.S_IMODE(meta.st_mode) == 0o700, "wrong private owner spool")
    require(set(scope) == {"run_id", "h3_tip", "payment_id", "stop"}
            and sha256(canonical(scope)).hexdigest() == scope_pin
            and all(type(scope[k]) is str and re.fullmatch("[a-f0-9]{64}",scope[k])
                    for k in ("run_id","payment_id")), "unexpected approved payment scope")
    verify_window()
    now = int(clock())
    prof = funded["profile"]
    policy, pin = prof["policy"], prof["pin"]
    anchor, _ = verified_h3_renewal(funded["head"], funded["retained"], renewed,
        tip_pin=scope["h3_tip"], retained_pin=retained_pin,
        witness_policy=policy, witness_pin=pin, backend=backend, now=now, stop=scope["stop"])
    after, seal = verified_h4_for_witness(funded, seal_raw, request, scope["run_id"],
                                        scope["payment_id"], scope["h3_tip"])
    require(now > anchor["issued_at"], "H4 witness must be newer than the H3 renewal")
    verify_window()
    stem = "witness-h4-" + scope["run_id"]
    wallet.write_json(root / (stem + "-claim.json"),
        {"scope": scope_pin, "payment_id": scope["payment_id"], "request_id": request["request_id"]})
    verify_window()
    fragments = sign_witnesses(after, now)
    require(type(fragments) is list and len(fragments) == 2, "not two history witnesses")
    checkpoint = history.assemble(fragments)
    current, keys = history.authenticate(policy, pin, checkpoint, at_unix=int(clock()),
                                          minimum_height=4, previous=anchor, backend=backend)
    require(current["height"] == 4 and current["block_id"] == after.tip
            and current["state_root"] == after.state_commitment()
            and current["issued_at"] == now
            and checkpoint["statement"]["valid_until"] > scope["stop"]
            and len(checkpoint["approvals"]) == 2, "returned proof differs from the exact H4")
    history._observes_history(keys, current)(after, seal["native_block"])
    response = {"schema": "community-00001-next-checkpoint/1", "txid": scope["payment_id"],
        "seal_digest": sha256(canonical(seal,max_bytes=funded["head"].round_envelope_budget)).hexdigest(),
        "checkpoint": checkpoint, "witness_fragments": fragments}
    verify_window()
    wallet.write_json(root / (stem + "-response.json"), response, max_bytes=3 << 20)
    return response
