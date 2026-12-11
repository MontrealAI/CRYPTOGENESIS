"""Exercise opt-in Compute on four local mTLS validators and replay the public evidence."""

from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from cryptogenesis import archive, historical_compat, history, history_renewal, ledger, submission, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.research_storage import read_bounded
from qualification.checkpoint_sync import Follower, page_name, publish
from qualification.distributed_peer import leader
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

from . import native
from .demonstrate import EXHAUST, FORBIDDEN
from .runtime import compile_contract


JOB = "native-history-reconstruction-01"
AS_OF = 1_800_000_000
HISTORICAL_MANIFEST_SHA256 = "6f22d05cdcfdf519db2ccaa6fe85e1cfd7ee7bbec86df9610dcd6581e0dd6af7"
SPECIFICATION = {"schema": "sovereign.native-defensive-job.v1", "id": JOB,
                 "source": historical_compat.SOURCES,
                 "requirements": ["Replay every frozen original archive", "Verify every certified block",
                                  "Match the pinned historical origin and all terminal commitments",
                                  "Refuse an archive with substituted compressed source bytes"]}
CONTRACTS = Path(__file__).with_name("contracts")
PAYMENT = """(module
  (import "sovereign" "pay" (func $pay (param i64 i64)))
  (import "sovereign" "owner" (func $owner (result i64)))
  (func (export "execute") (param $actor i64) (param $op i64) (param $to i64) (param $amount i64)
    (param i64) (result i64)
    (if (i64.eq (local.get $op) (i64.const 0)) (then (return (i64.const 1))))
    (if (i64.ne (local.get $actor) (call $owner)) (then (return (i64.const -1))))
    (call $pay (local.get $to) (local.get $amount))
    (local.get $op))
  (func (export "query") (param i64 i64 i64 i64 i64) (result i64) (i64.const 0)))"""
FORWARD = """(module
  (import "sovereign" "call" (func $call (param i64 i64 i64 i64 i64) (result i64)))
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64)
    (call $call (i64.const 3) (i64.const 0) (i64.const 0) (i64.const 0) (i64.const 0)))
  (func (export "query") (param i64 i64 i64 i64 i64) (result i64) (i64.const 0)))"""


def _snapshot(current, seals, directory):
    public, keys = history_renewal._fixture_policy(current.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, current.crypto)
    pin = history.policy_digest(public)
    with TemporaryDirectory() as scratch:
        reconstruction = Path(scratch) / "chain.jsonl"
        archive.write_archive(reconstruction, current.genesis, [seal["native_block"] for seal in seals])
        statement = history.create_statement(reconstruction, public, pin, expected_tip=current.tip,
                                             issued_at=AS_OF, valid_until=AS_OF + 100, backend=current.crypto)
    bundle = history.assemble([history._sign(name, material, statement, public, current.crypto)
                               for name, material in list(keys.items())[:public["witness_threshold"]]])
    publish(current, directory / "snapshot")
    wallet.write_json(directory / "witness-policy.json", public)
    wallet.write_json(directory / "checkpoint.json", bundle)
    return pin


