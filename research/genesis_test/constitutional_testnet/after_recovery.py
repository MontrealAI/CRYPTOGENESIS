"""Disposable v1, H620 -> installed cold reopen -> H621. No real keys or network."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from cryptogenesis import codec, crypto, ledger, wallet
from cryptogenesis.test_recovery import recover
from qualification.v888_evidence.grow_fixture import AMOUNTS, snapshot, renewal


def check(ok):
    if not ok:
        raise ValueError("continuity mismatch")


def readback(directory, digest):
    return recover("transfers", directory/"restored"/"verified", directory/"fixture.json", digest, cold=True)


def exercise(root):
    root.mkdir(mode=0o700)
    backend = crypto.OpenSSLCrypto()
    names = ("v1", "v2", "v3", "v4")
    keys = {n: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for n in (*names, *AMOUNTS)}
    accounts = {n: dict(balance=bps * 10**14, policy=ledger.make_policy(keys[n].values()))
                for n, bps in AMOUNTS.items()}
    genesis = ledger.make_genesis(accounts, {n: ledger.make_policy(keys[n].values()) for n in names},
        name="Disposable recovery check", native_asset=dict(symbol="TEST", decimals=9),
        native_fees=dict(collector="treasury", transfer=9, registration=14))
    chain = ledger.Ledger(genesis, crypto=backend)
    policies = [renewal._fixture_policy(chain.chain_id, i+1, ledger.PQ_ONLY_ALGORITHMS, backend)
                for i in range(2)]
    source = root/"building"
    prior = None
    receipts = []
    with source.open("xb") as stream:
        stream.write(codec.canonical(dict(format="cryptogenesis.archive.v1", genesis=genesis)) + b"\n")
        for h in range(1, 622):
            sender, receiver = ("network-security", "ecosystem") if h % 2 else ("ecosystem", "network-security")
            if h == 621:
                # Parent owns only disposable credentials. Recover in a second, fresh interpreter.
                expected = subprocess.check_output([sys.executable, "-IB", __file__, str(folder), digest])
                check(codec.loads(expected) == dict(height=chain.height, tip=chain.tip, state=chain.state_commitment()))
                del chain
                _, chain = readback(folder, digest)
                sender, receiver = "founder", "frontier-reserve"
            intent = chain.transaction("transfer", sender, {"to": receiver, "amount": 1000003*h}, valid_for=2)
            tx = ledger.envelope(intent, wallet.sign_message(backend, keys[sender], ledger.tx_message(intent)))
            body = chain.prepare_block([tx])
            cert = {n: wallet.sign_message(backend, keys[n], ledger.block_message(body))
                    for i, n in enumerate(names) if i != h % 4}
            block = dict(body=body, certificate=cert)
            chain.commit(block)
            stream.write(codec.canonical(block) + b"\n")
            if h % 100 == 0:
                print("committed", h, flush=True)
            if h in (620, 621):
                stream.flush()
                folder = root/str(h)
                folder.mkdir(mode=0o700)
                pin = snapshot(folder, source, chain, backend, policies, prior, h-620)
                prior = folder/"retained"
                manifest = folder/"fixture.json"
                manifest.write_bytes(codec.canonical(pin)+b"\n")
                digest = sha256(manifest.read_bytes()).hexdigest()
                record, _ = recover("transfers", folder, manifest, digest, restore=folder/"restored")
                check(record["state"] == chain.state_commitment() and record["height"] == h)
                receipts.append(record)
                print(json.dumps(record, sort_keys=True), flush=True)
    source.unlink()
    before, after = receipts
    check(before["receipt"] == after["receipt"] and after["fees"] == before["fees"]+9)
    check(after["supply_atoms"] == before["supply_atoms"] == 10**18)
    check(before["balances"]["founder"] - after["balances"]["founder"] == 621*1000003+9)
    check(after["balances"]["frontier-reserve"] - before["balances"]["frontier-reserve"] == 621*1000003)
    with (root/"621"/"restored"/"verified"/"receipts.jsonl").open("rb") as f:
        for _ in range(620):
            check(bool(f.readline()))
        check(f.readline() and not f.read(1))
    print("PASS — disposable v1 transfer after installed recovery")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        exercise(Path(sys.argv[1]))
    else:
        result, _ = readback(Path(sys.argv[1]), sys.argv[2])
        print(json.dumps({k: result[k] for k in ("height", "tip", "state")}))
