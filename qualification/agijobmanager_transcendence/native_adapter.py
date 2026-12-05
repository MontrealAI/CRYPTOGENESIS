"""Run a bounded, genuinely certified valueless AGIJobManager overlap campaign."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing, nullcontext
from functools import partial
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from shutil import disk_usage
import subprocess
from time import perf_counter_ns

import qualification
from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from sovereign_compute import native_sdk

RESEARCH = "d06f4da7b86c3d790c4906722da629f8c73a7cd5"
RC9 = "055de3aea48d240a2f9cda152abfc3b7a31acbed"
PROVIDER_SHA = "a4e00ad0bb09d820ba5c41672567e965d4ca03153f7842751ef243355a569805"
BOND_WINDOW = 3600
GAS = 2_000_000
DETAILS = "Valueless matched workload"
REVIEWERS = ("reviewer1", "reviewer2", "reviewer3")
APPLICATION = "5d5670df9dbbc79da115e0a44b71989f34df58c1"
JOB_EVIDENCE_PAGE = 100
JOB_EVIDENCE_FORMAT = "sovereign.transcendence-job-evidence-pages.v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def write_evidence(path, evidence, *, replace=False):
    """Keep qualification exports within the same bounded protocol codec."""
    def pack(value):
        if type(value) is not dict:
            return value
        result = {name: pack(item) for name, item in value.items()}
        jobs = result.get("jobs")
        if type(jobs) is list and len(jobs) > JOB_EVIDENCE_PAGE:
            pages = []
            for position in range(0, len(jobs), JOB_EVIDENCE_PAGE):
                chunk = jobs[position:position + JOB_EVIDENCE_PAGE]
                mark = sha256(canonical(chunk) + b"\n").hexdigest()
                destination = path.parent / "job-evidence-pages" / (mark + ".json")
                if not destination.exists():
                    wallet.write_json(destination, chunk)
                require(digest(destination) == mark, "existing job evidence page differs from its digest")
                pages.append(mark)
            result["jobs"] = {"schema": JOB_EVIDENCE_FORMAT, "count": len(jobs), "pages": pages}
        return result

    wallet.write_json(path, pack(evidence), replace=replace)


def read_evidence(path):
    def unpack(value):
        if type(value) is not dict:
            return value
        result = {name: unpack(item) for name, item in value.items()}
        jobs = result.get("jobs")
        if type(jobs) is dict and jobs.get("schema") == JOB_EVIDENCE_FORMAT:
            count, pages = jobs["count"], jobs["pages"]
            require(JOB_EVIDENCE_PAGE < count <= 1000 and len(pages) == (count + JOB_EVIDENCE_PAGE - 1) // JOB_EVIDENCE_PAGE,
                    "invalid bounded job evidence page roster")
            roster = []
            for mark in pages:
                require(type(mark) is str and len(mark) == 64 and all(ch in "0123456789abcdef" for ch in mark),
                        "invalid job evidence page digest")
                chunk = wallet.read_json(path.parent / "job-evidence-pages" / (mark + ".json"))
                require(sha256(canonical(chunk) + b"\n").hexdigest() == mark
                        and type(chunk) is list and len(chunk) == min(JOB_EVIDENCE_PAGE, count - len(roster)),
                        "job evidence page does not match the exact archived range")
                roster.extend(chunk)
            result["jobs"] = roster
        return result

    return unpack(wallet.read_json(path))


def research_inputs(root):
    # The research directory provides the previously retained fixture tools only.
    # Ledger, adapters and authorization are imported from the exact RC.9 lane.
    root = root.resolve(strict=True)
    command = ["git", "-C", str(root)]
    rev = subprocess.check_output([*command, "rev-parse", "HEAD"], text=True).strip()
    require(rev == RESEARCH, "wrong retained fixture source")
    subprocess.run([*command, "diff", "--quiet", "HEAD", "--"], check=True)
    qualification.__path__.append(str(root / "qualification"))
    from qualification.agijobmanager_head_to_head import native_lifecycle as lane

    path = root / "qualification/agijobmanager_head_to_head/acceleration/fresh_fixture.py"
    spec = importlib.util.spec_from_file_location("local_exact_v1202_fixture", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return lane, module.build


def jobs_at(count):
    require(type(count) is int and 1 <= count <= 1000, "choose a bounded job count of 1–1000")
    return [{"id": 2 + i, "payout_micro_units": 100001 + i % 7,
             "spec": f"urn:sov:job:{2 + i:07d}", "delivery": f"urn:sov:work:{2 + i:07d}",
             "resolution": "cancelled" if i % 4 == 3 else "settled"}
            for i in range(count)]


def read_plan(path, expected):
    require(digest(path) == expected, "prospective plan differs from the retained SHA-256")
    value = wallet.read_json(path)
    exact = {"schema": "sovereign.agijobmanager-transcendence-plan.v1", "native_base": RC9,
             "application_release": "v1.20.2", "application_commit": APPLICATION,
             "starting_next_job_id": 2, "starting_next_token_id": 1,
             "assignment_timeout_seconds": BOND_WINDOW, "max_assigned_per_wave": 3,
             "validation_reward_percent": 8, "reviewers": list(REVIEWERS), "details": DETAILS,
             "funding": {"cancel_cycle": 4, "payout_cycle": 7, "payout_origin_micro_units": 100001,
                         "zero_based_cancel_remainder": 3},
             "sequence": ["fund_all", "verify_funded_checkpoint", "cancel_unassigned",
                          "assign_submit_review_and_accept_by_wave", "verify_terminal_checkpoint"]}
    require(all(value[k] == v for k, v in exact.items()), "unrecognized exact workload configuration")
    return jobs_at(value["population"])


def normal_schedule(jobs):
    for job in jobs:
        yield "fund", "employer", "createJob(string,uint256,uint256,string)", (
            job["spec"], job["payout_micro_units"], BOND_WINDOW, DETAILS), job
    yield from terminal_schedule(jobs)


def terminal_schedule(jobs):
    for job in jobs:
        if job["resolution"] == "cancelled":
            yield "cancel", "employer", "cancelJob(uint256)", (job["id"],), job
    accepted = [job for job in jobs if job["resolution"] == "settled"]
    for index in range(0, len(accepted), 3):
        wave = accepted[index:index + 3]
        for job in wave:
            yield "assign", "agent", "applyForJob(uint256,string,bytes32[])", (job["id"], "", []), job
        for job in wave:
            yield "submit", "agent", "requestJobCompletion(uint256,string)", (job["id"], job["delivery"]), job
        for role in REVIEWERS:
            for job in wave:
                yield "review", role, "validateJob(uint256,string,bytes32[])", (job["id"], "", []), job
        for job in wave:
            yield "settle", "employer", "acceptJob(uint256)", (job["id"],), job


def allowance_amendment(jobs, plan_sha256):
    """The size-1000 prospective control preserves every bonded application action."""
    require(len(jobs) == 1000, "allowance amendment applies exclusively to the full 1K plan")
    future_bonds = sum(job["payout_micro_units"] for job in jobs if job["resolution"] == "settled")
    return {"schema": "sovereign.agijobmanager-transcendence-allowance-amendment.v1",
            "plan_sha256": plan_sha256, "stage": "after_funded_checkpoint_before_terminal_actions",
            "opening_allowances_micro_units": {"employer": 399_999_998, "agent": 34_998_200,
                                               **dict.fromkeys(REVIEWERS, 85_000_000)},
            "future_bonds_micro_units_per_role": dict.fromkeys(("agent", *REVIEWERS), future_bonds),
            "approvals": {"agent": future_bonds}}


def allowance_steps(amendment):
    if amendment is not None:
        for role, amount in amendment["approvals"].items():
            yield "approve_allowance", role, "approve(address,uint256)", ("manager", amount), {"id": None}


def call_destination(binding, phase, params):
    if phase == "approve_allowance":
        target, amount = params
        return binding["token"], (binding[target], amount)
    return binding["manager"], params


def fee_envelope(jobs, plan_sha256, amendment=None):
    counts = Counter(role for _, role, _, _, _ in normal_schedule(jobs))
    counts.update(role for _, role, _, _, _ in allowance_steps(amendment))
    return {"schema": "sovereign.agijobmanager-isolated-native-fee-envelope.v1",
            "scope": "Distinct valueless genesis; application and mock-token economics unchanged.",
            "plan_sha256": plan_sha256, "signed_fee_reservation_per_call": GAS + 3,
            "baseline_native_genesis_per_role": 30_000_000, "maximum_calls_by_role": dict(sorted(counts.items())),
            "native_genesis_endowments": {role: 30_000_000 + counts[role] * (GAS + 3)
                                          for role in ("governor", "employer", "agent", *REVIEWERS,
                                                       "recipient30", "recipient10")}}


def read_amendment(path, expected_sha, jobs, plan_sha):
    if path is None:
        return None
    require(digest(path) == expected_sha, "wrong prospective allowance amendment")
    amendment = wallet.read_json(path)
    require(amendment == allowance_amendment(jobs, plan_sha), "allowance amendment differs from the finite schedule")
    return amendment


def allowance_state(reader):
    return {name: reader.one("allowance(address,address)", args=(reader.addresses[name], reader.manager),
                             target=reader.token) for name in ("employer", "agent", *REVIEWERS)}


def verify_allowance_parameters(reader, amendment, jobs):
    require(allowance_state(reader) == amendment["opening_allowances_micro_units"],
            "opening token allowances differ from the prospective amendment")
    maximum_payout = max(job["payout_micro_units"] for job in jobs)
    for minimum, maximum in (("agentBond()", "agentBondMax()"), ("validatorBondMin()", "validatorBondMax()")):
        require(reader.one(minimum) >= maximum_payout and reader.one(maximum) >= maximum_payout,
                "bond parameters do not establish the enrolled payout cap for each future bonded action")


def application(reader):
    balances = {name: reader.balance(address) for name, address in
                (reader.addresses | {"manager": reader.manager}).items()}
    liabilities = reader.liabilities()
    supply = reader.one("totalSupply()", target=reader.token)
    require(sum(balances.values()) == supply, "token balances do not conserve the enrolled supply")
    require(balances["manager"] == sum(liabilities.values()), "Manager custody differs from liabilities")
    return {
        "balances": {k: str(v) for k, v in balances.items()},
        "liabilities": {k: str(v) for k, v in liabilities.items()},
        "supply": str(supply),
        "next_job_id": reader.one("nextJobId()"),
        "next_token_id": reader.one("nextTokenId()"),
    }


def verify_jobs(reader, jobs, phase, address):
    token_id = 1
    categories = {"funded": 0, "settled": 0, "cancelled": 0}
    records = []
    for job in jobs:
        if phase == "terminal" and job["resolution"] == "cancelled":
            reader.read("getJobCore(uint256)", ["address", "address", *["uint256"] * 3, *["bool"] * 3, "uint8"],
                        (job["id"],), refusal="JobNotFound()")
            categories["cancelled"] += 1
            records.append({"id": job["id"], "status": "cancelled", "payout": str(job["payout_micro_units"])})
            continue
        values = reader.read("getJobCore(uint256)", ["address", "address", *["uint256"] * 3, *["bool"] * 3, "uint8"],
                             (job["id"],))
        require(address(values[0]) == reader.addresses["employer"]
                and values[2] == job["payout_micro_units"] and values[3] == BOND_WINDOW,
                f"job {job['id']} differs from the frozen obligation")
        spec = reader.one("getJobSpecURI(uint256)", "string", (job["id"],))
        require(spec == job["spec"], f"job {job['id']} does not bind the enrolled specification")
        record = {"id": job["id"], "employer": address(values[0]), "assigned_agent": address(values[1]),
                  "payout": str(values[2]), "duration_seconds": values[3], "assigned_at": values[4],
                  "completed": values[5], "disputed": values[6], "expired": values[7], "spec": spec}
        if phase == "funded":
            require(address(values[1]) == "0" * 40 and not any(values[5:8]),
                    f"job {job['id']} was not an independently outstanding obligation")
            categories["funded"] += 1
            record["status"] = "funded"
        else:
            require(address(values[1]) == reader.addresses["agent"] and values[5] and not values[6],
                    f"job {job['id']} did not reach expected settlement")
            owner = address(reader.one("ownerOf(uint256)", "address", (token_id,)))
            uri = reader.one("tokenURI(uint256)", "string", (token_id,))
            # The frozen constructor uses ipfs://. The released UriUtils only
            # treats the :// sequence as a scheme marker, so an urn is prefixed.
            require(owner == reader.addresses["employer"] and uri == "ipfs://" + job["delivery"],
                    f"job {job['id']} certificate NFT outcome differs")
            record.update(status="settled", token_id=token_id, owner=owner, uri=uri, delivery=job["delivery"])
            token_id += 1
            categories["settled"] += 1
        records.append(record)
    return {"counts": categories, "jobs": records}


def verify_terminal_economics(opening, terminal, jobs):
    expected = {k: int(v) for k, v in opening["balances"].items()}
    paid = 0
    for job in jobs:
        if job["resolution"] != "settled":
            continue
        payout = job["payout_micro_units"]
        reviewer = (payout * 8 // 100) // 3
        amount30, amount10 = payout * 30 // 100, payout * 10 // 100
        expected["employer"] -= payout
        expected["recipient30"] += amount30
        expected["recipient10"] += amount10
        for role in REVIEWERS:
            expected[role] += reviewer
        expected["agent"] += payout - 3 * reviewer - amount30 - amount10
        paid += 1
    require(terminal["balances"] == {k: str(v) for k, v in expected.items()}
            and terminal["supply"] == opening["supply"] and not any(map(int, terminal["liabilities"].values()))
            and terminal["next_job_id"] == 2 + len(jobs) and terminal["next_token_id"] == 1 + paid,
            "terminal outcome disagrees with independent balance, reward and bond arithmetic")


def enrolled_batch_material(crypto, key_for):
    """Reproduce the stock valueless policy with already enrolled public handles."""
    from sovereign_compute.batch_campaign import COUNT

    seats = tuple(f"validator-{index}" for index in range(COUNT))
    governors = tuple(f"governor-{index}" for index in range(COUNT))
    accounts = tuple(f"{role}-{index}" for role in ("sponsor", "worker", "reviewer")
                     for index in range(COUNT)) + ("arbiter", "collector")
    keys = {role: key_for(role) for role in (*seats, *governors, *accounts)}
    policies = {role: ledger.make_policy(pair.values()) for role, pair in keys.items()}
    genesis = ledger.make_genesis(
        {role: {"balance": 0 if role == "collector" else 20_000, "policy": policies[role]} for role in accounts},
        {role: policies[role] for role in seats}, "SOVEREIGN Compute qualification",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={role: policies[role] for role in governors},
        native_fees={"collector": "collector", "registration": 3, "transfer": 2},
    )
    return crypto, seats, keys, genesis


class Campaign:
    def __init__(self, public, fixture, binding, lane, *, archive=None):
        self.public, self.fixture, self.binding, self.lane = public, fixture, binding, lane
        self.archive = archive

    def proposal(self, role, signature, arguments, *, target=None):
        parent = self.fixture.ledger
        reader = self.lane.Reader(parent, self.binding)
        target = reader.manager if target is None else target
        payload = native_sdk.proposal(parent, reader.actors[role], "evm_call", {
            "to": target, "code": reader.codes[target], "data": self.lane.calldata(signature, arguments),
            "gas": GAS, "value": 0,
        })["payload"]
        body = parent.transaction("compute", reader.actors[role], payload, valid_for=1)
        return body, parent.state["certified_time"]["timestamp"] + 1

    def submit(self, role, signature, arguments, *, target=None):
        return self.certify(*self.proposal(role, signature, arguments, target=target))

    def sign_packet(self, body):
        parent = self.fixture.ledger
        require(parent.transaction("compute", body["actor"], body["payload"], valid_for=1) == body,
                "campaign signing proposal no longer matches the certified parent")
        auth = wallet.sign_message(parent.crypto, self.fixture.keys[body["actor"]], ledger.tx_message(body))
        require(set(auth) == set(ledger.PQ_ONLY_ALGORITHMS), "campaign requires both native PQ families")
        return ledger.envelope(body, auth)

    def certify(self, body, timestamp):
        return self.include_packet(self.sign_packet(body), timestamp)

    def include_packet(self, packet, timestamp):
        parent = self.fixture.ledger
        self.fixture.include(packet, timestamp=timestamp)
        seal = self.fixture.seals.pop()
        current = self.fixture.ledger
        if self.archive is None:
            wallet.write_json(self.public / "seals" / f"{current.height:08d}.json", seal)
        else:
            self.archive(current.height, seal)
        return parent, current, seal["native_block"], transaction_id(packet)

    def baseline(self):
        lane = self.lane
        frozen, reference = lane.references()
        reading = lane.Reader(self.fixture.ledger, self.binding)
        lane.opening_checks(reading, frozen)
        points = reading.addresses | {"manager": reading.manager, "token": reading.token}
        geth_points = reference["roles"] | {"manager": reference["manager"], "token": reference["token"]}
        steps = lane.geth_steps(frozen["workload"], reference)
        calls = lane.unsigned_calls(reading, frozen, reference)
        for call, expected in zip(calls, steps, strict=True):
            before, after, block, _ = self.certify(call["body"], call["certified_unix"])
            lane.verify_call(before, after, block, call, points, geth_points, expected)
        reader = lane.Reader(self.fixture.ledger, self.binding)
        confirm = lane.terminal_checks(reader, frozen, reference["terminal"],
                                       calls[0]["certified_unix"], int(steps[0]["unix"]))
        require(reader.chain.height == 43 and confirm["supply_micro_units"] == 840_000_000,
                "fresh h43 workload verification did not reproduce the qualified opening")
        return reader


def storage_evidence(chain):
    from cryptogenesis import evm_storage, state_pages
    compute = chain._state["compute"]
    words = sum(len(row["storage"]) for row in compute["evm"].values())
    encoded = len(compute["evm"]) * state_pages.EVM_RECORD_RESERVE + words * evm_storage.WORD_RESERVE
    return {"accounts": len(compute["evm"]), "words": words, "evm_reserved_bytes": encoded,
            "signed_storage": chain.compute_config()["storage"]}


def crypto_for(library):
    if library is None:
        return StandardCrypto()
    require(digest(library) == PROVIDER_SHA, "refuse an unreviewed optional OpenSSL backend")
    return StandardCrypto(memory_library=library)


def replay_snapshot(history, pin, binding, lane, phase=None, jobs=()):
    history.advance(pin["height"], pin["block_id"])
    require(state_head(history.ledger) == pin, "stock replay does not match the independently pinned checkpoint")
    reader = lane.Reader(history.ledger, binding)
    result = {"checkpoint": pin, "application": application(reader), "storage": storage_evidence(history.ledger)}
    if phase:
        result.update(verify_jobs(reader, jobs, phase, lane.address))
    return result


def execution_scope(supervisor_pins):
    if supervisor_pins is None:
        return nullcontext({"supervised_exchanges": 0})
    from qualification.native_observer_replay import _broker, _load_pins
    return _broker(_load_pins(supervisor_pins))


def run(args):
    jobs = read_plan(args.plan, args.plan_sha256)
    schedule = list(normal_schedule(jobs))
    amendment = read_amendment(args.allowance_amendment, args.allowance_amendment_sha256, jobs, args.plan_sha256)
    renewals = list(allowance_steps(amendment))
    require(43 + len(schedule) + len(renewals) <= args.max_certificates <= 8000,
            "prospective operation count exceeds the bounded certificate allowance")
    require(disk_usage(args.output.parent).free >= args.minimum_free_bytes,
            "workspace does not have the explicitly allocated free-space margin")
    lane, build = research_inputs(args.research)
    envelope = None
    fixture_name = "transcendence-v1"
    if args.fee_envelope is not None:
        require(digest(args.fee_envelope) == args.fee_envelope_sha256, "wrong prospective lab fee envelope")
        envelope = wallet.read_json(args.fee_envelope)
        require(envelope == fee_envelope(jobs, args.plan_sha256, amendment),
                "lab fee envelope differs from the signed maximum")
        from .scale_fixture import build as scaled
        build = partial(scaled, fee_envelope=envelope)
        fixture_name += "-" + args.fee_envelope_sha256[:12]
    crypto = crypto_for(args.libcrypto)
    args.output.mkdir(mode=0o700)
    public = args.output / "public"
    with execution_scope(args.supervisor_pins) as worker_counts:
        _, fixture, binding = build(public, crypto, fixture_name, args.contract_repo, args.compiler_inputs,
                                    args.compiler, args.compiler_modules)
        campaign = Campaign(public, fixture, binding, lane)
        reader = campaign.baseline()
        opening = application(reader)
        if amendment is not None:
            verify_allowance_parameters(reader, amendment, jobs)
            wallet.write_json(public / "allowance-amendment.json", amendment)
        require((opening["next_job_id"], opening["next_token_id"], reader.one("maxActiveJobsPerAgent()"),
                 reader.one("validationRewardPercentage()")) == (2, 1, 3, 8)
                and not any(map(int, opening["liabilities"].values())), "qualified h43 opening differs")
        jobs_escrow = sum(job["payout_micro_units"] for job in jobs)
        require(reader.balance(reader.addresses["employer"]) >= jobs_escrow
                and reader.one("allowance(address,address)", args=(reader.addresses["employer"], reader.manager),
                               target=reader.token) >= jobs_escrow, "funded horizon exceeds enrolled token budget")
        original_native_supply = sdk.native_supply(reader.chain)["total"]
        checkpoints = {"opening": {"checkpoint": state_head(reader.chain), "application": opening,
                                   "storage": storage_evidence(reader.chain)}}
        wallet.write_json(public / "baseline-terminal.json", checkpoints["opening"]["checkpoint"])
        wallet.write_json(args.output / "opening-observation.json", checkpoints["opening"])
        wallet.write_json(args.output / "opening-allowances.json", allowance_state(reader))
        print("Verified frozen h43 opening, beginning funded overlap", flush=True)
        rows = []
        funded = []
        refusal = None
        started = perf_counter_ns()

        def operation(step):
            timings_at = perf_counter_ns()
            phase, role, signature, params, job = step
            target, values = call_destination(binding, phase, params)
            before, after, _, tx = campaign.submit(role, signature, values, target=target)
            receipt = after._state["compute"]["receipts"][tx]
            meter, evm = receipt["evm_meter"], receipt.get("evm", {})
            actor = binding["roles"][role]
            require(before._state["accounts"][actor]["balance"] - after._state["accounts"][actor]["balance"]
                    == receipt["fee"], "signed native application fee failed balance reconciliation")
            row = {"phase": phase, "role": role, "job": job["id"], "height": after.height,
                   "block_id": after.tip, "transaction": tx, "status": receipt["status"],
                   "native_fee": receipt["fee"], "gas": meter["charged_gas"], "gas_reservation": meter["gas_limit"],
                   "settlement": meter["settlement"], "evm_outcome": evm.get("outcome"),
                   "reservation": storage_evidence(after), "elapsed_ns": perf_counter_ns() - timings_at}
            if row["status"] != "committed":
                row["refusal_receipt"] = receipt
            rows.append(row)
            with (args.output / "certified-operations.jsonl").open("ab") as output:
                output.write(canonical(row) + b"\n")
            return row

        for step in schedule[:len(jobs)]:
            row = operation(step)
            if row["status"] != "committed":
                refusal = row
                break
            funded.append(step[-1])
            if len(funded) % 50 == 0:
                wallet.write_json(args.output / "certified-funding-progress.json",
                                  {"funding_calls_committed": len(funded), "last_block_id": row["block_id"],
                                   "height": row["height"], "storage": row["reservation"]}, replace=True)
                print(f"Certified {len(funded)} funding calls at h{row['height']}", flush=True)
        current = fixture.ledger
        funded_reader = lane.Reader(current, binding)
        funded_state = application(funded_reader)
        peak = sum(job["payout_micro_units"] for job in funded)
        require(int(funded_state["liabilities"]["lockedEscrow"]) == peak
                and funded_state["next_job_id"] == 2 + len(funded), "funded checkpoint disagrees with certified obligations")
        checkpoints["funded"] = {"checkpoint": state_head(current), "application": funded_state,
                                 "storage": storage_evidence(current),
                                 **verify_jobs(funded_reader, funded, "funded", lane.address)}
        write_evidence(args.output / "funded-observation.json", checkpoints["funded"])
        wallet.write_json(args.output / "funded-allowances.json", allowance_state(funded_reader))
        print(f"Funded {len(funded)} Jobs simultaneously at h{current.height}; escrow {peak}", flush=True)

        terminal_refusal = None
        active_renewals = renewals if len(funded) == len(jobs) else []
        for step in [*active_renewals, *terminal_schedule(funded)]:
            row = operation(step)
            if row["status"] != "committed":
                terminal_refusal = row
                break
            if step[0] == "approve_allowance":
                reader = lane.Reader(fixture.ledger, binding)
                require(allowance_state(reader)[step[1]] == step[3][1] and application(reader) == funded_state,
                        "prospective approval changed custody or did not set the exact finite allowance")
        current = fixture.ledger
        terminal_reader = lane.Reader(current, binding)
        terminal = application(terminal_reader)
        terminal_scope = (verify_jobs(terminal_reader, funded, "terminal", lane.address)
                          if terminal_refusal is None else None)
        if terminal_scope is not None:
            verify_terminal_economics(opening, terminal, funded)
        require(sdk.native_supply(current)["total"] == original_native_supply, "native supply changed")
        checkpoints["terminal"] = {"checkpoint": state_head(current), "application": terminal,
                                   "storage": storage_evidence(current), "observed": terminal_scope}
        wallet.write_json(public / "terminal.json", checkpoints["terminal"]["checkpoint"])
        report = {"schema": "sovereign.agijobmanager-transcendence-native.v1",
                  "canonical": RC9, "fixture_source": RESEARCH, "application_commit": APPLICATION,
                  "plan_sha256": args.plan_sha256, "planned_jobs": len(jobs), "funded_jobs": len(funded),
                  "fee_envelope_sha256": args.fee_envelope_sha256,
                  "allowance_amendment_sha256": args.allowance_amendment_sha256,
                  "peak_funded_escrow_micro_units": peak, "funding_refusal": refusal,
                  "terminal_refusal": terminal_refusal, "terminal_reconciled": terminal_scope is not None,
                  "checkpoints": checkpoints, "native_supply": str(original_native_supply),
                  "certified_operations": len(rows), "native_fees": sum(row["native_fee"] for row in rows),
                  "native_actor_balances": {role: current._state["accounts"][actor]["balance"]
                                            for role, actor in binding["roles"].items()},
                  "raw_operations_sha256": digest(args.output / "certified-operations.jsonl"),
                  "elapsed_ns": perf_counter_ns() - started, **worker_counts,
                  "scope": "Local actual dual-PQ certificates under common administration; logical certified slots, no elapsed-day or distributed-service claim."}
    write_evidence(args.output / "native-result.json", report)
    print(f"Terminal h{report['checkpoints']['terminal']['checkpoint']['height']}, stock replay pending", flush=True)


def verify_operation(history, row, step, binding, lane):
    phase, role, signature, params, job = step
    before = history.ledger
    actor = binding["roles"][role]
    require(row["height"] == before.height + 1 and row["phase"] == phase and row["job"] == job["id"]
            and row["role"] == role, "raw native trace disagrees with prospective sequence")
    seal = history.read_seal(row["height"])
    packet, = seal["native_block"]["body"]["transactions"]
    body = packet["body"]
    message = body["payload"]["input"]
    target, values = call_destination(binding, phase, params)
    require(transaction_id(packet) == row["transaction"] and body["actor"] == actor
            and message["to"] == target and message["data"] == lane.calldata(signature, values),
            "certified transaction disagrees with the frozen exact application call")
    history.advance(row["height"], row["block_id"])
    chain = history.ledger
    receipt = chain._state["compute"]["receipts"][row["transaction"]]
    meter = receipt["evm_meter"]
    require((receipt["fee"], receipt["status"], meter["charged_gas"], meter["gas_limit"], meter["settlement"],
             receipt.get("evm", {}).get("outcome"))
            == (row["native_fee"], row["status"], row["gas"], row["gas_reservation"], row["settlement"], row["evm_outcome"])
            and before._state["accounts"][actor]["balance"] - chain._state["accounts"][actor]["balance"]
            == receipt["fee"] and storage_evidence(chain) == row["reservation"],
            "keyless replay fee, meter, execution status or state reservation differs")
    if receipt["status"] != "committed":
        require(receipt == row["refusal_receipt"], "keyless replay does not match the retained certified refusal")


def verify_trace(history, rows, steps, binding, lane, output, funded_pin, funded):
    funded_state = None
    for row, step in zip(rows, steps, strict=True):
        verify_operation(history, row, step, binding, lane)
        if row["height"] == funded_pin["height"]:
            funded_state = replay_snapshot(history, funded_pin, binding, lane, "funded", funded)
            write_evidence(output / "native-stock-funded.json", funded_state, replace=True)
            print(f"Stock verified funded checkpoint h{row['height']}", flush=True)
        if step[0] == "approve_allowance" and row["status"] == "committed":
            reader = lane.Reader(history.ledger, binding)
            require(funded_state is not None and allowance_state(reader)[step[1]] == step[3][1]
                    and application(reader) == funded_state["application"], "stock replay allowance effect differs")
    require(funded_state is not None, "funded checkpoint is outside the exact certified schedule")
    return funded_state


def verify_funding_prefix(args):
    jobs = read_plan(args.plan, args.plan_sha256)
    lane, _ = research_inputs(args.research)
    require(digest(args.trace_snapshot) == args.expected_trace_sha256, "wrong exact funded prefix trace")
    with args.trace_snapshot.open("rb") as trace:
        rows = [json.loads(line) for line in trace]
    require(0 < len(rows) <= len(jobs) and all(row["phase"] == "fund" for row in rows)
            and all(row["status"] == "committed" for row in rows[:-1]),
            "funded prefix trace must contain only sequential funding and at most a last refusal")
    public = args.output / "public"
    pin = wallet.read_json(args.output / "opening-observation.json")["checkpoint"]
    binding = wallet.read_json(public / "binding.json")
    genesis = wallet.read_json(public / "genesis.json")
    started = perf_counter_ns()
    with (execution_scope(args.supervisor_pins) as worker_counts,
          closing(NativeHistory(genesis, pin["chain_id"], seal_reader(public / "seals"), retain_blocks=False,
                                backend=crypto_for(args.libcrypto))) as history):
        opening = replay_snapshot(history, pin, binding, lane)
        opening_allowances = allowance_state(lane.Reader(history.ledger, binding))
        for row, step in zip(rows, list(normal_schedule(jobs))[:len(rows)], strict=True):
            verify_operation(history, row, step, binding, lane)
        count = len(rows) - (rows[-1]["status"] != "committed")
        funded = jobs[:count]
        current = history.ledger
        observed = replay_snapshot(history, state_head(current), binding, lane, "funded", funded)
        funded_allowances = allowance_state(lane.Reader(current, binding))
        escrow = sum(job["payout_micro_units"] for job in funded)
        require(int(observed["application"]["liabilities"]["lockedEscrow"]) == escrow
                and observed["application"]["next_job_id"] == 2 + count
                and funded_allowances == opening_allowances | {"employer": opening_allowances["employer"] - escrow},
                "verified funded prefix does not match the frozen application obligations")
    worker = "stock" if args.supervisor_pins is None else "opt-in-supervised-lab"
    write_evidence(args.receipt, {"schema": "sovereign.agijobmanager-transcendence-native-funding-readback.v1",
        "completed_full_funding": count == len(jobs), "application": APPLICATION, "canonical": RC9,
        "plan_sha256": args.plan_sha256, "funded_jobs": count, "terminal_reconciled": False,
        "keyless": True, "raw_operations_sha256": args.expected_trace_sha256,
        "funding_refusal": rows[-1] if count != len(rows) else None,
        "elapsed_ns": perf_counter_ns() - started, "opening": opening, "funded": observed,
        "opening_allowances": opening_allowances, "funded_allowances": funded_allowances,
        "worker": worker, "supervisor_input_sha256": None if args.supervisor_pins is None else digest(args.supervisor_pins),
        **worker_counts})
    print(f"Verified funded prefix of {count} Jobs at h{observed['checkpoint']['height']} ({worker})", flush=True)


def verify(args):
    jobs = read_plan(args.plan, args.plan_sha256)
    amendment = read_amendment(args.allowance_amendment, args.allowance_amendment_sha256, jobs, args.plan_sha256)
    lane, _ = research_inputs(args.research)
    report_path = args.output / "native-result.json"
    trace_path = args.output / "certified-operations.jsonl"
    if args.expected_report_sha256 is not None:
        require(digest(report_path) == args.expected_report_sha256, "wrong independently retained native report")
        report = read_evidence(report_path)
        require(report["plan_sha256"] == args.plan_sha256 and report["planned_jobs"] == len(jobs),
                "native report does not bind the enrolled workload")
        require(report.get("allowance_amendment_sha256") == args.allowance_amendment_sha256,
                "native report does not bind the prospective allowance amendment")
        funded = jobs[:report["funded_jobs"]]
        expected = report["checkpoints"]
        trace_sha = report["raw_operations_sha256"]
        failure = report["funding_refusal"]
        steps = list(normal_schedule(funded))
        if failure is not None:
            steps.insert(len(funded), list(normal_schedule(jobs))[len(funded)])
    else:
        # A producer may stop after the final seal but before its application
        # report. Verify that exact retained trace without creating new effects.
        require(not report_path.exists(), "use the completed report pin when it exists")
        report = None
        trace_sha = args.expected_trace_sha256
        funded = jobs
        steps = list(normal_schedule(jobs))
        expected = {stage: read_evidence(args.output / f"{stage}-observation.json")
                    for stage in ("opening", "funded")}
    if amendment is not None and len(funded) == len(jobs):
        steps[len(funded):len(funded)] = allowance_steps(amendment)
    require(digest(trace_path) == trace_sha, "raw operations do not match the independent trace commitment")
    with trace_path.open("rb") as trace:
        rows = [json.loads(line) for line in trace]
    require(len(rows) <= len(steps) and (report is not None or len(rows) == len(steps)),
            "native trace does not contain the required number of operations")
    require(report is not None or all(row["status"] == "committed" for row in rows),
            "report recovery only accepts a complete committed terminal schedule")
    public = args.output / "public"
    binding = wallet.read_json(public / "binding.json")
    genesis = wallet.read_json(public / "genesis.json")
    chain_id = expected["opening"]["checkpoint"]["chain_id"]
    started = perf_counter_ns()
    with closing(NativeHistory(genesis, chain_id, seal_reader(public / "seals"), retain_blocks=False,
                               backend=crypto_for(args.libcrypto))) as history:
        native_supply = str(sdk.native_supply(history.ledger)["total"])
        opening = replay_snapshot(history, expected["opening"]["checkpoint"], binding, lane)
        if amendment is not None:
            verify_allowance_parameters(lane.Reader(history.ledger, binding), amendment, jobs)
        require(opening == expected["opening"], "opening application differs on stock replay")
        peak = verify_trace(history, rows, steps[:len(rows)], binding, lane, args.output,
                            expected["funded"]["checkpoint"], funded)
        require(peak == expected["funded"], "funded application differs on stock replay")
        terminal = replay_snapshot(history, state_head(history.ledger), binding, lane)
        scope = (verify_jobs(lane.Reader(history.ledger, binding), funded, "terminal", lane.address)
                 if report is None or expected["terminal"]["observed"] is not None else None)
        terminal["observed"] = scope
        if scope is not None:
            verify_terminal_economics(opening["application"], terminal["application"], funded)
        require(str(sdk.native_supply(history.ledger)["total"]) == native_supply,
                "stock replay native supply differs")
        if report is not None:
            require(terminal == expected["terminal"] and native_supply == report["native_supply"],
                    "stock replay terminal state or economic observations differ")
        balances = {name: history.ledger._state["accounts"][actor]["balance"]
                    for name, actor in binding["roles"].items()}
    receipt = {"schema": "sovereign.agijobmanager-transcendence-native-stock.v1",
               "verified": True, "native_report_sha256": args.expected_report_sha256,
               "keyless": True, "worker": "stock", "raw_operations_sha256": trace_sha,
               "checkpoints": {"opening": opening, "funded": peak, "terminal": terminal},
               "funded_jobs": len(funded), "terminal_reconciled": scope is not None,
               "peak_funded_escrow_micro_units": int(peak["application"]["liabilities"]["lockedEscrow"]),
               "native_supply": native_supply, "native_actor_balances": balances,
               "native_fees": sum(row["native_fee"] for row in rows), "certified_operations": len(rows),
               "elapsed_ns": perf_counter_ns() - started}
    write_evidence(args.output / "native-stock-replay.json", receipt)
    print(f"Verified {receipt['certified_operations']} exact operations through h{terminal['checkpoint']['height']}",
          flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("run", run), ("verify", verify), ("verify-funding-prefix", verify_funding_prefix)):
        command = commands.add_parser(name)
        command.set_defaults(handler=handler)
        for parameter in ("plan", "research", "output"):
            command.add_argument("--" + parameter, type=Path, required=True)
        command.add_argument("--plan-sha256", required=True)
        command.add_argument("--libcrypto", type=Path)
        if name != "verify-funding-prefix":
            command.add_argument("--allowance-amendment", type=Path)
            command.add_argument("--allowance-amendment-sha256")
        if name == "run":
            for parameter in ("contract-repo", "compiler-inputs", "compiler", "compiler-modules"):
                command.add_argument("--" + parameter, type=Path, required=True)
            command.add_argument("--max-certificates", type=int, default=120)
            command.add_argument("--minimum-free-bytes", type=int, default=256 * 1024 * 1024)
            command.add_argument("--supervisor-pins", type=Path)
            command.add_argument("--fee-envelope", type=Path)
            command.add_argument("--fee-envelope-sha256")
        elif name == "verify":
            pins = command.add_mutually_exclusive_group(required=True)
            pins.add_argument("--expected-report-sha256")
            pins.add_argument("--expected-trace-sha256")
        else:
            command.add_argument("--trace-snapshot", type=Path, required=True)
            command.add_argument("--receipt", type=Path, required=True)
            command.add_argument("--expected-trace-sha256", required=True)
            command.add_argument("--supervisor-pins", type=Path)
    args = parser.parse_args()
    if args.command != "verify-funding-prefix" and (args.allowance_amendment is None) != (args.allowance_amendment_sha256 is None):
        parser.error("the allowance amendment requires a pinned exact JSON schedule")
    if args.command == "run":
        if (args.fee_envelope is None) != (args.fee_envelope_sha256 is None):
            parser.error("fee-envelope expansion requires an independently pinned exact JSON envelope")
        if args.minimum_free_bytes < 256 * 1024 * 1024:
            parser.error("select at least a 256 MiB output margin")
    args.handler(args)


if __name__ == "__main__":
    main()