def _verify_defensive(output, artifact, source):
    """Evaluate exact retained origin, full source replay and a corrupted-source control."""
    replayed = historical_compat.verify_pack(source, manifest_sha256=HISTORICAL_MANIFEST_SHA256)
    if artifact != replayed or artifact["origin"] != SPECIFICATION["source"]:
        raise AssertionError("source reconstruction differs from the frozen acceptance specification")
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        fixture = artifact["fixtures"][0]["fixture"]
        archive_name = fixture + ".jsonl.gz"
        for name in ("manifest.json", fixture + ".origin.json"):
            (root / name).write_bytes(read_bounded(source / name, historical_compat.MAX_REPORT))
        raw = bytearray(read_bounded(source / archive_name, historical_compat.MAX_GZIP))
        raw[len(raw) // 2] ^= 1
        (root / archive_name).write_bytes(raw)
        try:
            historical_compat.verify_pack(root, [fixture], manifest_sha256=HISTORICAL_MANIFEST_SHA256)
        except ValueError as error:
            if str(error) != "stored gzip differs from the pinned historical fixture":
                raise
            adverse = str(error)
        else:
            raise AssertionError("the archive verifier accepted corrupted source bytes")
    report = {"scope": "same-operator technical replay", "inspected_archives": artifact["archive_count"],
              "certified_blocks": artifact["certified_blocks"], "substitution_refused": adverse,
              "manifest_sha256": HISTORICAL_MANIFEST_SHA256}
    wallet.write_json(output / "technical-verdict.json", report)
    return report


def run(output, *, isolated=False, strict=False, historical_pack=historical_compat.DEFAULT_FIXTURES):
    started = monotonic()
    historical_pack = Path(historical_pack)
    try:
        artifact = historical_compat.verify_pack(historical_pack, manifest_sha256=HISTORICAL_MANIFEST_SHA256)
    except FileNotFoundError as error:
        raise ValueError("supply the complete frozen historical fixture directory with --historical-pack") from error
    output.mkdir(mode=0o700)
    seals_dir = output / "seals"
    seals_dir.mkdir()
    wallet.write_json(output / "acceptance-spec.json", SPECIFICATION)
    backend = StandardCrypto()
    validators = tuple(f"validator-{index}" for index in range(4))
    governors = tuple(f"governor-{index}" for index in range(4))
    actors = ("member", "agent", "reviewer", "arbiter", "recipient", "collector")
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in (*validators, *governors, *actors)}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    compute = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
    if isolated or strict:
        from cryptogenesis import state_pages

        compute.update(profile=native.ECONOMY_PROFILE,
            batch={"actions": 4, "bytes": ledger.MAX_NATIVE_BATCH_BYTES, "fuel": native.MAX_FUEL, "collect_ms": 0},
            storage={"pages": state_pages.APP_PAGE_ENVELOPE, "reserved_bytes": state_pages.APP_BYTE_ENVELOPE})
    if strict:
        compute.update(profile=native.STRICT_PROFILE, compile_byte_fee=1)
    genesis = ledger.make_genesis(
        {name: {"balance": 2_000_000 if name != "collector" else 0, "policy": policy(name)} for name in actors},
        {name: policy(name) for name in validators}, "SOVEREIGN valueless Compute qualification",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={name: policy(name) for name in governors},
        native_fees={"collector": "collector", "registration": 5, "transfer": 2},
        native_batch={"max_transfers": 8, "collect_ms": 0},
        native_compute=compute,
    )
    initial = StandardNativeLedger(genesis, backend)
    wallet.write_json(output / "genesis.json", genesis)
    spec = digest("sovereign-native-job-spec-v1", SPECIFICATION)
    measurements = []
    adverse = []

    with TemporaryDirectory() as scratch, LiveNetwork(Path(scratch) / "peers", initial,
            {name: keys[name] for name in validators}, tls=True, governed=True) as peers:
        peers.start(validators)

        def send(actor, action, data, *, expected="committed", mutate=None, restart=False):
            before = monotonic()
            height = peers.ledger.height + 1
            body = peers.ledger.transaction("compute", actor, {"action": action, "input": data})
            if mutate is not None:
                mutate(body)
            packet = ledger.envelope(body, wallet.sign_message(backend, keys[actor], ledger.tx_message(body)))
            signing_ms = round((monotonic() - before) * 1000)
            offline = leader(validators, 0, height) if restart else None
            closed_pid = peers.stop(offline) if offline else None
            cohort = tuple(name for name in validators if name != offline)
            report = submit(peers.root / cohort[-1], packet, standard=True)
            if expected == "refused":
                if report["accepted"]:
                    raise AssertionError(f"native intake accepted invalid {action}")
                adverse.append({"action": action, "observation": report})
                return
            if not report["accepted"]:
                raise AssertionError(f"native intake refused {action}: {report}")
            seal = peers.collect(height, cohort)
            wallet.write_json(seals_dir / f"{height:08d}.json", seal)
            if offline:
                peers.start((offline,))
                restored = peers.status(offline, height)
                if restored["pid"] == closed_pid or restored["tip"] != peers.ledger.tip:
                    raise AssertionError("restarted validator did not recover the certified application state")
                adverse.append({"action": action, "observation": "leader stopped before intake",
                                "recovered": True, "round": seal["precommits"]["round"]})
            receipt = peers.ledger.state["compute"]["receipts"][submission.transaction_id(packet)]
            if receipt["status"] != expected:
                raise AssertionError(f"unexpected {action} outcome: {receipt}")
            measurements.append({"height": height, "action": action, "receipt": receipt,
                                 "signing_ms": signing_ms, "elapsed_ms": round((monotonic() - before) * 1000),
                                 "envelope_bytes": len(canonical(packet)), "seal_bytes": len(canonical(seal))})
            return packet

        def deploy(identity, source):
            return send("member", "deploy", {"contract": identity, "module": compile_contract(source)})

        def pin(identity):
            contract = peers.ledger.state["compute"]["contracts"][str(identity)]
            return {key: contract[key] for key in ("code", "epoch")}

        def invoke(actor, identity, operation, args, *, value=0, fuel=1000, grant=None, dependencies=None, **test):
            data = {"contract": identity, **pin(identity), "value": value, "dependencies": dependencies or {},
                    "call": {"operation": operation, "args": args, "fuel": fuel}}
            if grant:
                data["grant"] = grant
            return send(actor, "agent_invoke" if grant else "invoke", data, **test)

        ids = {name: info["compute_id"] for name, info in peers.ledger.state["accounts"].items()}
        deploy(1, (CONTRACTS / "fungible.wat").read_text())
        snapshot_height = peers.ledger.height
        witness_pin = _snapshot(peers.ledger, peers.seals, output)
        deploy(2, (CONTRACTS / "collection.wat").read_text())
        deploy(3, PAYMENT)
        deploy(4, EXHAUST)
        deploy(5, FORWARD)
        send("member", "deploy", {"contract": 6, "module": compile_contract(FORBIDDEN)}, expected="refused")
        invoke("member", 1, 1, [ids["member"], 1000, 0])
        invoke("member", 1, 2, [ids["agent"], 20, 0], restart=True)
        invoke("agent", 1, 1, [ids["agent"], 500, 0], expected="reverted")
        invoke("member", 2, 1, [20, ids["agent"], 0])
        invoke("agent", 2, 2, [20, ids["recipient"], 0])
        invoke("member", 2, 1, [21, ids["agent"], 1])
        invoke("agent", 2, 2, [21, ids["recipient"], 0], expected="reverted")
        invoke("member", 2, 3, [21, 0, 0])
        invoke("member", 5, 0, [0, 0, 0], expected="reverted")
        invoke("member", 5, 0, [0, 0, 0], dependencies={"3": pin(3)})
        invoke("member", 3, 0, [0, 0, 0], value=100)
        invoke("member", 3, 1, [ids["recipient"], 7, 0], value=9)
        invoke("member", 4, 0, [0, 0, 0], value=70, fuel=100, expected="reverted")
        invoke("member", 3, 0, [0, 0, 0], expected="refused",
               mutate=lambda body: body["payload"].update(fee=0))
        if peers.ledger.state["compute"]["contracts"]["3"]["balance"] != 102:
            raise AssertionError("native payment did not conserve the contract vault")
        send("member", "grant", {"grant": "agent-budget", "agent": "agent", "contract": 3, **pin(3),
                                "operation": 0, "args": [0, 0, 0], "per_use": 5, "limit": 6,
                                "expires": 100, "dependencies": {}})
        invoke("agent", 3, 0, [0, 0, 0], value=6, grant="agent-budget", expected="refused")
        invoke("agent", 3, 0, [0, 0, 0], value=5, grant="agent-budget")
        send("member", "revoke", {"grant": "agent-budget"})
        invoke("agent", 3, 0, [0, 0, 0], grant="agent-budget", expected="refused")
        upgrade = {"contract": 3, **pin(3), "module": compile_contract(PAYMENT),
                   "migration": {"operation": 0, "args": [0, 0, 0], "fuel": 100}, "dependencies": {}}
        send("agent", "upgrade", upgrade, expected="refused")
        send("member", "upgrade", upgrade)

        commission = {"job": JOB, "worker": "agent", "reviewer": "reviewer", "arbiter": "arbiter",
                      "spec": spec, "amount": 83, "expires": 100}
        send("member", "job_commission", commission)
        wallet.write_json(output / "defensive-artifact.json", artifact)
        verdict = _verify_defensive(output, artifact, historical_pack)
        work = {"job": JOB, "spec": spec, "evidence": digest("sovereign-defensive-artifact-v1", artifact)}
        send("agent", "job_submit", work)
        send("agent", "job_submit", work, expected="refused")
        accepted = {**work, "verdict": digest("sovereign-native-technical-verdict-v1", verdict)}
        send("agent", "job_review", {**accepted, "approve": True}, expected="refused")
        send("reviewer", "job_review", {**accepted, "approve": True})
        send("member", "job_accept", accepted)
        balance = peers.ledger.state["accounts"]["agent"]["balance"]
        send("member", "job_settle", {"job": JOB})
        if peers.ledger.state["accounts"]["agent"]["balance"] != balance + commission["amount"]:
            raise AssertionError("native settlement did not pay the exact escrow")
        send("member", "job_settle", {"job": JOB}, expected="refused")
        reject = {**work, "job": "adverse-case"}
        send("member", "job_commission", {**commission, "job": reject["job"], "expires": peers.ledger.height + 6})
        send("agent", "job_submit", reject)
        send("reviewer", "job_review", {**reject, "verdict": digest("control", "rejection"), "approve": False})
        send("agent", "job_dispute", {"job": reject["job"], "challenge": digest("control", "challenge")})
        send("reviewer", "job_review", {**reject, "verdict": digest("control", "re-review"),
                                       "approve": True}, expected="refused")
        send("arbiter", "job_review", {**reject, "verdict": digest("control", "arbiter-rejection"), "approve": False})
        send("member", "job_settle", {"job": reject["job"]}, expected="refused")
        for _ in range(3):
            invoke("member", 3, 0, [0, 0, 0])
        send("member", "job_refund", {"job": reject["job"]})
        state = peers.ledger.state
        job = state["compute"]["jobs"][JOB]
        receipt = {"chain_id": initial.chain_id, "tip": peers.ledger.tip, "height": peers.ledger.height,
                   "state_root": peers.ledger.state_commitment(), "witness_pin": witness_pin,
                   "checkpoint_height": snapshot_height, "job": job, "checks": measurements, "adverse": adverse,
                   "real_base_units": "0", "disclosure": "valueless",
                   "administration": "one operator, distinct local PQ principals",
                   "elapsed_ms": round((monotonic() - started) * 1000)}
        wallet.write_json(output / "report.json", receipt)
        wallet.write_json(output / "retention.json", {
            "schema": "sovereign.native-capability-commitment.v1", "job": JOB, "spec": job["spec"],
            "artifact": job["evidence"], "verdict": job["verdict"], "native_tip": receipt["tip"],
            "qualifies": "historical evidence replay with a source substitution control", "authority": "evidence-only",
            "independent_external_review": "pending", "contribution_0001": "unchanged-pending-external-review",
        })
    return replay(output, receipt)


