"""Rehearse the installed TEST operator on retained rotating public histories.

These generated checkpoint signatures share one administrator and cannot admit
a real site. No signer or service is started. The previously measured site
limits apply to an actual observed fault and transfer, never to this control.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from cryptogenesis import ledger, validator_status, wallet
from qualification.federation_rehearsal import inventory
from qualification.guardian_genesis import witnessed_targets
from qualification.unified_network import StandardCrypto
from qualification.validation_transcendence import require


def call(*args, refused=False):
    result = subprocess.run([sys.executable, "-IB", "-m", "cryptogenesis.useful_operator", *args],
                            text=True, capture_output=True, timeout=150)
    require(result.returncode == (2 if refused else 0), "operator response: " + result.stderr[-500:])
    row = json.loads(result.stderr if refused else result.stdout)
    if refused:
        require(row["result"] == "HOLD", "failed preflight must hold")
    else:
        require(row["result"] == "VERIFIED" and row["live_credit"] is row["service_started"] is False,
                "unverified operator step")
    return row


def exercise(root, slot, pool, parent):
    role = pool["exit_role"]
    terminal = pool["checkpoint"]
    directory = root / f"public-{slot}"
    require(inventory(directory) == pool["pin"], "changed public backup")
    read = validator_status.component_reader(directory/"seals", terminal["chain_id"])
    height = pool["exit_height"]-1
    body = read(height)["native_block"]["body"]
    before = dict(height=height, tip=ledger.block_id(body), chain_id=body["chain_id"], state_root=body["state_root"])
    wallet.write_json(parent/"before.json", before)
    shared = ["--role", role, "--evidence", directory]
    check = call("validate", *shared, "--checkpoint", parent/"before.json")
    require(check["cosigned"] and check["eligible"], "missing certified activity before exit")
    policy, pin, old, current, wrong = witnessed_targets(parent, parent, StandardCrypto(), before, terminal)
    signed = [*shared, "--witness-policy", policy, "--witness-pin", pin, "--previous", old]
    destination = parent/"observer"
    refused = call("recover", *signed, "--checkpoint", wrong, "--destination", destination, refused=True)
    require(not destination.exists(), "partial restore published")
    now = monotonic_ns()
    report = call("recover", *signed, "--checkpoint", current, "--destination", destination)
    elapsed = monotonic_ns()-now
    require(report["keyless_restore"] and report["previous_checked"] and report["checkpoint"] == terminal
            and report["witness_anchor"] and report["disjoint_handoffs"] and report["joins"]
            and report["roster_status"] == "retired" and not report["eligible"], "unverified retirement")
    row = report["certified_exit"]
    require(row["before_test"] == row["after_test"] == pool["exit_reward"] > 0, "earned payment changed")
    # A fresh interpreter has only the restored path and the independently retained pin.
    wallet.write_json(parent/"terminal.json", terminal)
    proc = subprocess.check_output([sys.executable, "-IB", "-c",
        "from pathlib import Path; from cryptogenesis import wallet, useful_operator as op; "
        "print(op.check_restore(Path('observer'), wallet.read_json(Path('terminal.json'))))"], cwd=parent)
    require(int(proc) == report["verified_feed_records"] > 0, "reopened feed missing")
    retirement = call("retire", *signed, "--checkpoint", current, "--lang", "fr")
    require(retirement["certified_exit"] == row, "different retirement")
    hold = call("validate", *signed, "--checkpoint", current, refused=True)
    return dict(slot=slot, previous=before, earlier_status=check["roster_status"],
                elapsed_including_start_ns=elapsed, recovered=report, reopened_records=int(proc),
                exit_message=retirement["next_action"], changed_root=refused["detail"],
                retired_validation=hold["detail"], fixture_policy_digest=pin)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    raw = args.receipt.read_bytes()
    require(sha256(raw).hexdigest() == args.sha256, "changed pooled receipt")
    pools = json.loads(raw)["pools"]
    require(len(pools) == 2 and sys.flags.isolated and sys.dont_write_bytecode, "use installed -IB and 2 pools")
    results = []
    for number, pool in enumerate(pools):
        with TemporaryDirectory() as name:
            results.append(exercise(args.public.resolve(), number, pool, Path(name)))
    print(json.dumps(dict(offline_only=True, independent_witness=False, real_site_loss=False, live_credit=0,
                          source_sha256=args.sha256, results=results), sort_keys=True, indent=2))
