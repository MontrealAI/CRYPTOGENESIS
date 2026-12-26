"""Disposable native regression. Offline only. No live credentials or activation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from cryptogenesis import archive, codec, crypto, history, history_renewal as renewal, ledger, wallet


def check(ok):
    if not ok:
        raise ValueError("large replay regression failed")


def run(root):
    backend = crypto.OpenSSLCrypto()
    names = ("v1", "v2", "v3", "v4")
    keys = {n: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for n in (*names, "alice", "bob")}
    genesis = ledger.make_genesis(
        {n: {"balance": 5000, "policy": ledger.make_policy(keys[n].values())} for n in ("alice", "bob")},
        {n: ledger.make_policy(keys[n].values()) for n in names})
    chain = ledger.Ledger(genesis, crypto=backend)
    state = root / "protected"
    path = root / "history.jsonl"
    policies = [renewal._fixture_policy(chain.chain_id, i, ledger.PQ_ONLY_ALGORITHMS, backend)
                for i in (1, 2)]
    origin = history.policy_digest(policies[0][0])
    for policy, _ in policies:
        history.require_dual_family_witnesses(policy)

    def checkpoint(index, at):
        policy, witnesses = policies[index]
        statement = history.create_statement(path, policy, history.policy_digest(policy),
            expected_tip=chain.tip, issued_at=at, valid_until=at+300, backend=backend)
        return history.assemble([history._sign(n, k, statement, policy, backend)
                                 for n, k in list(witnesses.items())[:2]])

    with path.open("xb") as stream:
        def emit(item):
            stream.write(codec.canonical(item) + b"\n")

        def footer():
            emit(dict(format="cryptogenesis.archive.end.v1", height=chain.height,
                      tip=chain.tip, chain_id=chain.chain_id))
            stream.flush()

        emit(dict(format="cryptogenesis.archive.v1", genesis=genesis))
        for i in range(620):
            intent = chain.transaction("transfer", "alice", {"to": "bob", "amount": 1})
            sig = wallet.sign_message(backend, keys["alice"], ledger.tx_message(intent))
            body = chain.prepare_block([ledger.envelope(intent, sig)])
            block = {"body": body, "certificate": {
                n: wallet.sign_message(backend, keys[n], ledger.block_message(body)) for n in names[:3]}}
            chain.commit(block)
            emit(block)
            if i == 0:
                pos = stream.tell()
                footer()
                previous = renewal.bootstrap(state, path, policies[0][0], origin, checkpoint(0,100),
                                             at_unix=105)["anchor"]
                stream.seek(pos)
                stream.truncate()
            if chain.height % 100 == 0:
                print("Generated", chain.height, stream.tell(), flush=True)
        footer()
    size = path.stat().st_size
    check(64 * 1024**2 < size <= 128 * 1024**2)
    new = checkpoint(1,200)
    transition = renewal.renewal_statement(previous, new["statement"])
    joint = renewal.assemble([
        renewal._make_approval(transition, side, n, k, policy, backend)
        for side, (policy, witnesses) in zip(renewal.SIDES, policies, strict=True)
        for n, k in list(witnesses.items())[:2]])
    advanced = renewal.advance(state, path, new, at_unix=205, new_policy=policies[1][0], renewal=joint)
    audited = renewal.audit(state, path, origin)
    check(audited["verified"] and audited["retained_records"] == 2 and
          audited["anchor"] == advanced["anchor"] and audited["anchor"]["block_id"] == chain.tip)
    seen = []
    final = archive.verify_archive(path, expected_chain_id=chain.chain_id, expected_tip=chain.tip,
                                   crypto=backend, observe_state=lambda l, b: seen.append(l.height))
    check(seen == list(range(621)) and final.height == 620)
    check([final._state["accounts"][n]["balance"] for n in ("alice","bob")] == [4380,5620])
    return dict(bytes=size, height=final.height, checkpoints=2, handovers=1,
                authorization="NONE", scope="synthetic clock and disposable native keys")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        print(json.dumps(run(Path(folder))))
