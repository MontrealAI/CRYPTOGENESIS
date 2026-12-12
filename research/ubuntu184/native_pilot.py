"""Unscored seven-validator TEST calibration for W1 stock. Never publish peers/.

Only a host harness may call run(). This reader validates application votes.
Use readback(public, rows) in an isolated installation for separate keyless replay.
The W1 plan and repro modules must be on the import path.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
from hashlib import sha256
from importlib.metadata import distribution
import json
from pathlib import Path
import sqlite3
from threading import Event
from time import monotonic_ns, sleep
from zipfile import ZipFile

NS = 10**9
SEATS = tuple(f"validator-{i}" for i in range(7))
WHEEL = "ec447044f2d52266fec00bec36da96ec6883fe86e890be6014714f3a46559c1c"
FAMILIES = {"ml-dsa-65", "slh-dsa-sha2-128f"}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def installed(wheel):
    from cryptogenesis import ledger
    from qualification import live_admission_campaign
    import plan
    import repro
    require(sha256(wheel.read_bytes()).hexdigest() == WHEEL, "wrong W1 stock wheel")
    package = distribution("cryptogenesis-omega")
    for module in (ledger, live_admission_campaign):
        require(Path(module.__file__).resolve().is_relative_to(Path(package.locate_file("")).resolve()),
                "use isolated installation")
    with ZipFile(wheel) as z:
        for path in z.namelist():
            if ".dist-info/" not in path and not path.endswith("/"):
                require(z.read(path) == Path(package.locate_file(path)).read_bytes(), "installation drift " + path)
    for module, digest in [(plan, "01a584cd8b0018124da7d9e9b6f15295ad052b0df03a935abceffec91aefde7d"),
                           (repro, "f1487c8bd49250827839db806de5ae76afd7649c9c4085fcadd30fbd32928500")]:
        require(sha256(Path(module.__file__).read_bytes()).hexdigest() == digest, "W1 helper drift")


def material():
    from cryptogenesis import ledger, wallet
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from sovereign_compute import native
    from plan import ROLES
    crypto = StandardCrypto()
    people = (*ROLES, "collector")
    governors = tuple(f"governor-{i}" for i in range(4))
    keys = {r: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for r in (*people, *SEATS, *governors)}
    policies = {r: ledger.make_policy(k.values()) for r, k in keys.items()}
    genesis = ledger.make_genesis(
        {r: dict(policy=policies[r], balance=100000) for r in people}, {r: policies[r] for r in SEATS},
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        native_asset=dict(symbol="TEST", decimals=0), governors={r: policies[r] for r in governors},
        native_fees=dict(collector="collector", transfer=2, registration=5),
        native_compute=dict(profile=native.PROFILE, base_fee=2, fuel_price=1))
    return StandardNativeLedger(genesis, crypto), keys


def model(genesis):
    from cryptogenesis import ledger
    from repro import ACCOUNTS
    from sovereign_compute import native
    require(genesis["launch_profile"] == ledger.PQ_ONLY_LAUNCH_PROFILE
            and genesis["round_protocol"] == ledger.SUSTAINED_ROUND_PROFILE
            and genesis["native_asset"] == dict(symbol="TEST", decimals=0)
            and set(genesis["validators"]) == set(SEATS)
            and set(genesis["governors"]) == {f"governor-{i}" for i in range(4)}
            and not {"validator_economics", "native_batch", "financial_authority"} & genesis.keys()
            and genesis["native_fees"] == dict(collector="collector", transfer=2, registration=5)
            and genesis["native_compute"] == dict(profile=native.PROFILE, base_fee=2, fuel_price=1),
            "wrong stock TEST genesis")
    accounts = genesis["accounts"]
    balances = {r: a["balance"] for r, a in accounts.items()}
    require(balances == dict.fromkeys(ACCOUNTS, 100000), "opening balances")
    policies = [a["policy"] for a in accounts.values()] + list(genesis["validators"].values())
    require(all(set(p["keys"]) == FAMILIES and p["threshold"] == 2 for p in policies), "wrong policies")
    return balances, {}


# W1's independent role/fee/escrow checks generalized to five of seven.
def check_step(chain, seal, step, balances, jobs):
    from cryptogenesis.codec import canonical
    from qualification.unified_network import SUSTAINED_SEAL_FORMAT, verify_certified
    actor, op, data = step
    block = seal["native_block"]
    (tx,) = block["body"]["transactions"]
    signed = tx["body"]
    kind = "transfer" if op == "transfer" else "compute"
    payload = {**data, "fee": 2} if kind == "transfer" else {"action": op, "input": data, "fee": 2}
    require(seal["format"] == SUSTAINED_SEAL_FORMAT and chain.quorum == 5 and chain.validator_count == 7
            and set(tx["signatures"]) == FAMILIES and len(block["certificate"]) >= 5
            and all(set(sigs) == FAMILIES for sigs in block["certificate"].values()),
            "wrong signature route or quorum")
    require(signed["actor"] == actor and signed["kind"] == kind
            and canonical(signed["payload"]) == canonical(payload), "unexpected signed action")
    chain = verify_certified(chain, seal)
    balances[actor] -= 2
    balances["collector"] += 2
    if kind == "transfer":
        balances[actor] -= data["amount"]
        balances[data["to"]] += data["amount"]
    else:
        job = data["job"]
        if op == "job_commission":
            require(job not in jobs, "duplicate escrow")
            balances[actor] -= data["amount"]
            jobs[job] = {**{k: v for k, v in data.items() if k != "job"}, "sponsor": actor,
                         "escrow": data["amount"], "status": "open", "reason": None,
                         "evidence": None, "verdict": None, "challenge": None}
        elif op == "job_submit":
            jobs[job].update(status="submitted", evidence=data["evidence"])
        elif op == "job_review":
            jobs[job].update(status="approved", verdict=data["verdict"])
        elif op == "job_accept":
            jobs[job].update(status="accepted")
        elif op == "job_settle":
            balances["worker"] += jobs[job]["escrow"]
            jobs[job].update(status="settled", escrow=0, reason="accepted")
        elif op == "job_cancel":
            balances["sponsor"] += jobs[job]["escrow"]
            jobs[job].update(status="refunded", escrow=0, reason="worker-cancelled")
    state = chain.state
    require({k: v["balance"] for k, v in state["accounts"].items()} == balances, "account delta mismatch")
    require(state["compute"]["jobs"] == jobs, "job record or escrow mismatch")
    require(sum(balances.values()) + sum(v["escrow"] for v in jobs.values()) == 900000,
            "TEST supply mismatch")
    return chain


def select(rows, actions, busy, elapsed):
    """One pending nonce per actor. A busy actor never suppresses an unrelated offer."""
    used = set(busy)
    for row in rows:
        if row["due_ns"] > elapsed or "final_ns" in row:
            continue
        step = actions[row["id"]][len(row["heights"])]
        actor = step[0]
        if actor not in used:
            used.add(actor)
            yield row, step


def log(stream, record):
    from cryptogenesis.codec import canonical
    stream.write(canonical(record) + b"\n")
    stream.flush()


def snapshot(net):
    states = {r: net._read_status(r) for r in SEATS}
    require(all(w and w["active"] for w in states.values())
            and len({w["pid"] for w in states.values()}) == 7, "peer exit or inactive role")
    return {r: {k: w[k] for k in ("height", "pid", "tip")} for r, w in states.items()}


def journal_votes(root, chain, block):
    from cryptogenesis.codec import loads
    from cryptogenesis.ledger import block_id
    tip = block_id(block["body"])
    votes, unavailable = {}, []
    for role in SEATS:
        file = root / role / f"round-{chain.height+1}.sqlite3"
        if not file.exists():
            unavailable.append(role)
            continue
        with closing(sqlite3.connect(file.absolute().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            result = db.execute("SELECT record FROM peer_outbox WHERE name='application/None'").fetchone()
        if result:
            packet = loads(result[0])
            require(packet["proposal"] == tip and packet["validator"] == role
                    and packet["kind"] == "application", "outbox mismatch")
            votes[role] = packet["signatures"]
    return votes, unavailable


def audit_votes(chain, block, votes, counts, unavailable):
    from cryptogenesis.ledger import block_id
    included = set(block["certificate"])
    require((set(votes) | included | set(unavailable)) <= set(SEATS) and
            not set(votes).intersection(unavailable), "unknown signer or inconsistent outbox")
    for role, signatures in votes.items():
        require(set(signatures) == FAMILIES, "missing signature family")
        chain.validate_vote(block["body"], dict(validator=role, block_id=block_id(block["body"]),
                                                signatures=signatures))
    for role in SEATS:
        done = role in votes or role in included
        counts[role].update(assigned=1, included=int(role in included), performed=int(done),
                            missed=int(not done and role not in unavailable),
                            unknown=int(not done and role in unavailable))


def readback(public, plan):
    from cryptogenesis.codec import canonical, loads
    from qualification.unified_rules import StandardNativeLedger
    from repro import bind_rows
    receipt = loads((public / "receipt.json").read_bytes())
    steps, _ = bind_rows(receipt["rows"], plan)
    ids = {h: tx for row in receipt["rows"] for h, tx in zip(row["heights"], row["txs"], strict=True)}
    require(receipt["wheel"] == WHEEL and len(set(ids.values())) == len(steps), "wheel or transaction mismatch")
    genesis = loads((public / "genesis.json").read_bytes())
    reader = StandardNativeLedger(genesis)
    balances, jobs = model(genesis)
    counts = {r: Counter() for r in SEATS}
    pids = None
    with (public / "raw.jsonl").open("rb") as stream:
        for h, line in enumerate(stream, 1):
            record = loads(line)
            states = record["states"]
            current = {r: w["pid"] for r, w in states.items()}
            require(set(states) == set(SEATS) and len(set(current.values())) == 7
                    and (pids is None or current == pids)
                    and all(w["height"] >= h for w in states.values()), "worker coverage")
            pids = current
            seal = record["seal"]
            block = seal["native_block"]
            tx, = block["body"]["transactions"]
            require(sha256(canonical(tx)).hexdigest() == ids[h], "signed envelope digest mismatch")
            audit_votes(reader, block, record["outbox"], counts, record["unavailable"])
            reader = check_step(reader, seal, steps[h], balances, jobs)
            require(all(w["height"] != h or w["tip"] == reader.tip for w in states.values()),
                    "worker tip mismatch")
    require(reader.height == len(steps) and reader.tip == receipt["tip"]
            and not any(job["escrow"] for job in jobs.values()), "incomplete replay")
    return dict(credit=False, scope="application votes only", tip=reader.tip, height=reader.height,
                root=reader.state_commitment(), balances=balances, jobs=jobs,
                duties={r: dict(c) for r, c in counts.items()})


def dispatch(net, root, keys, rows, public, duration, phase, first):
    from cryptogenesis import ledger, wallet
    from cryptogenesis.codec import canonical
    from qualification.live_admission import submit
    from qualification.unified_rules import StandardNativeLedger
    from plan import native_actions, deliver
    from repro import actions as expected
    actions = {row["id"]: native_actions(row) for row in rows}
    for row in rows:
        require(actions[row["id"]] == list(expected(row)), "schedule disagreement")
        row.update(heights=[], txs=[], steps_ns=[], offchain_ns=0)
    reader = StandardNativeLedger(first.genesis)
    balances, jobs = model(first.genesis)
    pending = {}
    drained = False
    done = 0
    with (public / "raw.jsonl").open("xb") as raw, (public / "events.jsonl").open("xb") as events, \
            ThreadPoolExecutor(max_workers=7) as pool, ExitStack() as cleanup:
        phase("idle")
        start = monotonic_ns()
        while monotonic_ns() - start < 64 * NS:
            states = snapshot(net)
            require(all(w["height"] == 0 and w["tip"] == reader.tip for w in states.values()), "idle progress")
            log(events, dict(idle_ns=monotonic_ns()-start, states=states))
            sleep(.25)
        phase("service")
        zero = monotonic_ns()

        def now():
            return monotonic_ns() - zero

        # The service cut does not wait for a slow certificate read.
        cancel = Event()
        cleanup.callback(cancel.set)

        def cutoff():
            if not cancel.wait(max(0, duration - now()) / NS):
                phase("drain")
                return now()

        marker = pool.submit(cutoff)
        while done < len(rows) or not drained:
            elapsed = now()
            if elapsed >= duration and not drained:
                cut_ns = marker.result()
                drained = True
                on_cut = sum(row.get("final_ns", duration+1) <= duration for row in rows)
                log(events, dict(drain_ns=cut_ns, pending=len(rows)-on_cut))
            require(elapsed < duration + 300 * NS, "drain exhausted")
            for row, step in select(rows, actions, pending, elapsed):
                actor, action, value = step
                ingress = SEATS[("alice", "bob", "sponsor", "worker", "reviewer").index(actor)]
                kind, payload = (("transfer", value) if action == "transfer"
                                 else ("compute", dict(action=action, input=value)))
                row.setdefault("sent_ns", now())
                body = reader.transaction(kind, actor, payload)
                item = ledger.envelope(body, wallet.sign_message(first.crypto, keys[actor], ledger.tx_message(body)))
                log(events, dict(offer=row["id"], step=action, due_ns=row["due_ns"], dispatch_ns=now(), item=item))
                future = pool.submit(submit, root / ingress, item, standard=True)
                pending[actor] = (row, step, item, future)
            states = snapshot(net)
            for _, _, _, future in pending.values():
                if future.done():
                    reply = future.result()
                    require(reply["accepted"] and not reply["duplicate"], "admission refused")
            if not pending or min(w["height"] for w in states.values()) <= reader.height:
                sleep(.025)
                continue
            seal = net.collect(reader.height+1, SEATS, allow_ahead=True)
            block = seal["native_block"]
            tx, = block["body"]["transactions"]
            actor = tx["body"]["actor"]
            row, step, item, future = pending.pop(actor)
            reply = future.result(timeout=1)
            require(reply["accepted"] and not reply["duplicate"] and tx == item, "unmatched transaction")
            votes, unavailable = journal_votes(root, reader, block)
            log(raw, dict(seal=seal, outbox=votes, unavailable=unavailable, states=states))
            reader = check_step(reader, seal, step, balances, jobs)
            require(reader.tip == net.ledger.tip, "reader fork")
            stamp = now()
            require(stamp < duration + 300 * NS, "late drain")
            row["heights"].append(reader.height)
            row["txs"].append(sha256(canonical(tx)).hexdigest())
            row["steps_ns"].append(stamp)
            if step[1] == "job_commission" and row["kind"] == "paid":
                row["offchain_ns"] = deliver(row)
            if len(row["heights"]) == len(actions[row["id"]]):
                row["final_ns"] = stamp
                done += 1
            log(events, dict(observed_ns=stamp, row=row))
        return reader.tip


def validate(rows, duration):
    require(duration == 64 * NS and rows and len(set(r["id"] for r in rows)) == len(rows),
            "incorrect calibration profile")
    from ladder import schedule
    kinds = {r["kind"] for r in rows}
    require((len(rows) == 34 and kinds <= {"hot", "local"}) or
            (len(rows) == 1 and kinds <= {"paid", "refund"}), "mixed or unexpected workload")
    kind = "job" if "paid" in kinds else "refund" if "refund" in kinds else "payment"
    require(rows == schedule(kind, 1, pilot=True), "unregistered offer schedule")
    require(all(type(r["due_ns"]) is int and r["due_ns"] == i * NS
                and not set(r) & {"final_ns", "sent_ns", "heights", "txs", "steps_ns", "offchain_ns"}
                for i, r in enumerate(rows)), "wrong schedule")


def run(work: Path, wheel: Path, rows: list[dict], duration_ns: int, phase):
    from cryptogenesis.codec import canonical
    from qualification.live_admission_campaign import LiveNetwork
    installed(wheel)
    validate(rows, duration_ns)
    require(not any(work.iterdir()) and not work.stat().st_mode & 0o077, "fresh private workspace required")
    public = work / "public"
    public.mkdir(mode=0o700)
    root = work / "peers"
    first, keys = material()
    data = [dict(row) for row in rows]
    (public / "genesis.json").write_bytes(canonical(first.genesis))
    (public / "schedule.json").write_bytes(canonical(rows))
    try:
        with LiveNetwork(root, first, {k: keys[k] for k in SEATS}, tls=True, governed=True) as net:
            net.start(SEATS)
            tip = dispatch(net, root, keys, data, public, duration_ns, phase, first)
            phase("readback")
        (public / "receipt.json").write_bytes(canonical(dict(rows=data, tip=tip, wheel=WHEEL)))
        result = readback(public, rows)
        (public / "verified.json").write_bytes(canonical(result))
        return data
    except BaseException:
        (public / "partial.json").write_text(json.dumps(data, sort_keys=True))
        raise