def replay(output, pins):
    genesis = wallet.read_json(output / "genesis.json")
    read_seal = seal_reader(output / "seals")
    history_reader = NativeHistory(genesis, pins["chain_id"], read_seal)
    current, _ = history_reader.advance(pins["height"], pins["tip"])
    if current.state_commitment() != pins["state_root"] or current.state["compute"]["jobs"][JOB] != pins["job"]:
        raise AssertionError("certified replay diverges from pinned application state")
    witness_policy = wallet.read_json(output / "witness-policy.json")
    bundle = wallet.read_json(output / "checkpoint.json")
    snapshot = wallet.read_json(output / "snapshot" / "manifest.json")

    def fetch(commitment):
        return wallet.read_json(output / "snapshot" / "pages" / page_name(commitment))

    with TemporaryDirectory() as scratch:
        with Follower(Path(scratch) / "observer", genesis, pins["chain_id"], witness_policy, pins["witness_pin"]) as follower:
            def tampered(commitment):
                original = deepcopy(fetch(commitment))
                original[0][1]["substituted"] = True
                return original
            try:
                follower.bootstrap(bundle, snapshot, tampered, at_unix=AS_OF)
            except ValueError:
                pass
            else:
                raise AssertionError("authenticated checkpoint accepted changed page")
            follower.bootstrap(bundle, snapshot, fetch, at_unix=AS_OF)
            for height in range(pins["checkpoint_height"] + 1, pins["height"] + 1):
                follower.apply(read_seal(height))
            if follower.ledger.state != current.state or follower.ledger.tip != current.tip:
                raise AssertionError("checkpoint reconstruction differs from full certified replay")
    artifact = wallet.read_json(output / "defensive-artifact.json")
    verdict = wallet.read_json(output / "technical-verdict.json")
    if (digest("sovereign-defensive-artifact-v1", artifact) != pins["job"]["evidence"]
            or digest("sovereign-native-technical-verdict-v1", verdict) != pins["job"]["verdict"]):
        raise AssertionError("off-chain evidence differs from the settled Job commitments")
    return {"height": current.height, "tip": current.tip, "state_root": current.state_commitment(),
            "checkpoint": "verified-and-replayed", "job": pins["job"]["status"], "real_base_units": "0"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pins", type=Path, help="separately retained report with exact chain, tip, root and witness pin")
    parser.add_argument("--historical-pack", type=Path, help="original public GENESIS/REGENESIS fixture directory for run")
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--isolated", action="store_true", help="exercise the Linux v3 profile")
    profile.add_argument("--strict", action="store_true", help="exercise the valueless Linux v4 profile")
    args = parser.parse_args()
    if args.action == "run":
        result = run(args.directory, isolated=args.isolated, strict=args.strict,
                     historical_pack=args.historical_pack or historical_compat.DEFAULT_FIXTURES)
    else:
        if args.historical_pack is not None:
            parser.error("--historical-pack applies to run")
        result = replay(args.directory, wallet.read_json(args.pins or args.directory / "report.json"))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
