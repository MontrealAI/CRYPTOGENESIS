"""Certify and cold-recover a valueless native Job across a governed seat handoff."""

import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
from re import fullmatch
import signal
from subprocess import check_output, run
import sys
from time import time

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "protocol.json").read_bytes())
JOB = "verification-0"
OUTGOING = "validator-0"
INCOMING = "validator-0-successor"

def need(condition, detail):
    if not condition:
        raise ValueError(detail)

def configure(source, expected_source=None):
    root = check_output(["git", "rev-parse", "--show-toplevel"], cwd=source, text=True).strip()
    need(Path(root).resolve() == source.resolve(), "execution source must be the checkout root")
    selected = check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    if expected_source is None:
        need(selected in PLAN["sources"].values(), "execution source differs from registration")
        need(not check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=source),
             "tracked source is modified")
    else:
        need(fullmatch(r"[0-9a-f]{40}", expected_source) is not None,
             "expected source must be a full lowercase commit SHA")
        need(selected == expected_source, "execution source differs from the explicit candidate pin")
        need(not check_output(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=source),
             "explicit candidate checkout must be clean")
    sys.path.insert(0, str(source))
    return selected

def supply_state(chain):
    return sdk.native_supply(chain)

def check_rights(full, expected):
    job = full["compute"]["jobs"][JOB]
    need(job == expected, "certified Job rights differ")
    return job

def view(follower):
    db = follower.db
    chain = follower.ledger
    return {
        "head": state_head(chain),
        "base_height": follower.base_height,
        "cached_seals": [height for (height,) in db.execute("SELECT height FROM seals ORDER BY height")],
        "cached_pages": db.execute("SELECT count(*) FROM pages").fetchone()[0],
        "job": chain.state["compute"]["jobs"][JOB],
        "validators": sorted(chain.state["validators"]),
        "retired": chain.state["retired_validators"],
        "supply": supply_state(chain),
    }

def witness(chain, backend):
    policy, keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, backend)
    pin = history.policy_digest(policy)
    now = int(time())
    statement = {"schema": history.STATEMENT, **state_head(chain), "policy_digest": pin,
                 "policy_version": policy["version"], "issued_at": now, "valid_until": now + 1800}
    approvals = {name: wallet.sign_message(backend, keys[name], history.checkpoint_message(statement))
                 for name in list(keys)[:policy["witness_threshold"]]}
    return policy, pin, {"schema": history.BUNDLE, "statement": statement, "approvals": approvals}

def execute_phase(fixture, phase, keys, genesis):
    owner, inputs = batch_campaign.commands(phase, 0, genesis)
    proposal = native_sdk.proposal(fixture.ledger, owner, phase, inputs)["payload"]
    body = fixture.ledger.transaction("compute", owner, proposal, valid_for=1)
    sig = wallet.sign_message(fixture.ledger.crypto, keys[owner], ledger.tx_message(body))
    fixture.include(ledger.envelope(body, sig))

def handover(fixture, keys):
    chain = fixture.ledger
    backend = chain.crypto
    keys[INCOMING] = wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
    body = chain.transaction("replace_validator", "governance", {
        "outgoing": OUTGOING, "incoming": INCOMING, "policy": ledger.make_policy(keys[INCOMING].values()),
    }, valid_for=1)
    approvals = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(body))
                 for name in sorted(chain.state["governors"])[:chain.quorum]}
    possession = wallet.sign_message(backend, keys[INCOMING], ledger.proof_message(body))
    fixture.include(ledger.envelope(body, approvals=approvals, proof=possession))
    fixture.roles = tuple(sorted(fixture.ledger.state["validators"]))

