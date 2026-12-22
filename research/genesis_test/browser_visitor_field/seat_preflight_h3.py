"""Read-only H3 seat preflight for the payment-only Community TEST field run.

Requires reviewed stock dependencies and a separately authenticated outer
operator to prove seat/volume identity and exclusive ownership. Does not start
a service, renew a witness, or grant authority.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
WAL_SOURCE = "9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70"


def inspect_h3(kit, mount, seat, control, plan_sha):
    sys.path.insert(0, str(HERE))
    import reconcile_guest as stock
    a = stock.load_stock(kit)
    from cryptogenesis import wallet
    from cryptogenesis.codec import canonical, loads
    from field_driver import bounded_file, read_review
    from h3_payment_readback import certified_funded_floor
    from seat_resume_h2 import SEATS, inspect_retained

    if seat not in SEATS or not re.fullmatch(r"[0-9a-f]{64}", plan_sha):
        raise ValueError("an independently pinned H3 seat readback plan is required")
    path = stock.bind_mount(mount, Path(mount) / "community-00001-live", False)
    root = Path(control)

    raw = bounded_file(root / "h3-readback.json", 32768)
    if sha256(raw).hexdigest() != plan_sha:
        raise ValueError("H3 readback plan digest mismatch")
    plan = loads(raw, max_bytes=32768)
    encoded = canonical(plan, max_bytes=32768)
    if (raw not in (encoded, encoded + b"\n")
        or set(plan) != {"schema", "seat", "binding", "pins"}
        or plan["schema"] != "community-00001-h3-readback/1"
        or plan["seat"] != seat or plan["pins"]["genesis"] != stock.GENESIS):
        raise ValueError("wrong exact H3 seat readback plan")

    manifest, genesis, policy, roster = read_review(root / "review.zip", stock.REVIEW)
    profile = a["commission"](roster)
    d = a["digest"]
    identity = d(roster[seat])
    binding = d(dict(runtime=stock.RUNTIME, seat=seat, profile=d(profile), identity=identity))
    if (profile["genesis"] != genesis or profile["policy"] != policy
        or d(genesis) != stock.GENESIS
        or manifest["chain_id"] != profile["chain"]
        or manifest["witness_policy_pin"] != profile["pin"]
        or manifest["seat_bindings"][seat] != binding or plan["binding"] != binding):
        raise ValueError("the authenticated runtime, roster, or seat binding differs")

    cap = a["StandardNativeLedger"](genesis, a["c"]).round_envelope_budget
    seals = [bounded_file(root / f"seal-{n}.json", cap + 1) for n in (1, 2, 3)]
    verified = certified_funded_floor(
        bounded_file(root / "public-profile.json", 262144), seals,
        bounded_file(root / "witnessed-3.json", 3 << 20), plan["pins"], a["c"])
    if verified["profile"] != profile:
        raise ValueError("H3 certified history has the wrong reviewed profile")
    head = verified["head"]
    blocks = []
    for n, raw_seal in enumerate(seals, 1):
        block = loads(raw_seal, max_bytes=cap + 1)["native_block"]
        blocks.append((n, a["ledger"].block_id(block["body"]), canonical(block).decode()))
    # Use only the WAL-aware bytes already qualified on the original seats.
    wal_path = root / "wal.py"
    wal_source = bounded_file(wal_path, 1 << 20)
    if sha256(wal_source).hexdigest() != WAL_SOURCE:
        raise ValueError("unreviewed WAL snapshot reader")
    wal = {"__file__": str(wal_path), "__name__": "pinned_h3_wal_reader"}
    exec(compile(wal_source, str(wal_path), "exec"), wal)
    facts = inspect_retained(
        path, seat, binding=binding, genesis=genesis, chain=head.chain_id,
        blocks=blocks, stored_floor=d(verified["retained"]), snapshot=wal["sql_snapshot"],
        native_encode=canonical, height=3, private_check=wal["private_existing"])
    current_approval = wallet._read_regular(path / "approval.json", private=True, max_bytes=16384)
    expected_approval = dict(
        schema="community-test-seat/1", decision="FOUNDER-APPROVED-PRIVATE-TEST",
        seat=seat, runtime=stock.RUNTIME, binding=binding, mode="restore",
        capacity=genesis["validator_capacity"], genesis_sha256=stock.GENESIS,
        chain_id=profile["chain"], policy_pin=profile["pin"])
    if current_approval != expected_approval:
        raise ValueError("the existing stock restore approval is not exact; retain it unchanged")
    return dict(
        status="verified", authority=False, seat=seat, runtime=stock.RUNTIME,
        package_sha256=stock.GENESIS, review_sha256=stock.REVIEW, identity=identity,
        profile=d(profile), binding=binding, chain=head.chain_id, height=facts["height"],
        approval_sha256=d(current_approval), tip=facts["tip"], state=head.state_commitment(), pending=[],
        stored_floor=facts["stored_floor"], active_round=False,
        runtime_inventory_verified=True, mount_read_only=True)


if __name__ == "__main__":
    try:
        print(json.dumps(inspect_h3(*sys.argv[1:]), sort_keys=True,
                         separators=(",", ":")), flush=True)
    except (KeyError, ValueError, TypeError, OSError, RuntimeError):
        sys.exit("Private H3 readback refused; retain the evidence.")
