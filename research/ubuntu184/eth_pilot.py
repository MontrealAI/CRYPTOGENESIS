"""Seven-validator calibration, one isolated fresh W1 stack. Never export work.

Requires the caller's approved Ubuntu scope, host preflight, workspace guards,
network namespace and resource supervision. Only the parent harness may invoke
run. Every credential and raw log stays in private disposable storage.
"""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

import ethereum as eth

NS = 10**9
W1 = Path(__file__).resolve().parent.parent / "workload184"


def validate(rows, duration):
    eth.check(duration == 64*NS, "pilot requires 64 seconds")
    eth.check(len({r["id"] for r in rows}) == len(rows), "duplicate offer")
    eth.check(all(type(r["due_ns"]) is int and 0 <= r["due_ns"] < duration
                  and type(r["amount"]) is int and r["amount"] > 0 for r in rows), "invalid offer")
    eth.check(all(r["due_ns"] == j*NS and not set(r).intersection(
        ("heights", "txs", "sent_ns", "included_ns", "final_ns", "checkpoint", "offchain_ns"))
        for j, r in enumerate(rows)), "invalid schedule")
    from ladder import schedule as offers
    kind = {1: "refund" if rows and rows[0]["kind"] == "refund" else "job", 34: "payment"}
    eth.check(len(rows) in kind and rows == offers(kind[len(rows)], 1, pilot=True), "unregistered pilot")
    if len(rows) == 1:
        row = rows[0]
        eth.check(row["kind"] in ("paid", "refund") and row["actor"] == "sponsor"
                  and row["to"] == ("worker" if row["kind"] == "paid" else "sponsor"), "invalid job")
        return True
    eth.check(len(rows) == 34 and all(r["kind"] in ("local", "hot")
              and r["actor"] in ("alice", "bob") and r["to"] in ("carol", "dave")
              for r in rows), "wrong payments")
    eth.check(all(x["due_ns"] < y["due_ns"] for x, y in zip(rows, rows[1:])), "bad schedule")
    return False