def certify(directory, library):
    backend = StandardCrypto(memory_library=library)
    _, seats, keys, genesis = batch_campaign.material(backend)
    genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
    fixture = SealingFixture(StandardNativeLedger(genesis, backend), seats, keys)
    execute_phase(fixture, "job_commission", keys, genesis)
    initial = fixture.ledger
    handover(fixture, keys)
    cutover = fixture.ledger
    need(initial.state["accounts"] == cutover.state["accounts"], "seat transition moved funds or account authority")
    check_rights(cutover.state, initial.state["compute"]["jobs"][JOB])
    need(supply_state(initial) == supply_state(cutover), "supply changed on transition")
    need(cutover.state["retired_validators"] == [OUTGOING], "retired validator identity differs")
    for phase in batch_campaign.PHASES[1:]:
        execute_phase(fixture, phase, keys, genesis)
    terminal = fixture.ledger
    need(len(fixture.seals) == 6 and terminal.state["compute"]["jobs"][JOB]["status"] == "settled",
         "registered lifecycle incomplete")
    directory.mkdir(mode=0o700)
    (directory / "seals").mkdir(mode=0o700)
    for i, seal in enumerate(fixture.seals, 1):
        wallet.write_json(directory / "seals" / f"{i:08}.json", seal)
    policy, pin, bundle = witness(cutover, backend)
    wallet.write_json(directory / "genesis.json", genesis)
    wallet.write_json(directory / "witness-policy.json", policy)
    wallet.write_json(directory / "witness-bundle.json", bundle)
    wallet.write_json(directory / "retained-pins.json", {"witness_policy": pin,
                      "cutover": state_head(cutover), "terminal": state_head(terminal)})
    wallet.write_json(directory / "open-job-proof.json", native_sdk.record_proof(cutover, "jobs", JOB))
    wallet.write_json(directory / "settled-job-proof.json", native_sdk.record_proof(terminal, "jobs", JOB))
    wallet.write_json(directory / "worker-balance-proof.json", sdk.balance_proof(terminal, "worker-0"))
    publish(cutover, directory / "snapshot")

def materials(directory):
    read = wallet.read_json
    pins = read(directory / "retained-pins.json")
    return (read(directory / "genesis.json"), pins["cutover"]["chain_id"],
            read(directory / "witness-policy.json"), pins["witness_policy"])

def promote(follower, directory):
    read = wallet.read_json
    snap = directory / "snapshot"
    follower.bootstrap(read(directory / "witness-bundle.json"), read(snap / "manifest.json"),
                       lambda commitment: read(snap / "pages" / page_name(commitment)))

def interrupt(directory, state, marker, library):
    with Follower(state, *materials(directory), backend=StandardCrypto(memory_library=library)) as client:
        def stop_at_boundary(statement):
            if statement == "DELETE FROM seals" and client.db.in_transaction:
                wallet.write_json(marker, {"event": "checkpoint-pruning-start",
                                          "before": "SQLite COMMIT",
                                          "signal": "SIGKILL"})
                os.kill(os.getpid(), signal.SIGKILL)
        client.db.set_trace_callback(stop_at_boundary)
        promote(client, directory)
    raise ValueError("interruption did not reach the expected database boundary")

