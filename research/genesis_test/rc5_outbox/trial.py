"""Linux TEST fixtures. All signatures come from newly generated disposable keys."""
from hashlib import sha256
from multiprocessing import get_context
import json
import shutil
import subprocess
import sys
from unittest.mock import patch
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from recover import NativeHistory, review
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.wallet_local import LocalWalletState
from cryptogenesis.submission import transaction_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def fixture(count):
    crypto = StandardCrypto()
    actors = [f"visitor-{i}" for i in range(count)]
    seats = [f"seat-{i}" for i in range(4)]
    owners = [f"governor-{i}" for i in range(4)]
    accounts = [*actors, "destination", "fees", "reserve"]
    keys = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for n in [*accounts, *seats, *owners]}

    def policy(n):
        return ledger.make_policy(keys[n].values())

    balances = {n: 25 for n in actors}
    balances["reserve"] = 10000 - 25 * count
    genesis = ledger.make_genesis(
        {n: dict(balance=balances.get(n, 0), policy=policy(n)) for n in accounts},
        {n: policy(n) for n in seats}, name="Disposable TEST outbox",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={n: policy(n) for n in owners}, native_asset=dict(symbol="TEST", decimals=0),
        native_fees=dict(collector="fees", transfer=9, registration=14))
    initial = StandardNativeLedger(genesis, crypto)
    producer = SealingFixture(initial, seats, {n: keys[n] for n in seats})

    def transfer(actor, amount):
        body = initial.transaction("transfer", actor, dict(to="destination", amount=amount))
        item = ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))
        preview_at_head(initial, [item])
        return item

    return producer, [transfer(n, 2) for n in actors], transfer(actors[0], 3)


def crash(root, chain, item, after):
    # Exit after the original file fsync, immediately before or after link(2).
    real = os.link

    def link(source, dest):
        if after:
            real(source, dest)
        os._exit(82 if after else 81)

    os.link = link
    LocalWalletState(root).stage(chain, item)
    raise AssertionError("missed publication boundary")


def interrupt(root, chain, items):
    ctx = get_context("spawn")
    workers = [ctx.Process(target=crash, args=(root, chain, item, i % 2))
               for i, item in enumerate(items)]
    for worker in workers:
        worker.start()
    for i, worker in enumerate(workers):
        worker.join(60)
        if worker.is_alive():
            worker.kill()
            worker.join()
        require(worker.exitcode == 81 + i % 2, "wrong interruption point")
    local = LocalWalletState(root)
    expected = [transaction_id(item) for item in items]
    require(sorted(expected[1::2]) == local.pending(chain), "control catalog")
    pending = local._network(chain) / "pending"
    require(len(list(pending.glob(".cryptogenesis-*"))) == len(items), "hidden evidence")
    print(f"CONTROL {len(items)} exits, {len(expected[1::2])} listed, {len(expected[::2])} staging only")
    return pending, expected