def stage(work, w1):
    # W1 resolves its system-allocation file relative to eth_net.py.
    src = work / "stage/research/workload184"
    gen = src.parent / "n7"
    src.mkdir(parents=True)
    for name in eth.W1:
        shutil.copyfile(w1/name, src/name)
    alloc = Path("qualification/erc4626_portability/geth-prague-system-alloc.json")
    origin = (w1.resolve().parents[1]/alloc).resolve(strict=True)
    eth.check(eth.sha(origin.read_bytes()) ==
              "5a79b3cfd610218e249892ac3dbcded3ae00621cde308f9779d47faff4f1e6e1",
              "wrong system contracts")
    target = work/"stage"/alloc
    target.parent.mkdir(parents=True)
    target.symlink_to(origin)
    pins = eth.prepare(src, gen, 7)
    spec = importlib.util.spec_from_file_location("n7_gate", gen/"eth_gate.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    return gen, gate, pins


def pause_until(t):
    remaining = t - time.monotonic_ns()
    if remaining > 0:
        time.sleep(remaining/NS)


def schedule(rows, duration, phase, send, finish, save):
    """Offers follow the immutable timebase. Receipt waits run off the dispatch thread."""
    pending = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        phase("service")
        zero = time.monotonic_ns()
        for row in rows:
            pause_until(zero + row["due_ns"])
            row.update(sent_ns=time.monotonic_ns()-zero, txs=[], heights=[], offchain_ns=0)
            send(row)
            save()
            pending.append(pool.submit(finish, row, zero))
        pause_until(zero + duration)
        phase("drain")
        deadline = zero + duration + 300*NS
        for task in pending:
            task.result(timeout=max(0, (deadline-time.monotonic_ns())/NS))
    save()
    return zero, deadline


def expected_actions(rows):
    result = {}
    for row in rows:
        count = {"paid": 5, "refund": 2}.get(row["kind"], 1)
        eth.check(len(row["txs"]) == len(row["heights"]) == count, "partial journey")
        for tx, height in zip(row["txs"], row["heights"], strict=True):
            eth.check(tx not in result and type(height) is int and height > 0, "duplicate or stale")
            result[tx] = height
    return result


def check_chain(blocks, calls, commands, first, last):
    """Keyless recheck of captured signed transactions, receipts and EL ancestry."""
    import eth_chain
    seen = set()
    parent = None
    for h, block in zip(range(first["height"], last["height"]+1), blocks, strict=True):
        eth.check(int(block["number"], 16) == h and (not parent or block["parentHash"] == parent),
                  "broken execution ancestry")
        eth_chain.verify_block(block, lambda method, tx: calls[method][tx], commands, seen)
        parent = block["hash"]
    eth.check(seen == set(commands), "missing transactions")
    for block, cp in [(blocks[0], first), (blocks[-1], last)]:
        eth.check((block["hash"], block["stateRoot"], block["receiptsRoot"]) ==
                  (cp["execution_hash"], cp["state_root"], cp["receipts_root"]), "wrong checkpoint")


def verify_group(w, p, contract, addrs, opening, expected, group, height, raw):
    import equiv_proofs
    import equiv
    from plan import ROLES
    proof = equiv_proofs.capture(w, list(expected), height)
    raw["proofs"][str(height)] = proof
    actual = equiv_proofs.verify(proof, w.eth.get_block(height).hash)
    for row in group:
        recs = [w.eth.get_transaction_receipt(tx) for tx in row["txs"]]
        eth.check([r.blockNumber for r in recs] == row["heights"], "receipt reorg")
        fee = 0
        for txid, rec in zip(row["txs"], recs, strict=True):
            eth.check(opening < rec.blockNumber <= height and rec.status == 1 and
                      w.to_hex(rec.transactionHash) == txid and
                      rec.blockHash == w.eth.get_block(rec.blockNumber).hash, "noncanonical receipt")
            gas = rec.gasUsed * rec.effectiveGasPrice
            expected[rec["from"]] -= gas
            fee += gas
        row["fee_wei"] = fee
        actor, recipient = (addrs[ROLES.index(row[field])] for field in ("actor", "to"))
        if contract is not None:
            from equiv_storage import capture_jobs
            result = equiv.readback(w, contract, addrs, *p.args_for(row), recs, height)
            raw["storage"] = capture_jobs(w, proof, contract.address, [row])
            raw["job"] = equiv.verify_balances(w, contract, addrs, opening, height, [result])
            row["economic"] = result
        else:
            tx = w.eth.get_transaction(row["txs"][0])
            eth.check(tx.to == recipient and tx["from"] == actor and tx.value == row["amount"]
                      and not tx.input and tx.blockHash == recs[0].blockHash, "bad transfer")
        expected[actor] -= row["amount"]
        expected[recipient] += row["amount"]
    eth.check(expected == actual, "fee-adjusted balance or escrow mismatch")


def trial(work, net, gate, actor_dir, rows, job, duration, phase, raw, save, alive):
    import private_run as p
    import equiv
    import equiv_proofs
    from plan import ROLES, deliver
    w = p.local()
    keys = [w.eth.account.from_key(x) for x in json.loads((actor_dir/"test-keys.json").read_text())]
    addrs = raw["addresses"] = [k.address for k in keys]
    eth.check(len(set(addrs)) == len(ROLES) == 8, "role count")
    send = p.submitter(w, keys)
    identity = gate.identity(net)
    first_head = int(gate.cl("v1/node/syncing")["data"]["head_slot"])
    first_height = int(gate.el("eth_blockNumber"), 16)

    def until(deadline, ready):
        while time.monotonic_ns() < deadline:
            alive()
            try:
                cp = gate.checkpoint()
                if ready(cp):
                    return cp
            except gate.Pending:
                pass
            time.sleep(.25)
        raise TimeoutError("finalized checkpoint deadline")

    first = raw["start"] = until(time.monotonic_ns()+420*NS, lambda c:
        c["head_slot"] > first_head and c["head_height"] > first_height)
    save()
    c = None
    opening = first["height"]
    if job:
        deployment = raw["deployment"] = send(0, 0, equiv.deployment(w, addrs), "deploy")
        save()
        dep = p.success(w, deployment)
        opening = dep.blockNumber
        raw["deployment_checkpoint"] = until(time.monotonic_ns()+300*NS,
                                              lambda cp: cp["height"] >= opening)
        eth.check(dep.blockHash == w.eth.get_block(opening).hash, "deployment reorg")
        c = equiv.contract(w, dep.contractAddress)
        raw["contract"] = c.address
        eth.check(equiv.sha(w.eth.get_code(c.address, opening)) == equiv.artifact()["runtime"],
                  "deployment runtime")
    raw["opening"] = opening
    eth.check(opening >= first["height"] and (not job or opening > first["height"]), "stale deployment")
    roster = addrs + ([c.address] if job else [])
    initial = equiv_proofs.capture(w, roster, opening)
    raw["proofs"] = {str(opening): initial}
    expected = equiv_proofs.verify(initial, w.eth.get_block(opening).hash)
    eth.check(list(expected) == roster, "opening roster")
    eth.check(gate.identity(net) == identity, "roster drift")
    pre = raw["pre"] = dict(identity=identity, checkpoint=until(time.monotonic_ns()+60*NS, lambda cp: True))
    save()

    def issue(row):
        alive()
        if job:
            idx, _, fn, value = equiv.steps(c, *p.args_for(row))[0]
            row["txs"].append(send(idx, value, fn))
        else:
            row["txs"].append(send(ROLES.index(row["actor"]), row["amount"],
                                   dest=addrs[ROLES.index(row["to"])]))

    def finish(row, zero):
        reader = p.local()
        rec = p.success(reader, row["txs"][0])
        row["heights"].append(rec.blockNumber)
        if job:
            if row["kind"] == "paid":
                row["offchain_ns"] = deliver(row)
            for idx, _, fn, value in equiv.steps(c, *p.args_for(row))[1:]:
                row["txs"].append(send(idx, value, fn))
                rec = p.success(reader, row["txs"][-1])
                row["heights"].append(rec.blockNumber)
        row["included_ns"] = time.monotonic_ns()-zero

    genesis = int(identity["genesis"]["genesis_time"])
    epoch = raw["service_epoch"] = int((time.time()-genesis)//64) + 2
    pause_until(time.monotonic_ns() + (genesis+(epoch-1)*64)*NS-time.time_ns())
    alive()
    phase("idle")
    pause_until(time.monotonic_ns()+64*NS)
    zero, deadline = schedule(rows, duration, phase, issue, finish, save)
    commands = expected_actions(rows)
    if job:
        commands[deployment] = opening
    reader = p.local()
    for height in sorted(set(row["heights"][-1] for row in rows)):
        cp = until(deadline, lambda item: item["height"] >= height)
        group = [row for row in rows if row["heights"][-1] == height]
        verify_group(reader, p, c, addrs, opening, expected, group, height, raw)
        now = time.monotonic_ns()
        eth.check(now <= deadline, "late drain")
        for row in group:
            row.update(checkpoint=cp, final_ns=now-zero)
        save()
    phase("readback")
    last = until(time.monotonic_ns()+300*NS, lambda cp:
                 cp["epoch"] >= epoch+2 and cp["slot"] >= (epoch+2)*32-1)
    post = raw["post"] = dict(identity=gate.identity(net), checkpoint=last)
    eth.check(post["identity"] == identity, "identity changed")
    save()
    blocks = [gate.el("eth_getBlockByNumber", hex(h), False)
              for h in range(first["height"], last["height"]+1)]
    calls = {m: {tx: gate.el(m, tx) for tx in commands}
             for m in ("eth_getTransactionByHash", "eth_getTransactionReceipt")}
    p.save(work/"execution.json", dict(blocks=blocks, calls=calls, commands=commands))
    check_chain(blocks, calls, commands, first, last)
    for row in rows:
        anchor = row["checkpoint"]
        eth.check(blocks[anchor["height"]-first["height"]]["hash"] == anchor["execution_hash"],
                  "intermediate checkpoint fork")
    transcript = eth.collect(7, epoch, pre, post)
    p.save(work/"duties.json", transcript)
    raw["duty_observation"] = eth.audit(transcript)
    alive()
    save()


def run(work: Path, bins: Path, rows: list[dict], duration_ns: int, phase: callable):
    eth.check({i for _, i in socket.if_nameindex()} == {"lo"}, "loopback only")
    eth.check(work.is_dir() and not work.is_symlink() and not any(work.iterdir())
              and work.stat().st_mode & 0o077 == 0, "fresh private workspace required")
    work, bins = work.resolve(), bins.resolve(strict=True)
    planned = rows
    rows = [dict(r) for r in rows]
    job = validate(rows, duration_ns)
    os.umask(0o077)
    os.environ.update(NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    import private_run as p
    gen, gate, pins = stage(work, W1)
    actor_dir, net = work/"actors", work/"net"
    public = work/"public"
    public.mkdir(mode=0o700)
    raw = dict(rows=rows, pins=pins, complete=False)
    def save():
        p.save(public/"pilot.json", raw)
    save()
    p.prepare(actor_dir)
    with (work/"launcher.log").open("xb") as log:
        proc = subprocess.Popen([sys.executable, "-B", str(gen/"eth_net.py"), str(bins),
                                 str(actor_dir/"fund.json"), str(net)],
                                stdout=log, stderr=subprocess.STDOUT, cwd=work)
        def alive():
            if proc.poll() is not None:
                raise RuntimeError("private stack stopped")
        try:
            deadline = time.monotonic()+120
            while time.monotonic() < deadline:
                alive()
                if (net/"pins.json").exists():
                    try:
                        gate.cl("v1/node/syncing")
                        gate.el("eth_blockNumber")
                        break
                    except (OSError, ValueError):
                        pass
                time.sleep(.5)
            else:
                raise TimeoutError("stack startup")
            trial(public, net, gate, actor_dir, rows, job, duration_ns, phase, raw, save, alive)
        finally:
            if net.exists():
                (net/"STOP").touch()
            save()
            status = proc.wait(timeout=120)
            eth.check(status == 0, "launcher or cleanup failed")
    readback(public, planned, completed=False)
    raw["complete"] = True
    save()
    return rows


def readback(public: Path, planned: list[dict], completed=True):
    """Recheck keyless artifacts against caller-supplied offers, trusting CL checkpoints."""
    import eth_chain
    import equiv_proofs
    import equiv
    from plan import ROLES
    from web3 import Web3
    job = validate(planned, 64*NS)
    raw = eth_chain.read(public/"pilot.json")
    execution = eth_chain.read(public/"execution.json")
    duties = eth_chain.read(public/"duties.json")
    eth.check(raw["complete"] is completed and duties["pre"] == raw["pre"]
              and duties["post"] == raw["post"] and duties["epoch"] == raw["service_epoch"]
              and duties["n"] == 7 and json.loads(json.dumps(eth.audit(duties))) == raw["duty_observation"], "duty mismatch")
    rows = raw["rows"]
    for plan, row in zip(planned, rows, strict=True):
        eth.check(all(row[k] == v for k, v in plan.items()) and
                  row["due_ns"] <= row["sent_ns"] <= row["included_ns"] <= row["final_ns"] <= 364*NS,
                  "offer changed or outside window")
    first, last = raw["start"], raw["post"]["checkpoint"]
    opening = raw["opening"]
    commands = expected_actions(rows)
    addrs = raw["addresses"]
    eth.check(len(set(addrs)) == len(addrs) == len(ROLES), "wrong roster")
    roster = addrs.copy()
    if job:
        eth.check(raw["deployment"] not in commands and opening > first["height"], "deployment")
        commands[raw["deployment"]] = opening
        roster.append(raw["contract"])
    else:
        eth.check(opening == first["height"], "wrong opening")
    calls, blocks = execution["calls"], execution["blocks"]
    eth.check(commands == execution["commands"], "commands differ")
    check_chain(blocks, calls, commands, first, last)
    start = first["height"]

    def block(h):
        eth.check(start <= h <= last["height"], "outside chain")
        return blocks[h-start]

    def verified(h):
        proof = raw["proofs"][str(h)]
        balances = equiv_proofs.verify(proof, block(h)["hash"])
        eth.check(list(balances) == roster, "wrong balance roster")
        return balances

    expected = verified(opening)
    eth.check(all(expected[a] == 10**21 for a in addrs[1:]), "wrong prefunding")
    checkpoints = [raw["pre"]["checkpoint"]] + [row["checkpoint"] for row in rows]
    if job:
        from equiv_storage import verify_jobs
        from eth_utils import keccak
        import rlp
        tx = calls["eth_getTransactionByHash"][raw["deployment"]]
        ctor = equiv.artifact()["creation"].removeprefix("0x") + "".join(
            a[2:].lower().zfill(64) for a in addrs[:4])
        eth.check(tx["from"].lower() == addrs[0].lower() and tx["to"] is None and
                  int(tx["nonce"], 16) == int(tx["value"], 16) == 0 and
                  tx["input"].lower() == "0x"+ctor.lower(), "bad deployment")
        dep = calls["eth_getTransactionReceipt"][raw["deployment"]]
        eth.check(expected[addrs[0]] == 10**21-int(dep["gasUsed"],16)*int(dep["effectiveGasPrice"],16),
                  "wrong opening sponsor balance")
        derived = keccak(rlp.encode([bytes.fromhex(addrs[0][2:]), 0]))[-20:]
        eth.check(derived == bytes.fromhex(raw["contract"][2:]) and expected[raw["contract"]] == 0,
                  "bad contract")
        contract = Web3().eth.contract(address=raw["contract"], abi=equiv.artifact()["abi"])
        checkpoints.append(raw["deployment_checkpoint"])
        eth.check(raw["deployment_checkpoint"]["height"] >= opening, "early deployment")
    else:
        eth.check(expected[addrs[0]] == 10**21, "wrong opening sponsor balance")
    for cp in checkpoints:
        b = block(cp["height"])
        eth.check(b["hash"] == cp["execution_hash"] and b["stateRoot"] == cp["state_root"]
                  and b["receiptsRoot"] == cp["receipts_root"], "checkpoint mismatch")
    for height in sorted({row["heights"][-1] for row in rows}):
        for row in (r for r in rows if r["heights"][-1] == height):
            eth.check(opening < min(row["heights"]) and max(row["heights"]) <= row["checkpoint"]["height"],
                      "outside finality")
            actor, recipient = (addrs[ROLES.index(row[k])] for k in ("actor", "to"))
            if job:
                steps = equiv.steps(contract, row["id"], row["amount"], row["spec"],
                                    row["evidence"], row["verdict"], row["kind"] == "refund")
                actions = [(addrs[i], contract.address, val, fn._encode_transaction_data())
                           for i, _, fn, val in steps]
                verify_jobs(raw["proofs"][str(height)], raw["storage"], contract.address, [row])
            else:
                actions = [(actor, recipient, row["amount"], "0x")]
            fee, previous = 0, (-1, -1)
            for txid, (sender, dest, value, data) in zip(row["txs"], actions, strict=True):
                tx = calls["eth_getTransactionByHash"][txid]
                rec = calls["eth_getTransactionReceipt"][txid]
                pos = (int(tx["blockNumber"], 16), int(tx["transactionIndex"], 16))
                eth.check(previous < pos and tx["from"].lower() == sender.lower()
                          and tx["to"].lower() == dest.lower() and int(tx["value"], 16) == value
                          and tx["input"] == data, "action differs")
                previous = pos
                cost = int(rec["gasUsed"], 16)*int(rec["effectiveGasPrice"], 16)
                expected[sender] -= cost
                fee += cost
            eth.check(row["fee_wei"] == fee, "incorrect fees")
            expected[actor] -= row["amount"]
            expected[recipient] += row["amount"]
        eth.check(expected == verified(height), "proof balance mismatch")
    return dict(offers=len(rows), transactions=len(commands), checkpoint=last["height"],
                score_eligible=False)