def public_replay(directory, pins, library):
    need(pins == wallet.read_json(directory / "retained-pins.json"), "retained evidence differs from the supplied public pins")
    read_seal = seal_reader(directory / "seals")
    genesis = wallet.read_json(directory / "genesis.json")
    backend = StandardCrypto(memory_library=library)
    with closing(NativeHistory(genesis, pins["cutover"]["chain_id"], read_seal, backend=backend)) as native_history:
        commission, _ = native_history.advance(1, ledger.block_id(read_seal(1)["native_block"]["body"]))
        cutover, _ = native_history.advance(2, pins["cutover"]["block_id"])
        terminal, _ = native_history.advance(6, pins["terminal"]["block_id"])
    for label, observed in [("cutover", cutover), ("terminal", terminal)]:
        need(state_head(observed) == pins[label], f"certified {label} differs from separately retained pin")
    need(commission.state["accounts"] == cutover.state["accounts"]
         and commission.state["compute"]["jobs"] == cutover.state["compute"]["jobs"]
         and supply_state(commission) == supply_state(cutover)
         and cutover.state["retired_validators"] == [OUTGOING],
         "independent replay observed a rights or supply change at membership handover")

    open_job = native_sdk.verify_record_proof(wallet.read_json(directory / "open-job-proof.json"),
                                            pins["cutover"]["state_root"], "jobs", JOB)
    settled = native_sdk.verify_record_proof(wallet.read_json(directory / "settled-job-proof.json"),
                                            pins["terminal"]["state_root"], "jobs", JOB)
    check_rights(cutover.state, open_job)
    check_rights(terminal.state, settled)
    need(open_job["status"] == "open" and open_job["escrow"] == 15
         and settled["status"] == "settled" and settled["escrow"] == 0
         and settled["reason"] == "accepted", "portable proofs disagree with escrow lifecycle")
    roles = ["sponsor", "worker", "reviewer", "arbiter", "spec", "amount", "expires"]
    need(all(open_job[key] == settled[key] for key in roles), "certified rights changed during the lifecycle")
    expected = dict(zip(roles[:4], ["sponsor-0", "worker-0", "reviewer-0", "arbiter"], strict=True))
    need(all(open_job[key] == value for key, value in expected.items()), "unexpected commissioned parties")

    old_block = read_seal(2)["native_block"]
    next_block = read_seal(3)["native_block"]
    old_signers, new_signers = [sorted(b["certificate"]) for b in (old_block, next_block)]
    handoff = old_block["body"]["transactions"][0]
    need(handoff["body"]["kind"] == "replace_validator" and len(handoff["approvals"]) == 3
         and set(handoff["proof"]) == set(ledger.PQ_ONLY_ALGORITHMS)
         and len(old_signers) == len(new_signers) == 3 and OUTGOING in old_signers
         and OUTGOING not in new_signers and INCOMING not in old_signers and INCOMING in new_signers,
         "certified authority handoff differs from registration")
    suffix = [read_seal(h)["native_block"]["body"]["transactions"][0] for h in range(3, 7)]
    fees = {}
    for transaction in suffix:
        body = transaction["body"]
        payer = body["actor"]
        fees[payer] = fees.get(payer, 0) + body["payload"]["fee"]
    payout = settled["amount"]
    paid = sdk.verify_balance_proof(wallet.read_json(directory / "worker-balance-proof.json"),
        chain_id=pins["terminal"]["chain_id"], height=6, tip=pins["terminal"]["block_id"],
        state_root=pins["terminal"]["state_root"], account="worker-0")
    need(int(paid) == genesis["accounts"]["worker-0"]["balance"] + payout - fees["worker-0"],
         "worker balance does not equal certified escrow payout less native fees")
    return {"head": state_head(terminal), "open_job": open_job, "settled_job": settled,
            "supply": supply_state(terminal), "payout": payout, "worker_final_balance": int(paid),
            "post_cutover_fees_by_actor": fees, "old_finality_signers": old_signers,
            "first_new_finality_signers": new_signers, "governors": sorted(handoff["approvals"]),
            "signature_families": sorted(handoff["proof"])}

