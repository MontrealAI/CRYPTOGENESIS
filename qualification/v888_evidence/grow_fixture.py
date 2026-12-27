"""Make a public replay fixture with disposable keys and a simulated witness clock.

This models transfers, not reserve spending authority. No operational inputs.
"""
import hashlib
import json
from pathlib import Path
import resource
import shutil
import sys
import time

from cryptogenesis import codec, crypto, history, history_renewal as renewal, ledger, wallet

AMOUNTS = {"frontier-reserve": 5000, "network-security": 2000, "ecosystem": 1500,
           "treasury": 978, "founder": 522}
HEIGHTS = (64, 512, 1280)


def snapshot(folder, source, chain, backend, policies, prior, index):
    """Construct signed fixture evidence. A separate process must audit every record."""
    current = folder / "retained"
    if prior:
        shutil.copytree(prior, current)
    else:
        current.mkdir(mode=0o700)
    old = None if not prior else renewal._read_state(prior / renewal.STATE_NAME, backend)
    policy, witnesses = policies[index]
    issued = 100 * (index + 1)
    statement = dict(schema=history.STATEMENT, chain_id=chain.chain_id,
                     policy_digest=history.policy_digest(policy), policy_version=policy["version"],
                     height=chain.height, block_id=chain.tip, state_root=chain.state_commitment(),
                     issued_at=issued, valid_until=issued+300)
    checkpoint = history.assemble([
        history._sign(n, k, statement, policy, backend) for n, k in list(witnesses.items())[:2]])
    joint = None
    if old:
        transition = renewal.renewal_statement(old["anchor"], statement)
        joint = renewal.assemble([
            renewal._make_approval(transition, side, n, k, p, backend)
            for side, (p, keys) in zip(renewal.SIDES, policies[index-1:index+1], strict=True)
            for n, k in list(keys.items())[:2]])
    evidence = renewal._evidence(policy, checkpoint, joint, issued+5, old and old["evidence_digest"])
    digest = renewal._save_evidence(current, evidence)
    record = renewal._record(policy, history.retained_anchor(statement), 1, issued+5, issued+300, digest)
    wallet.write_json(current / renewal.STATE_NAME, record, replace=bool(old))
    path = folder / "history.jsonl"
    with path.open("xb") as out, source.open("rb") as src:
        shutil.copyfileobj(src, out)
        out.write(codec.canonical(dict(format="cryptogenesis.archive.end.v1", height=chain.height,
                                       tip=chain.tip, chain_id=chain.chain_id)) + b"\n")
    with path.open("rb") as stream:
        pin = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(sha256=pin, size=path.stat().st_size, height=chain.height, tip=chain.tip,
                chain=chain.chain_id, origin=history.policy_digest(policies[0][0]),
                trust=hashlib.sha256((current / renewal.STATE_NAME).read_bytes()).hexdigest())


def generate(root):
    start = time.monotonic()
    root.mkdir(mode=0o700)
    crypto_backend = crypto.OpenSSLCrypto()
    names = ("v1", "v2", "v3", "v4")
    keys = {n: wallet.new_keys(crypto_backend, ledger.PQ_ONLY_ALGORITHMS) for n in (*names, *AMOUNTS)}
    accounts = {n: dict(balance=bps * 10**14, policy=ledger.make_policy(keys[n].values()))
                for n, bps in AMOUNTS.items()}
    genesis = ledger.make_genesis(accounts, {n: ledger.make_policy(keys[n].values()) for n in names},
        name="Offline transfer accounting only", native_asset=dict(symbol="TEST", decimals=9),
        native_fees=dict(collector="treasury", transfer=9, registration=14))
    chain = ledger.Ledger(genesis, crypto=crypto_backend)
    policies = [renewal._fixture_policy(chain.chain_id, i+1, ledger.PQ_ONLY_ALGORITHMS, crypto_backend)
                for i in range(len(HEIGHTS))]
    prior = None

    def payment(sender, receiver, amount):
        intent = chain.transaction("transfer", sender, {"to": receiver, "amount": amount},
                                   valid_for=HEIGHTS[-1]+1)
        return ledger.envelope(intent, wallet.sign_message(crypto_backend, keys[sender],
                                                          ledger.tx_message(intent)))

    # A deferred, signed payment remains outside final balances until the last block.
    deferred = payment("founder", "ecosystem", 7000000001)
    deferred_hash = hashlib.sha256(codec.canonical(deferred)).hexdigest()
    source = root / "building"
    with source.open("xb") as stream:
        stream.write(codec.canonical(dict(format="cryptogenesis.archive.v1", genesis=genesis)) + b"\n")
        for h in range(1, HEIGHTS[-1]+1):
            payers = ("frontier-reserve", "network-security", "ecosystem")
            tx = deferred if h == HEIGHTS[-1] else payment(
                payers[h % 3], payers[(h+1) % 3], 1 + h * 1000003 % 1000000007)
            body = chain.prepare_block([tx])
            cert = {n: wallet.sign_message(crypto_backend, keys[n], ledger.block_message(body))
                    for i, n in enumerate(names) if i != h % 4}
            block = dict(body=body, certificate=cert)
            chain.commit(block)
            stream.write(codec.canonical(block) + b"\n")
            if h in HEIGHTS:
                stream.flush()
                folder = root / str(h)
                folder.mkdir(mode=0o700)
                pin = snapshot(folder, source, chain, crypto_backend, policies, prior, HEIGHTS.index(h))
                prior = folder / "retained"
                pin["deferred"] = deferred_hash
                (folder / "fixture.json").write_text(json.dumps(pin, sort_keys=True) + "\n")
                print(json.dumps(dict(**pin, elapsed=time.monotonic()-start,
                    rss_kib=resource.getrusage(0).ru_maxrss)), flush=True)
    source.unlink()


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
