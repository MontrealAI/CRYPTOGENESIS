"""Paired signed TEST microbenchmark for two rotating pools and one verified relay.

Four open-loop waves per arm or a separate 20-wave parallel pair. Measure one outcome per reconciled Job payout.
One administrator, SQLite journals on temporary storage and in-process proof
delivery. No live throughput, independent witness or admission credit.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Lock
from time import monotonic_ns as now, sleep, thread_time_ns
from types import SimpleNamespace
import zlib

from cryptogenesis import codec, ledger, native_federation as fed, state_pages, wallet
from cryptogenesis.wallet_storage import sync_directory
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification.distributed_peer import Peer, leader
from qualification.live_admission import LiveRoutes
from qualification.unified_network import SUSTAINED_SEAL_FORMAT, verify_certified
from qualification.validation_transcendence import require
from sovereign_compute import job_cohort, native

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import busy_192 as busy
from busy_plan import S, b, quantile
import useful_regression

SHORT = (("serial", 1), ("parallel", 2), ("serial", 2), ("parallel", 1))
LONG = (("parallel", 1), ("parallel", 2))
ORDER = SHORT
OPENING = 150
WAVES = 4
STEP = 6*S
SEED = "linked-cost-184-v1"
SHAPE = schedule.Profile(2, members=9, epochs=4)
POLICY = dict(profile=native.BATCH_PROFILE, base_fee=3, fuel_price=1,
              batch=dict(actions=2, bytes=ledger.MAX_NATIVE_BATCH_BYTES, fuel=native.MAX_FUEL, collect_ms=0),
              storage=dict(pages=state_pages.APP_PAGE_ENVELOPE, reserved_bytes=state_pages.APP_BYTE_ENVELOPE))
LIMITS = dict(block_ns=750_000_000, job_ns=10*S, recovery_ns=30*S)


def select_profile(long_pair=False):
    """Set the single process-wide experiment before creating any workers."""
    global ORDER, WAVES, SEED, OPENING
    if long_pair:
        ORDER, WAVES, SEED, OPENING = LONG, 20, "linked-cost-184-pair-v1", 450
    else:
        ORDER, WAVES, SEED, OPENING = SHORT, 4, "linked-cost-184-v1", 150


@contextmanager
def measure(row, name):
    wall, cpu = now(), thread_time_ns()
    try:
        yield
    finally:
        row[name + "_cpu_ns"] += thread_time_ns()-cpu
        row[name + "_ns"] += now()-wall


def trace(backend, row):
    """Time original signing and verification calls, keeping the existing memo."""
    sign, verify = backend.sign, backend.verify

    def signing(key, message):
        row["sign_"+key.algorithm] += 1
        with measure(row, "sign"):
            return sign(key, message)

    def checking(algorithm, *args):
        row["check_"+algorithm] += 1
        with measure(row, "verify"):
            return verify(algorithm, *args)

    backend.sign, backend.verify = signing, checking


class Journal(sqlite3.Connection):
    """Include actual SQLite FULL commit costs, separate from the cryptography."""
    def execute(self, sql, *args, **kwargs):
        if sql.startswith("SELECT"):
            return super().execute(sql, *args, **kwargs)
        with measure(self.row, "journal"):
            return super().execute(sql, *args, **kwargs)

    def __exit__(self, *args):
        with measure(self.row, "journal"):
            return super().__exit__(*args)


def certify(pool, intents, row):
    """Drive round zero through the installed peer's journal and outbox."""
    chain = pool.chain
    body = job_cohort.prepare_stage(chain, intents)
    height = body["height"]
    rules = LiveRoutes(chain, governed=True)
    commitment = rules.add(body)
    roster = sorted(chain._state["validators"])
    proposer = leader(roster, 0, height)
    voters = [proposer, *(v for v in roster if v != proposer)][:chain.quorum]
    require(len(voters) == 4, "invalid quorum")
    with ExitStack() as stack:
        peers = {}
        for role in voters:
            path = pool.journals/f"{role}-{height}.sqlite3"
            db = stack.enter_context(closing(sqlite3.connect(path, isolation_level=None, factory=Journal)))
            db.row = row
            peers[role] = Peer(role, None, db, rules, [body], pool.keys[role], SimpleNamespace(), None)
        peers[proposer].send("proposal", round=0, proposal=commitment, prior=-1)
        proposal = peers[proposer].own["proposal", 0]
        for peer in peers.values():
            peer.receive(proposal)
            peer.cast("prevote", commitment)

        def quorum(phase):
            for peer in peers.values():
                for member in peers.values():
                    peer.receive(member.own[phase, 0])
            return peers[proposer].proof(phase, 0, commitment)

        prevotes = quorum("prevote")
        for peer in peers.values():
            peer.cast("precommit", commitment, prevotes)
        precommits = quorum("precommit")
        certificate = {}
        for role, peer in peers.items():
            peer._remember_finality(precommits)
            require(peer.lock()[1] == commitment, "missing durable precommit")
            signatures = wallet.sign_message(chain.crypto, pool.keys[role], chain.finality_message(body))
            peer.send("application", proposal=commitment, signatures=signatures)
            certificate[role] = peer.own["application", None]["signatures"]
        seal = dict(format=SUSTAINED_SEAL_FORMAT, anchor=rules.anchor, proposal=proposal,
                    prevotes=prevotes, precommits=precommits, timeouts=[], prior_prevotes=None,
                    native_block=dict(body=body, certificate=certificate), candidates=[body], lock_observations=[])
    pool.chain = verify_certified(chain, seal)
    location = pool.archive/"seals"/f"{height:08d}"
    anchor = c.proof_components.anchor(chain)
    parts = c.proof_components.prepare(dict(source="peer-sync", seal=seal), "seal", anchor)
    with measure(row, "seal_write"):
        c.proof_components.publish(location, parts)
    with measure(row, "seal_fetch"):
        recovered = c.proof_components.load(location, "seal", anchor)["seal"]
        require(recovered == seal, "stored proof changed")
    dict.update(row, height=height, tip=pool.chain.tip, seal_component_bytes=parts.wire_bytes,
                envelope_bytes=len(codec.canonical(intents)))
    return recovered["native_block"]