def qualify(source, selected, directory, run_dir, pins, library, *, expected_source=None):
    need(pins == wallet.read_json(directory / "retained-pins.json"), "retained evidence differs from the supplied public pins")
    common = materials(directory)
    backend = StandardCrypto(memory_library=library)
    read_seal = seal_reader(directory / "seals")
    run_dir.mkdir(mode=0o700)
    baseline, interrupted_dir = [run_dir / arm for arm in ("uninterrupted", "interrupted")]
    for arm in (baseline, interrupted_dir):
        with Follower(arm, *common, backend=backend) as client:
            for height in (1, 2):
                client.apply(read_seal(height))
            observation = view(client)
            need(observation["head"] == pins["cutover"] and observation["base_height"] == 0
                 and observation["cached_pages"] == 0 and observation["cached_seals"] == [1, 2],
                 "the preregistered committed state was absent before promotion")
    marker = run_dir / "interruption.json"
    child_command = [sys.executable, str(Path(__file__).resolve()), "--source", str(source), "--library", library]
    if expected_source is not None:
        child_command.extend(["--expected-source", expected_source])
    child = run([*child_command, "interrupt", str(directory), str(interrupted_dir), str(marker)],
                capture_output=True, text=True, timeout=90)
    (run_dir / "child.stderr.log").write_text(child.stderr)
    need(child.returncode == -signal.SIGKILL and marker.is_file(), "checkpoint worker was not stopped at the boundary")
    with Follower(interrupted_dir, *common, backend=backend) as reopened:
        after_loss = view(reopened)
    need(after_loss == observation, "restart found partially promoted checkpoint state")
    results = {}
    for arm in (baseline, interrupted_dir):
        with Follower(arm, *common, backend=backend) as client:
            promote(client, directory)
            promoted = view(client)
            need(promoted["base_height"] == 2 and promoted["cached_pages"] > 0
                 and promoted["cached_seals"] == [] and promoted["job"] == observation["job"]
                 and promoted["head"] == pins["cutover"], "fresh promotion differs from protected head or obligation")
            for height in range(3, 7):
                client.apply(read_seal(height))
        with Follower(arm, *common, backend=backend) as client:
            results[arm.name] = {"promoted": promoted, "cold_terminal": view(client)}
    need(results["uninterrupted"] == results["interrupted"], "recovered branch differs from uninterrupted branch")
    standalone = public_replay(directory, pins, library)
    observed = results["interrupted"]["cold_terminal"]
    need(observed["head"] == standalone["head"] and observed["job"] == standalone["settled_job"]
         and observed["supply"] == standalone["supply"], "independent public replay disagrees with recovered result")
    return {"schema": "sovereign.native-authority-recovery.v1", "status": "PASS_LOCAL_NATIVE_RECOVERY",
            "source": selected, "registration_sha256": sha256((ROOT / "protocol.json").read_bytes()).hexdigest(),
            "interruption": {"returncode": child.returncode, "marker": wallet.read_json(marker)},
            "before": observation, "reopened_after_loss": after_loss, "matched_arms": results,
            "independent_public_replay": standalone, "organizationally_independent": False, "financial_activation": False}

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", required=True, type=Path)
    cli.add_argument("--expected-source", help="full independently retained commit for a new candidate run")
    cli.add_argument("--library", default="/lib/x86_64-linux-gnu/libcrypto.so.3")
    commands = cli.add_subparsers(dest="mode", required=True)
    for mode in ("certify", "verify", "qualify", "interrupt"):
        command = commands.add_parser(mode)
        command.add_argument("evidence", type=Path)
        if mode in {"qualify", "verify"}:
            command.add_argument("--pins", type=Path, required=True)
        if mode in {"qualify", "interrupt"}:
            command.add_argument("run_dir", type=Path)
        if mode == "interrupt":
            command.add_argument("marker", type=Path)
    args = cli.parse_args()
    selected = configure(args.source.resolve(), args.expected_source)

    global history, history_renewal, ledger, sdk, wallet, batch_campaign, native, native_sdk
    global Follower, page_name, publish, state_head, NativeHistory, seal_reader, StandardCrypto, StandardNativeLedger, SealingFixture
    from cryptogenesis import history, history_renewal, ledger, sdk, wallet
    from qualification.checkpoint_sync import Follower, page_name, publish, state_head
    from qualification.native_history import NativeHistory, seal_reader
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from qualification.wallet_journey import SealingFixture
    from sovereign_compute import batch_campaign, native, native_sdk

    if args.mode == "certify":
        certify(args.evidence, args.library)
    elif args.mode == "qualify":
        report = qualify(args.source.resolve(), selected, args.evidence, args.run_dir, wallet.read_json(args.pins),
                         args.library, expected_source=args.expected_source)
        wallet.write_json(args.run_dir / "report.json", report)
        print(json.dumps(report, indent=2))
    elif args.mode == "interrupt":
        interrupt(args.evidence, args.run_dir, args.marker, args.library)
    else:
        print(json.dumps(public_replay(args.evidence, wallet.read_json(args.pins), args.library), indent=2))

if __name__ == "__main__":
    main()
