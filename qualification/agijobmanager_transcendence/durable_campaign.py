"""Run the frozen Manager workload on a distinct durable valueless native fixture."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
from shutil import disk_usage
from time import perf_counter_ns

from cryptogenesis import application_storage, evolution_registry, ledger, sdk, state_pages, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_storage import private_lock
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory
from qualification.wallet_journey import SealingFixture

from . import native_adapter as native
from .durable_archive import OPENING_HEIGHT, CompressedSeals, Journal, exact_write

PROFILE = "sovereign.agijobmanager-durable-valueless-successor.v1"
STOP_AFTER_SEAL = 75
MINIMUM_FREE = 256 * 1024 * 1024
ROLES = (
    *(f"{family}-{index}" for family in ("validator", "governor", "sponsor", "worker", "reviewer") for index in range(4)),
    "arbiter", "collector", *(f"evolution-{component}" for component in evolution_registry.BASE),
)
require = native.require


class VerifyOnly:
    def __init__(self, backend):
        self.backend = backend

    def verify(self, algorithm, public, signature, message):
        return self.backend.verify(algorithm, public, signature, message)

    def sign(self, key, message):
        raise PermissionError("observer replay cannot sign")

    def generate(self, algorithm):
        raise PermissionError("observer replay cannot generate keys")

    def __getattr__(self, name):
        return getattr(self.backend, name)


def storage_reservation(expanded):
    if not expanded:
        return None
    return {"profile": application_storage.PROFILE, "pages": application_storage.MAX_PAGES,
            "reserved_bytes": application_storage.MAX_PAGES * state_pages.RECORD_RESERVES["contracts"]}


def authority_keys(key_for):
    from qualification.native_signer import DeviceKey

    providers = {role: key_for(role) for role in ROLES}
    algorithms = set(ledger.PQ_ONLY_ALGORITHMS)
    for role, handles in providers.items():
        require(set(handles) == algorithms and all(key.algorithm == name and isinstance(key, DeviceKey)
                                                  for name, key in handles.items()),
                f"invalid retained sign-only dual-PQ provider for {role}")
    return providers


def authority_policies(keys):
    return {role: ledger.make_policy(handles.values()) for role, handles in keys.items()}


def check_genesis_authority(genesis, policies):
    actual = {**genesis["validators"], **genesis["governors"],
              **{name: entry["policy"] for name, entry in genesis["accounts"].items()},
              **{f"evolution-{role}": policy for role, policy in genesis[evolution_registry.FIELD]["reviewers"].items()}}
    require(actual == policies, "reopened provider identities differ from the bound genesis authorities")


def check_workspace(output, minimum):
    require(minimum >= MINIMUM_FREE and disk_usage(output).free >= minimum,
            "dedicated valueless scratch volume is below the required free-space margin")


def plan_sections(args):
    jobs = native.read_plan(args.plan, args.plan_sha256)
    amendment = native.allowance_amendment(jobs, args.plan_sha256) if len(jobs) == 1000 else None
    schedule = list(native.normal_schedule(jobs))
    schedule[len(jobs):len(jobs)] = native.allowance_steps(amendment)
    return jobs, amendment, schedule


def prepare(args, backend):
    from qualification import continuity_lab

    require(not args.output.exists(), "prepare requires a new valueless campaign directory")
    jobs, amendment, schedule = plan_sections(args)
    require(args.archive_budget_bytes >= 0 and (len(jobs) < 1000 or args.archive_budget_bytes > 0),
            "declare the measured archive budget for the 1K campaign")
    check_workspace(args.output.parent, args.minimum_free_bytes + args.archive_budget_bytes)
    lane, _ = native.research_inputs(args.research)
    from .scale_fixture import build, scenario_material

    public_handles = authority_keys(continuity_lab.public_handles(args.provider))
    policies = authority_policies(public_handles)
    identity = sha256(canonical(policies)).hexdigest()
    arm = "durable-" + identity[:12]
    envelope = native.fee_envelope(jobs, args.plan_sha256, amendment)
    reservation = storage_reservation(args.expanded_reservation)
    require(len(jobs) < 1000 or reservation is not None,
            "the enrolled 1K terminal workload requires the existing expanded valueless storage profile")
    _, _, _, expected_genesis, _, _ = scenario_material(backend, arm, envelope,
                                                        key_for=public_handles.__getitem__, reservation=reservation)
    check_genesis_authority(expected_genesis, policies)
    continuity_lab.bind(args.provider, expected_genesis)
    args.output.mkdir(mode=0o700)
    public = args.output / "public"
    with (private_lock(args.output / "producer.lock"),
          continuity_lab.serving(args.provider, args.unlock_path) as key_for,
          native.execution_scope(args.supervisor_pins)):
        keys = authority_keys(key_for)
        require(authority_policies(keys) == policies, "active sign-only routes differ from the bound genesis")
        genesis, fixture, binding = build(public, backend, arm, args.contract_repo, args.compiler_inputs,
                                          args.compiler, args.compiler_modules, fee_envelope=envelope,
                                          key_for=keys.__getitem__, reservation=reservation, expected_genesis=expected_genesis)
        check_genesis_authority(genesis, policies)
        reader = native.Campaign(public, fixture, binding, lane).baseline()
        opening = native.application(reader)
        require((opening["next_job_id"], opening["next_token_id"], reader.one("maxActiveJobsPerAgent()"),
                 reader.one("validationRewardPercentage()")) == (2, 1, 3, 8)
                and not any(map(int, opening["liabilities"].values())), "durable fixture opening differs from frozen economics")
        if amendment is not None:
            native.verify_allowance_parameters(reader, amendment, jobs)
            wallet.write_json(public / "allowance-amendment.json", amendment)
        peak = sum(job["payout_micro_units"] for job in jobs)
        require(reader.balance(reader.addresses["employer"]) >= peak
                and native.allowance_state(reader)["employer"] >= peak, "funded plan exceeds the opened economic authorization")
        checkpoint = state_head(reader.chain)
        wallet.write_json(public / "baseline-terminal.json", checkpoint)
        wallet.write_json(args.output / "opening-observation.json", {"checkpoint": checkpoint, "application": opening,
                                                                      "storage": native.storage_evidence(reader.chain)})
        Journal(args.output / "journal")
        CompressedSeals(public)
        wallet.write_json(public / "durable-scope.json", {
            "schema": PROFILE, "opening": checkpoint, "plan_sha256": args.plan_sha256,
            "max_certificates": OPENING_HEIGHT + len(schedule),
            "genesis_sha256": native.digest(public / "genesis.json"), "binding_sha256": native.digest(public / "binding.json"),
            "authority_sha256": identity, "minimum_free_bytes": args.minimum_free_bytes,
            "archive_budget_bytes": args.archive_budget_bytes,
            "opening_observation_sha256": native.digest(args.output / "opening-observation.json"),
            "storage_policy": reader.chain.compute_config()["storage"],
            "native_supply": str(sdk.native_supply(reader.chain)["total"]),
            "scope": "Fresh valueless lab fixture with a persistent sign-only provider and an authenticated local certificate archive."})
    print(f"Durable successor prepared at h{OPENING_HEIGHT}; no match-plan funding yet", flush=True)


def propose(campaign, index, step):
    phase, role, function, arguments, job = step
    target, renamed = native.call_destination(campaign.binding, phase, arguments)
    body, timestamp = campaign.proposal(role, function, renamed, target=target)
    chain = campaign.fixture.ledger
    return {"index": index, "phase": phase, "role": role, "job": job["id"],
            "parent": {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip},
            "body": body, "timestamp": timestamp}


def row_for(intent, before, after, tx, *, elapsed_ns):
    receipt = after._state["compute"]["receipts"][tx]
    meter = receipt["evm_meter"]
    actor = intent["body"]["actor"]
    require(before._state["accounts"][actor]["balance"] - after._state["accounts"][actor]["balance"] == receipt["fee"],
            "durable outcome failed the native fee balance reconciliation")
    row = {"phase": intent["phase"], "role": intent["role"], "job": intent["job"], "height": after.height,
           "block_id": after.tip, "transaction": tx, "status": receipt["status"], "native_fee": receipt["fee"],
           "gas": meter["charged_gas"], "gas_reservation": meter["gas_limit"], "settlement": meter["settlement"],
           "evm_outcome": receipt.get("evm", {}).get("outcome"), "reservation": native.storage_evidence(after),
           "elapsed_ns": elapsed_ns}
    if row["status"] != "committed":
        row["refusal_receipt"] = receipt
    return row


def funded_checkpoint(output, chain, binding, jobs, lane, *, write):
    reader = lane.Reader(chain, binding)
    state = native.application(reader)
    require(int(state["liabilities"]["lockedEscrow"]) == sum(job["payout_micro_units"] for job in jobs)
            and state["next_job_id"] == 2 + len(jobs), "certified funded checkpoint differs from the full enrolled population")
    snapshot = {"checkpoint": state_head(chain), "application": state, "storage": native.storage_evidence(chain),
                **native.verify_jobs(reader, jobs, "funded", lane.address)}
    path = output / "funded-observation.json"
    if write and not path.exists():
        native.write_evidence(path, snapshot)
    require(native.read_evidence(path) == snapshot, "archived peak observation differs from exact funded replay")
    return snapshot


def reconcile(history, archive, journal, campaign, schedule, count, *, read_only, after_row):
    completed = []
    for index in range(1, count + 1):
        intent, packet, row = journal.get(index)
        before = history.ledger
        campaign.fixture.ledger = before
        require(intent == propose(campaign, index, schedule[index - 1]),
                "pending or certified intent differs from the exact retained parent and plan")
        height = OPENING_HEIGHT + index
        if not archive.path(height).exists():
            require(index == count and row is None and not read_only, "durable outcome is missing its public certificate")
            break
        block = archive(height)["native_block"]
        require(packet is not None and block["body"]["transactions"] == [packet]
                and block["body"]["timestamp"] == intent["timestamp"],
                "saved certificate does not bind the exact durable packet and time")
        history.advance(height, ledger.block_id(block["body"]))
        actual = row_for(intent, before, history.ledger, transaction_id(packet),
                         elapsed_ns=None if row is None else row["elapsed_ns"])
        if row is None:
            require(not read_only, "read-only replay cannot repair a pending outcome")
            journal.complete(index, actual)
            print(f"Reconciled existing certificate h{height} without signing again", flush=True)
        else:
            require(row == actual, "journal outcome differs from the authoritative certificate replay")
        completed.append(actual)
        after_row(index, history.ledger, actual)
        if actual["status"] != "committed":
            require(index == count, "durable sequence continued after a certified refusal")
    campaign.fixture.ledger = history.ledger
    return completed


def pin_packet(campaign, journal, index, step):
    intent = propose(campaign, index, step)
    journal.prepare(index, intent)
    _, packet, old_outcome = journal.get(index)
    require(old_outcome is None, "a terminal journal outcome cannot be signed again")
    if packet is None:
        packet = campaign.sign_packet(intent["body"])
        journal.bind_packet(index, packet)
    require(packet["body"] == intent["body"], "saved signed packet differs from the active intent")
    return intent, packet


def append(campaign, journal, index, step, *, crash_after):
    started = perf_counter_ns()
    intent, packet = pin_packet(campaign, journal, index, step)
    before, after, _, tx = campaign.include_packet(packet, intent["timestamp"])
    if crash_after == index:
        print(f"Controlled abrupt process exit after durable seal h{after.height}, before outcome record", flush=True)
        os._exit(STOP_AFTER_SEAL)
    row = row_for(intent, before, after, tx, elapsed_ns=perf_counter_ns() - started)
    journal.complete(index, row)
    return row


def write_terminal(args, scope, fixture, binding, rows, jobs, funded, lane, read_only):
    terminal = lane.Reader(fixture.ledger, binding)
    closing_state = native.application(terminal)
    opening = native.read_evidence(args.output / "opening-observation.json")["application"]
    native.verify_terminal_economics(opening, closing_state, jobs)
    disposition = native.verify_jobs(terminal, jobs, "terminal", lane.address)
    require(str(sdk.native_supply(fixture.ledger)["total"]) == scope["native_supply"], "successor changed native supply")
    report = {"schema": PROFILE, "manager": binding["manager"], "funded": funded, "terminal": closing_state,
              "terminal_checkpoint": state_head(fixture.ledger), "disposition": disposition,
              "terminal_storage": native.storage_evidence(fixture.ledger),
              "certified_operations": len(rows), "native_fees": sum(row["native_fee"] for row in rows),
              "reconciled_after_interruption": [{"height": row["height"], "transaction": row["transaction"]}
                                                for row in rows if row["elapsed_ns"] is None],
              "terminal_reconciled": True, "keyless": read_only}
    path = args.output / ("native-stock-readback.json" if read_only else "terminal-observation.json")
    if path.exists():
        require(native.read_evidence(path) == report, "retained terminal report differs from replay")
    else:
        native.write_evidence(path, report)
    print(f"{'Stock keyless replay' if read_only else 'Durable producer'} reconciled terminal h{fixture.ledger.height}", flush=True)


def self_test(args, fixture, campaign, journal, first):
    require(fixture.ledger.height == OPENING_HEIGHT and journal.count() <= 1,
            "the private self-test takes place before any workload funding certificate")
    intent, packet = pin_packet(campaign, journal, 1, first)
    candidate = fixture.ledger.prepare_block([packet], timestamp=intent["timestamp"])
    exact_write(args.output / "private-self-test.json", {"opening": state_head(fixture.ledger),
                "transaction": transaction_id(packet), "candidate": ledger.block_id(candidate),
                "certificate_emitted": False, "candidate_height": candidate["height"]})
    print("Private readiness self-test verified the exact next signed funding packet without issuing a certificate", flush=True)


def run_path(args, backend, key_for=None):
    read_only = key_for is None
    public = args.output / "public"
    scope_path = public / "durable-scope.json"
    require(native.digest(scope_path) == args.scope_sha256, "durable scope differs from the externally retained opening pin")
    info = wallet.read_json(scope_path)
    genesis = wallet.read_json(public / "genesis.json")
    binding = wallet.read_json(public / "binding.json")
    jobs, amendment, schedule = plan_sections(args)
    require(info["schema"] == PROFILE and genesis["name"].startswith("SOVEREIGN R21 fresh isolated producer durable-")
            and "financial_authority" not in genesis and info["plan_sha256"] == args.plan_sha256
            and info["max_certificates"] == OPENING_HEIGHT + len(schedule)
            and info["genesis_sha256"] == native.digest(public / "genesis.json")
            and info["binding_sha256"] == native.digest(public / "binding.json")
            and info["opening_observation_sha256"] == native.digest(args.output / "opening-observation.json"),
            "unknown campaign, changed durable scope, or original non-successor history")
    lane, _ = native.research_inputs(args.research)
    keys = {} if read_only else authority_keys(key_for)
    if not read_only:
        policies = authority_policies(keys)
        require(sha256(canonical(policies)).hexdigest() == info["authority_sha256"], "provider public policy pin differs")
        check_genesis_authority(genesis, policies)
    with private_lock(args.output / "producer.lock"), native.execution_scope(args.supervisor_pins):
        archive = CompressedSeals(public, create=False)
        journal = Journal(args.output / "journal", create=False)
        count = journal.count()
        archived = archive.count()
        require(archived in (count, count - 1) and count <= len(schedule),
                "journal and archived certificate heights are inconsistent")
        if read_only:
            expected = len(jobs) if args.funded_only else len(schedule)
            require(count == expected and archived == count, "observer needs the exact enrolled certified phase")
        replay_started = perf_counter_ns()
        with closing(NativeHistory(genesis, info["opening"]["chain_id"], archive, retain_blocks=False, backend=backend)) as history:
            history.advance(OPENING_HEIGHT, info["opening"]["block_id"])
            require(state_head(history.ledger) == info["opening"], "restored opening differs from durable scope")
            fixture = SealingFixture(history.ledger, tuple(sorted(genesis["validators"])), keys)
            campaign = native.Campaign(public, fixture, binding, lane, archive=archive.append)
            if args.action == "self-test":
                self_test(args, fixture, campaign, journal, schedule[0])
                return
            readiness = wallet.read_json(args.output / "private-self-test.json")
            first_intent, first_packet, _ = journal.get(1)
            require(first_intent == propose(campaign, 1, schedule[0]) and first_packet is not None
                    and readiness["opening"] == info["opening"] and readiness["transaction"] == transaction_id(first_packet)
                    and readiness["certificate_emitted"] is False, "missing exact pre-funding readiness proof")
            funded = None

            def mark(index, chain, row):
                nonlocal funded
                if row["status"] != "committed":
                    print(f"Certified refusal at h{row['height']}: {row['phase']}", flush=True)
                    return
                if index == len(jobs):
                    funded = funded_checkpoint(args.output, chain, binding, jobs, lane, write=not read_only)
                if amendment is not None and index == len(jobs) + 1:
                    require(funded is not None, "approval requires an authenticated full funded checkpoint")
                    reader = lane.Reader(chain, binding)
                    require(native.allowance_state(reader)["agent"] == amendment["approvals"]["agent"]
                            and native.application(reader) == funded["application"], "allowance changed enrolled economic rights")

            rows = reconcile(history, archive, journal, campaign, schedule, count, read_only=read_only, after_row=mark)
        print(f"Restored h{fixture.ledger.height} and {len(rows)} application operations in "
              f"{perf_counter_ns() - replay_started} ns", flush=True)
        rejected = bool(rows and rows[-1]["status"] != "committed")
        if not read_only and not rejected:
            limit = len(jobs) if args.phase == "fund" else len(schedule)
            require(args.phase == "fund" or funded is not None, "terminal signing requires the prior fully certified funded checkpoint")
            require(args.phase != "fund" or len(rows) <= len(jobs), "funding phase has already closed")
            for index in range(len(rows) + 1, limit + 1):
                check_workspace(args.output, info["minimum_free_bytes"])
                row = append(campaign, journal, index, schedule[index - 1], crash_after=args.crash_after_seal)
                rows.append(row)
                mark(index, fixture.ledger, row)
                if row["status"] != "committed":
                    break
                if index % 50 == 0:
                    print(f"Durable certified operation {index} at h{row['height']}", flush=True)
        if rows and rows[-1]["status"] != "committed":
            if not read_only:
                exact_write(args.output / "certified-refusal.json", rows[-1])
            raise ValueError("certified refusal retained; further signing stopped")
        if len(rows) == len(schedule):
            write_terminal(args, info, fixture, binding, rows, jobs, funded, lane, read_only)
        elif read_only:
            require(funded is not None and len(rows) == len(jobs), "keyless replay did not authenticate the simultaneous funded state")
            native.write_evidence(args.output / "native-stock-funded-readback.json", {
                "schema": PROFILE, "manager": binding["manager"], "funded": funded,
                "certified_operations": len(rows), "terminal_reconciled": False, "keyless": True})
            print(f"Stock keyless replay authenticated {len(jobs)} simultaneous funded Jobs at h{fixture.ledger.height}", flush=True)
        else:
            print(f"Durable funded observation retained for {len(jobs)} Jobs at h{fixture.ledger.height}", flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("prepare", "self-test", "run", "verify"):
        command = commands.add_parser(action)
        for name in ("plan", "research", "output"):
            command.add_argument(f"--{name}", type=Path, required=True)
        command.add_argument("--plan-sha256", required=True)
        if action != "prepare":
            command.add_argument("--scope-sha256", required=True)
        command.add_argument("--libcrypto", type=Path)
        if action == "verify":
            command.add_argument("--funded-only", action="store_true")
        if action != "verify":
            command.add_argument("--provider", type=Path, required=True)
            command.add_argument("--unlock-path", type=Path, required=True)
            command.add_argument("--supervisor-pins", type=Path)
        if action == "prepare":
            for name in ("contract-repo", "compiler-inputs", "compiler", "compiler-modules"):
                command.add_argument(f"--{name}", type=Path, required=True)
            command.add_argument("--expanded-reservation", action="store_true")
            command.add_argument("--minimum-free-bytes", type=int, default=MINIMUM_FREE)
            command.add_argument("--archive-budget-bytes", type=int, default=0)
        if action == "run":
            command.add_argument("--phase", choices=("fund", "terminal"), required=True)
            command.add_argument("--crash-after-seal", type=int, help="controlled valueless qualification only")
    args = parser.parse_args()
    backend = native.crypto_for(args.libcrypto)
    if args.action == "verify":
        args.supervisor_pins = None
        run_path(args, VerifyOnly(backend))
    elif args.action == "prepare":
        prepare(args, backend)
    else:
        from qualification.continuity_lab import serving
        with serving(args.provider, args.unlock_path) as key_for:
            run_path(args, backend, key_for)


if __name__ == "__main__":
    main()