def save(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def fetch(primary, secondary, expected):
    try:
        data = primary.read_bytes()
        standby = False
    except FileNotFoundError:
        data = secondary.read_bytes()
        standby = True
    require(sha256(data).hexdigest() == expected, "changed provider bytes")
    return data, standby


class Relay(busy.Index):
    """Serialize public history separately from the two producer backends."""
    def __init__(self, public, geneses, peers):
        super().__init__(public, geneses)
        for p in peers:
            self.history.bind(p.chain)
        self.lock = Lock()
        self.row = Counter()
        trace(self.history._backend, self.row)

    def observe(self, p, block, row, fault):
        i, height = p.slot, block["body"]["height"]
        name = f"{i}-{height}.z"
        primary, secondary = self.root/name, p.standby/name
        with measure(row, "pack"):
            raw = b.encode(dict(slot=i, block=block))+b"\n"
            data = zlib.compress(raw, 1)
            identity = sha256(data).hexdigest()
        with measure(row, "archive_write"):
            save(secondary, data)
            if not fault:
                save(primary, data)
        queued = now()
        with self.lock:
            row["relay_wait_ns"] = now()-queued
            self.row.clear()
            with measure(self.row, "relay"):
                with measure(self.row, "fetch"):
                    supplied, fallback = fetch(primary, secondary, identity)
                    item = json.loads(zlib.decompress(supplied))
                require(fallback == fault and item["slot"] == i and item["block"]["body"]["height"] == height,
                        "bad provider or slot")
                with measure(self.row, "append"):
                    self.history.append(i, item["block"])
                    require(c.checkpoint(p.chain) == c.checkpoint(self.history._sources[i]), "different head")
                if fallback:
                    with measure(self.row, "repair"):
                        save(primary, supplied)
                self.hashes.update(sha256(supplied).digest())
                self.bytes += len(raw)
                self.order.append([i, height])
            row["relay"] = dict(self.row, fallback=fallback, raw_bytes=len(raw), compressed_bytes=len(data),
                                sha256=identity)


def tasks(slot, wave):
    """Identical bounded sort, evidence and verdict, independent of signing entropy."""
    for k in range(2):
        job = f"sort-{slot}-{wave}-{k}"
        inputs = [b.pin([SEED, job, j]) for j in range(64)]
        terms = dict(job=job, spec=codec.digest("ascending-hex-v1", inputs))
        budget = dict(**terms, worker=f"worker-{k}", reviewer=f"inspector-{k}", arbiter="arbiter",
                      amount=15, expires=250)
        yield k, budget, inputs


def envelope(p, actor, kind, body):
    unsigned = p.chain.transaction("compute", actor, dict(action=kind, input=body, batch=True))
    signatures = wallet.sign_message(p.crypto, p.keys[actor], ledger.tx_message(unsigned))
    return ledger.envelope(unsigned, signatures)


def stage(k, work, phase):
    if phase == "job_commission":
        return f"sponsor-{k}", work.budget
    if phase == "job_submit":
        work.answer = sorted(work.inputs)
        work.delivery = dict(job=work.budget["job"], spec=work.budget["spec"],
                             evidence=codec.digest("sort-answer-v1", work.answer))
        return f"worker-{k}", work.delivery
    if phase == "job_review":
        require(Counter(work.answer) == Counter(work.inputs) and
                all(a <= b for a, b in zip(work.answer, work.answer[1:])), "bad sort")
        work.verdict = dict(**work.delivery, verdict=codec.digest("sort-check-v1", work.delivery))
        return f"inspector-{k}", dict(**work.verdict, approve=True)
    if phase == "job_accept":
        return f"sponsor-{k}", work.verdict
    return f"worker-{k}", dict(job=work.budget["job"])


def balance(chain, name):
    return chain._state["accounts"][name]["balance"]


def lane(pool, relay, wave, width, start, barrier):
    if barrier:
        barrier.wait(timeout=30)
    blocks, outcomes = [], []
    slot = pool.slot
    offer = list(tasks(slot, wave))
    for first in range(0, 2, width):
        begin = now()-start
        group = {k: SimpleNamespace(budget=budget, inputs=inputs, initial=balance(pool.chain, f"worker-{k}"))
                 for k, budget, inputs in offer[first:first+width]}
        ids = [task.budget["job"] for task in group.values()]
        for phase in job_cohort.STAGES:
            row = pool.row
            row.clear()
            dict.update(row, slot=slot, phase=phase, wave=wave, jobs=ids, begin_ns=now()-start)
            before = pool.crypto.verification_cache_hits
            with measure(row, "stage"):
                with measure(row, "work"):
                    requests = [stage(k, work, phase) for k, work in group.items()]
                intents = [envelope(pool, actor, phase, data) for actor, data in requests]
                with measure(row, "block"):
                    block = certify(pool, intents, row)
                fault = (wave, slot, first, phase) == (1, 0, 0, "job_review")
                relay.observe(pool, block, row, fault)
                for k, work in group.items():
                    record = pool.chain._state["compute"]["jobs"][work.budget["job"]]
                    require(record["escrow"] == (0 if phase == "job_settle" else 15), "wrong escrow")
                    if phase == "job_settle":
                        require(record["status"] == "settled" and record["verdict"] == work.verdict["verdict"]
                                and balance(pool.chain, f"worker-{k}") == work.initial+9, "unpaid Job")
            row["verification_hits"] = pool.crypto.verification_cache_hits-before
            blocks.append(dict(row))
        end = now()-start
        outcomes.extend(dict(job=job, slot=slot, wave=wave, due_ns=wave*STEP, begin_ns=begin,
                             payout_ns=end, tip=pool.chain.tip, height=pool.chain.height) for job in ids)
    return blocks, outcomes


def open_pools(root, provider):
    public = root/"history"
    public.mkdir(mode=0o700)
    peers = [busy.Pool(root, provider, SHAPE, slot, public) for slot in (0, 1)]
    for p in peers:
        p.journals = p.private/"votes"
        p.standby = root/f"backup-{p.slot}"
        p.journals.mkdir(mode=0o700)
        p.standby.mkdir(mode=0o700)
        for name in ["arbiter", *(f"{role}-{k}" for k in range(2)
                                  for role in ("sponsor", "worker", "inspector"))]:
            p.keys[name] = wallet.new_keys(p.crypto, ledger.PQ_ONLY_ALGORITHMS)
            p.raw["accounts"][name] = dict(policy=ledger.make_policy(p.keys[name].values()), balance=OPENING)
            p.raw["accounts"]["alice"]["balance"] -= OPENING
        p.raw["native_compute"] = POLICY
    require(schedule.unique_members(schedule.membership(p.roles, p.policies, p.records, p.evidence)
                                    for p in peers) == 18, "duplicate identities")
    registry, geneses = fed.partition([p.raw for p in peers], rotating=True)
    busy.write(public/"geneses.json", geneses)
    duties = busy.prepare(peers, SHAPE, geneses, SEED)
    relay = Relay(public, geneses, peers)
    held, opening = busy.connect(peers, relay, registry)
    for p in peers:
        p.row = Counter()
        trace(p.crypto, p.row)
    return peers, relay, registry, dict(duties=duties, isolated=held, opening=opening)


def percentiles(values):
    return dict(n=len(values), p50=quantile(values, 50), p95=quantile(values, 95),
                p99=quantile(values, 99), maximum=max(values))


def score(blocks, outcomes, width, cpu_ns, recovery_ns):
    scheduled = {f"sort-{slot}-{wave}-{k}": (slot, wave)
                 for slot in range(2) for wave in range(WAVES) for k in range(2)}
    require(len(outcomes) == len(scheduled) and
            {e["job"]: (e["slot"], e["wave"]) for e in outcomes} == scheduled, "missing or duplicate payout")
    require(len(blocks)*width == len(outcomes)*5 and all(len(set(r["jobs"])) == len(r["jobs"]) == width and
            0 < r["block_ns"] <= r["stage_ns"] and all(scheduled.get(job) == (r["slot"], r["wave"])
            for job in r["jobs"]) for r in blocks), "wrong stage population")
    require([(r["wave"], r["slot"], r["phase"]) for r in blocks if r["relay"]["fallback"]] ==
            [(1, 0, "job_review")], "wrong provider loss")
    for e in outcomes:
        rows = [r for r in blocks if e["job"] in r["jobs"]]
        require(tuple(r["phase"] for r in rows) == job_cohort.STAGES and
                [r["height"] for r in rows] == list(range(e["height"]-4, e["height"]+1)) and
                rows[-1]["tip"] == e["tip"] and
                e["wave"]*STEP == e["due_ns"] <= e["begin_ns"] <= rows[0]["begin_ns"] and
                rows[-1]["begin_ns"]+rows[-1]["stage_ns"] <= e["payout_ns"], "invalid payout chain")
    tails = percentiles([e["payout_ns"]-e["due_ns"] for e in outcomes])
    finality = percentiles([r["block_ns"] for r in blocks])
    pending = [sum(e["due_ns"] < t < e["payout_ns"] for e in outcomes) for t in range(STEP, (WAVES+1)*STEP, STEP)]
    flags = dict(late=pending[-1] > 0, growth=max(pending) > pending[0] or
                 sum((2*i-WAVES+1)*p for i, p in enumerate(pending)) > 0,
                 job=tails["maximum"] > LIMITS["job_ns"], block=finality["maximum"] > LIMITS["block_ns"],
                 recovery=recovery_ns > LIMITS["recovery_ns"])
    on_time = len(outcomes)-pending[-1]
    return dict(confirmed=len(outcomes), cutoff=on_time, cutoff_rate=on_time*S/(WAVES*STEP),
                outstanding_by_quarter=pending[WAVES//4-1::WAVES//4], after_drain=0,
                **({"outstanding_by_wave": pending} if WAVES > 4 else {}),
                drain_ns=max(0, max(e["payout_ns"] for e in outcomes)-WAVES*STEP),
                late=[e["job"] for e in outcomes if e["payout_ns"] > WAVES*STEP],
                cpu_ns_per_confirmed=cpu_ns/len(outcomes), block_ns=finality, scheduled_ns=tails,
                queue_ns=percentiles([e["begin_ns"]-e["due_ns"] for e in outcomes]),
                flags=[key for key, failed in flags.items() if failed])


def breakdown(blocks):
    result = {}
    for phase in job_cohort.STAGES:
        rows = [r for r in blocks if r["phase"] == phase]
        result[phase] = {k: sum(r[k] for r in rows) for k in rows[0]
                         if (k.endswith(("_ns", "_bytes")) and k != "begin_ns") or k.startswith(("sign_", "check_"))}
    result["relay"] = {k: sum(r["relay"].get(k, 0) for r in blocks)
                       for k in set().union(*(r["relay"] for r in blocks)) if k not in ("sha256", "fallback")}
    return result


def assess(arms):
    require([(a["mode"], a["width"]) for a in arms] == list(ORDER), "unmatched arms")
    result = {}
    for mode in dict.fromkeys(m for m, _ in ORDER):
        base, candidate = sorted((a for a in arms if a["mode"] == mode), key=lambda a: a["width"])
        a, z = base["score"], candidate["score"]
        reasons = list(z["flags"])
        if z["cpu_ns_per_confirmed"] >= a["cpu_ns_per_confirmed"]:
            reasons.append("cpu_regression")
        for measure_name in ("block_ns", "scheduled_ns"):
            for p in ("p95", "p99", "maximum"):
                if z[measure_name][p] > a[measure_name][p]:
                    reasons.append(measure_name + "_" + p + "_regression")
        if candidate["recovery_ns"] > base["recovery_ns"]:
            reasons.append("recovery_regression")
        result[mode] = dict(favorable=not reasons, flags=reasons,
                            cpu_saved_fraction=1-z["cpu_ns_per_confirmed"]/a["cpu_ns_per_confirmed"])
    return result


def io():
    return Counter({key: int(value) for key, value in (line.split(":") for line in
            Path("/proc/self/io").read_text().splitlines())})


def audit(peers, registry):
    for p in peers:
        jobs = p.chain._state["compute"]["jobs"]
        require(len(jobs) == 2*WAVES and all(j["status"] == "settled" and j["amount"] == 15 and
                j["escrow"] == 0 for j in jobs.values()), "missing or unfunded Job")
        for k in range(2):
            require(balance(p.chain, f"worker-{k}") == OPENING+9*WAVES and
                    balance(p.chain, f"sponsor-{k}") == OPENING-21*WAVES and
                    balance(p.chain, f"inspector-{k}") == OPENING-3*WAVES, "account mismatch")
        require(balance(p.chain, "fees") == 0 and balance(p.chain, "arbiter") == OPENING and
                sum(entry["balance"] for name, entry in p.chain._state["accounts"].items()
                    if name.startswith("payee-")) == 240+30*WAVES, "fee distribution mismatch")
    return busy.reconcile([p.chain for p in peers], registry, 2)


def execute(root, lib, mode, width, out, *, bind=()):
    t, c0 = now(), b.cpu()
    peers, relay, registry, opening = open_pools(root, lib)
    opening.update(wall_ns=now()-t, cpu_ns=b.cpu()-c0)
    public = relay.root
    disk, wire, initial_io = b.sizes(root), relay.bytes, io()
    blocks, outcomes = [], []
    cpu, start = b.cpu(), now()
    with ThreadPoolExecutor(max_workers=2) as workers:
        for wave in range(WAVES):
            sleep(max(0, (start+STEP*wave-now())/S))
            barrier = Barrier(2) if mode == "parallel" else None

            def run(i):
                if not bind:
                    return lane(peers[i], relay, wave, width, start, barrier)
                # Linux pid 0 targets the calling thread. Restore its exact mask
                # before returning to the executor, including on failed work.
                previous = os.sched_getaffinity(0)
                require(previous == set(bind), "different two-CPU allowance")
                try:
                    os.sched_setaffinity(0, {bind[i]})
                    require(os.sched_getaffinity(0) == {bind[i]}, "incorrect worker affinity")
                    rows, paid = lane(peers[i], relay, wave, width, start, barrier)
                    for row in rows:
                        row["logical_cpu"] = bind[i]
                    return rows, paid
                finally:
                    os.sched_setaffinity(0, previous)

            lanes = list(workers.map(run, (0, 1))) if barrier else [run(i) for i in (0, 1)]
            overlap = min(r[-1]["payout_ns"] for _, r in lanes)-max(r[0]["begin_ns"] for _, r in lanes)
            require((overlap > 0) == bool(barrier), "incorrect concurrency")
            for rows, paid in lanes:
                blocks.extend(rows)
                outcomes.extend(paid)
            # Preserve completed evidence even on an abrupt interruption.
            save(out/f"{mode}-{width}-wave{wave}.json", b.encode(dict(lanes=lanes, overlap_ns=max(0, overlap))))
            busy.emit(mode, width, "wave", wave+1, "confirmed", len(outcomes), "elapsed_ns", now()-start)
        sleep(max(0, (start+STEP*WAVES-now())/S))
    totals = audit(peers, registry)
    elapsed, used = now()-start, b.cpu()-cpu
    stats = io()-initial_io
    journals = [path for p in peers for path in p.journals.glob("*.sqlite3")]
    require(len(journals) == 4*len(blocks), "missing journals")
    resources = dict(cpu_ns=used, wall_ns=elapsed, rss_kib_process_high_water=busy.rss(), proc_io=stats,
                     storage_growth_bytes=b.sizes(root)-disk, relay_bytes=relay.bytes-wire,
                     journal_count=len(journals), journal_bytes=sum(j.stat().st_size for j in journals),
                     backup_bytes=sum(b.sizes(p.standby) for p in peers))
    require(resources["relay_bytes"] == sum(r["relay"]["raw_bytes"] for r in blocks) and
            all(all(r["sign_"+suite] == 13+width and r["relay"]["check_"+suite] >= 4+width
                    for suite in ledger.PQ_ONLY_ALGORITHMS) for r in blocks), "signature or byte shortfall")
    exits = busy.retire(peers, relay)
    require(totals == audit(peers, registry), "retirement changed balances")
    busy.write(public/"order.json", relay.order)
    before, previous = now(), b.cpu()
    replay = json.loads(subprocess.check_output([sys.executable, "-IB", str(HERE/"busy_192.py"), "cold", public]))
    recovery, recovery_cpu = now()-before, b.cpu()-previous
    require(replay["checkpoints"] == [c.checkpoint(p.chain) for p in peers] and
            replay["digest"] == relay.hashes.hexdigest() and replay["totals"] == totals,
            "public replay mismatch")
    return dict(mode=mode, width=width, opening=opening, resources=resources,
                totals=totals, exits=exits, replay=replay, recovery_ns=recovery, recovery_cpu_ns=recovery_cpu,
                score=score(blocks, outcomes, width, used, recovery), breakdown=breakdown(blocks),
                total_cpu_ns=b.cpu()-c0, total_wall_ns=now()-t)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pin-lanes", action="store_true",
                        help="pin each service lane within the same inherited pair for all four arms")
    parser.add_argument("--long-pair", action="store_true",
                        help="two 120-second parallel arms with a larger prepaid TEST role budget")
    args = parser.parse_args()
    select_profile(args.long_pair)
    os.umask(0o077)
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    cores = sorted(os.sched_getaffinity(0))
    require(len(cores) == 2 and b.digest(lib) == b.PROVIDER, "pin two cores and the registered provider")
    useful_regression.check(args.wheel, args.sha256)
    args.out.mkdir(mode=0o700)
    plan = dict(scope="Offline local TEST Jobs on one Linux host, two rotating pools, no live credit",
                wheel=args.sha256, provider=b.PROVIDER, seed=SEED, order=ORDER, cpus=cores,
                code={f.name: b.digest(f) for f in (Path(__file__), HERE/"busy_192.py", HERE/"busy_plan.py",
                      HERE/"pool_bench.py", HERE/"rehearsal_control.py", HERE/"useful_regression.py")},
                limits=LIMITS, shape=vars(SHAPE), policy=POLICY, waves=WAVES, step_ns=STEP,
                offer_sha256=b.pin([list(tasks(slot, wave)) for wave in range(WAVES) for slot in (0, 1)]),
                fault="Slot 0 wave 2 first review proof absent at primary. Verify backup and repair.",
                timing="Wall and thread CPU in ns. Phase timings nest. Sign and verify include all calls. "
                       "Window CPU includes both producers, relay and audit, separate setup and cold replay.",
                bytes="Logical in-process proof payloads, no WAN. Linux process I/O and retained file sizes. "
                      "Temporary storage, FULL SQLite journals and fsync. Cold interpreter, warm OS caches.",
                live_credit=0, promotion=False)
    if args.long_pair:
        require(args.pin_lanes, "use the fixed CPU assignments for the long pair")
        plan["test_per_role"] = OPENING
    if args.pin_lanes:
        plan["logical_cpus_by_slot"] = cores
    busy.write(args.out/"plan.json", plan)
    arms = []
    for mode, width in ORDER:
        with TemporaryDirectory() as tmp:
            result = execute(Path(tmp), lib, mode, width, args.out, bind=cores if args.pin_lanes else ())
        busy.write(args.out/f"{mode}-{width}.json", result)
        arms.append(result)
    useful_regression.check(args.wheel, args.sha256)
    summary = dict(comparison=assess(arms), promotion=False, live_credit=0,
                   evidence={p.name: b.digest(p) for p in sorted(args.out.glob("*.json"))})
    busy.write(args.out/"summary.json", summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