def trial(root, count=16):
    producer, items, other = fixture(count)
    genesis = producer.ledger.genesis
    chain = producer.ledger.chain_id
    pending, ids = interrupt(root/"local", chain, items)
    seals = root/"seals"
    seals.mkdir(mode=0o700)

    def check(height, tip, expected=ids):
        return review(pending, genesis, seals, chain, height, tip, expected=expected)

    initial = check(0, chain)
    require(initial["status"] == "unresolved" and len(initial["records"]) == count, "all staged")
    require(all(row["receipt"] is None for row in initial["records"]), "staging is not a receipt")
    require(sum(row["listed"] for row in initial["records"]) == count//2, "listed count")
    require(sum(row["file_names"] for row in initial["records"]) == count+count//2, "alias count")
    print(f"PASS {count} unique pending IDs, {count//2} recovered from hidden files, {count//2} alias pairs")

    # Independently construct certified fixture history from original in-memory
    # requests. The recovery reader cannot supply bytes to a gateway.
    settled = [i for i in range(count) if i % 4 in (0, 3)]
    for n, index in enumerate(settled, 1):
        producer.include(items[index])
        wallet.write_json(seals/f"{n:08d}.json", producer.seals[-1])
    height, tip = producer.ledger.height, producer.ledger.tip
    result = check(height, tip)
    require(result["status"]=="unresolved" and not result["retry"] and not result["live"], "review")
    rows = {r["id"]: r for r in result["records"]}
    require(set(rows)==set(ids) and all(rows[i]["listed"] == bool(n%2) for n,i in enumerate(ids)), "index")
    for n, identity in enumerate(ids):
        match = rows[identity]["receipt"]
        if n in settled:
            h = settled.index(n)+1
            require(match==dict(height=h, block_id=ledger.block_id(producer.seals[h-1]["native_block"]["body"])), "receipt binding")
        else:
            require(match is None, "unconfirmed match")
    balances = producer.ledger.state["accounts"]
    require(sum(a["balance"] for a in balances.values()) == 10000 and
            balances["fees"]["balance"] == 9*len(settled) and
            balances["destination"]["balance"] == 2*len(settled), "supply and fees")
    require(check(height, tip, None)["status"]=="inventory-only", "inferred inventory completeness")
    print(f"PASS H{height} fresh native replay, {len(settled)} exact receipts, {count-len(settled)} unknown, 10000 TEST")
    return genesis, chain, pending, seals, ids, height, tip, other


def refusal_checks(root, genesis, chain, pending, seals, ids, height, tip, other):
    def before():
        return {p.name: (p.stat().st_ino, p.stat().st_nlink, p.stat().st_mtime_ns,
                         p.stat().st_ctime_ns, sha256(p.read_bytes()).digest())
                for p in pending.iterdir()}

    original = before()
    cases = []
    frozen = root/"frozen"
    frozen.mkdir(mode=0o700)
    source = next(p for p in pending.glob(".cryptogenesis-*")
                  if transaction_id(json.loads(p.read_bytes())) == ids[0])
    name = frozen/source.name
    raw = source.read_bytes()

    def check(label, *, case=frozen, expected=None, h=0, target=chain, network=chain):
        result = review(case, genesis, seals, network, h, target, expected=expected)
        require(result == dict(status="hold", retry=False, live=False, dispatch="unknown"), label)
        cases.append(label)

    check("empty")
    check("incomplete expected set", case=pending, expected=ids[:-1])
    check("duplicate expected ID", case=pending, expected=ids+[ids[0]])
    check("wrong tip", case=pending, h=height)
    check("wrong chain", case=pending, network=tip)
    check("absent seal", case=pending, h=height+1, target=tip)
    # Corrupt a copy of a valid direct certificate, leaving the native
    # transaction and all other rounds in place.
    bad = root/"bad-seals"
    shutil.copytree(seals, bad)
    first = bad/"00000001.json"
    entry = json.loads(first.read_bytes())
    entry["native_block"]["certificate"].popitem()
    first.write_bytes(canonical(entry)+b"\n")
    result = review(pending, genesis, bad, chain, height, tip, expected=ids)
    require(result["status"]=="hold" and "records" not in result, "short native quorum")
    cases.append("short native quorum")
    for label, content in (("truncated",raw[:-1]), ("partial",raw[:100]),
                           ("duplicate JSON key", b'{"body":{},'+raw[1:]),
                           ("noncanonical",b" "+raw)):
        name.write_bytes(content)
        check(label)
    altered = json.loads(raw)
    altered["body"]["payload"]["amount"] += 1
    name.write_bytes(canonical(altered)+b"\n")
    check("altered amount")
    name.write_bytes(raw)
    name.chmod(0o644)
    check("nonprivate file")
    name.chmod(0o600)
    frozen.chmod(0o755)
    check("nonprivate directory")
    frozen.chmod(0o700)
    sibling = root/"outside"
    os.link(name,sibling)
    check("external hardlink")
    sibling.unlink()
    wrong = frozen/(ids[1]+".json")
    name.rename(wrong)
    check("misnamed payment")
    wrong.rename(name)
    unexpected = frozen/"extra"
    unexpected.write_bytes(raw)
    check("unknown entry")
    unexpected.unlink()
    link = root/"alias"
    link.symlink_to(frozen, target_is_directory=True)
    check("directory link", case=link)
    name.unlink()
    name.symlink_to(source)
    check("file link")
    name.unlink()
    os.mkfifo(name,0o600)
    check("pipe")
    name.unlink()
    name.write_bytes(raw)
    conflict = frozen/(transaction_id(other)+".json")
    conflict.write_bytes(canonical(other)+b"\n")
    check("two signed intents for one nonce")
    name.unlink()
    check("unrelated payment consumed the nonce", h=height, target=tip)
    conflict.unlink()
    name.write_bytes(raw)
    advance = NativeHistory.advance

    def change_file(self,*args,**kwargs):
        result = advance(self,*args,**kwargs)
        replacement = root/"replacement"
        replacement.write_bytes(raw)
        os.replace(replacement,name)
        return result

    with patch.object(NativeHistory, "advance", change_file):
        check("byte-identical substitution during replay", h=height, target=tip)

    matched = review(frozen, genesis, seals, chain, height, tip, expected=[ids[0]])
    require(matched["status"]=="matched" and matched["records"][0]["receipt"]["height"]==1 and
            not matched["records"][0]["listed"] and not matched["retry"], "exact staged receipt")
    genesis_path = root/"genesis.json"
    wallet.write_json(genesis_path, genesis)
    command = [sys.executable, "-B", str(Path(__file__).with_name("recover.py")),
               str(frozen), str(genesis_path), str(seals), "--chain", chain, "--height", str(height), "--tip", tip]
    for extra,code,status in (([],2,"inventory-only"),(["--expected",ids[1]],2,"hold"),
                              (["--expected",ids[0]],0,"matched")):
        p = subprocess.run(command+extra, check=False, capture_output=True, timeout=90)
        require(p.returncode==code and json.loads(p.stdout)["status"]==status, "fresh process "+status)
        require(b"signatures" not in p.stdout and b"payload" not in p.stdout, "raw outbox disclosed")
    require(original==before(), "source changed")
    print("PASS",len(cases),"refusals:",", ".join(cases))
    mixed = command.copy()
    mixed[3] = str(pending)
    for identity in ids:
        mixed.extend(["--expected", identity])
    p = subprocess.run(mixed, check=False, capture_output=True, timeout=90)
    require(p.returncode==2 and json.loads(p.stdout)["status"]=="unresolved", "mixed incorrectly reported success")
    require(original==before(), "source changed during CLI")
    print("PASS 4 fresh-process CLI decisions, exact staged H1 receipt, no source change")


if __name__ == "__main__":
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        refusal_checks(root, *trial(root))
