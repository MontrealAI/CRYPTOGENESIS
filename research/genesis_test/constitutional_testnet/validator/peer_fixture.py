"""Separate software-key TEST fixture to exercise native receipt replay. No external broker claims."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
import resource
import secrets
import shutil
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rehearse as lab


def exercise(public, node, r):
    from qualification.live_admission_campaign import LiveNetwork
    a, b, c, d = r.SEATS
    new = r.EXTRA
    start, keys = r.create()
    with TemporaryDirectory(dir="/tmp") as directory, ExitStack() as stack:
        root = Path(directory)
        net = stack.enter_context(LiveNetwork(root / "fleet", start,
                       {k: keys[k] for k in (*r.SEATS, new)}, tls=True, governed=True))
        candidate = dict(schema="cryptogenesis.genesis-candidate.v1", genesis=start.genesis,
                         chain_id=start.chain_id, ports={k: net.endpoints[k] for k in r.SEATS})
        approvals = [r.genesis_ceremony.approve(candidate, start.chain_id, role, name, keys[name])
                     for role, name in sorted(r.genesis_ceremony.consent_roles(start))]
        consent = dict(ports=candidate["ports"], chain_id=start.chain_id, approvals=approvals)
        r.genesis_ceremony.verify_native_consents(start, consent)
        witness = r.Witness(root, start)
        pool = stack.enter_context(ThreadPoolExecutor(2))
        stack.callback(witness.stop.set)
        watch = pool.submit(witness.renew, net.seals)
        sample = pool.submit(lab.sample_h1, r, root, witness.stop)
        phrase = secrets.token_hex(32)
        vault = r.wallet_sdk.Vault(root / "vault", start.crypto)
        cipher = r.backup._seal(r.codec.canonical(r.wallet.wallet_document(keys.pop("founder"))), phrase)
        vault.restore("owner", cipher, phrase)

        def pay(amount):
            return r.pay(SimpleNamespace(chain=net.ledger), vault, phrase, amount)

        def admit(item, seat=a):
            return r.submit(net.root / seat, item, standard=True, governed=True)

        def collect(height, item, seats):
            seal = net.collect(height, seats)
            r.need(seal["native_block"]["body"]["transactions"] == [item], "unexpected action")
            r.wait(lambda: witness.anchor and witness.anchor["height"] == height
                   or watch.done() and watch.result(), "witness")
            print("Software fixture certified", height, file=sys.stderr, flush=True)

        first = pay(7)
        net.start((a,b))
        item = first["envelope"]
        queued = admit(item)
        r.need(queued["accepted"], "intake")
        r.wait(lambda: net.fetch(b, "/transfer-intake") == [item], "minority propagation")
        old = net.stop(a)
        net.start((a,))
        r.need(net.status(a,0)["pid"] != old and net.status(b,0)["height"] == net.status(a,0)["height"] == 0
               and admit(item)["duplicate"], "restart and minority hold")
        net.start((c,d))
        collect(1, item, r.SEATS)
        r.need(not admit(item)["accepted"], "duplicate settlement")
        renewal = sample.result(timeout=30)
        chain = net.ledger
        body = chain.transaction("replace_validator", "governance", dict(outgoing=d, incoming=new,
            policy=r.ledger.make_policy(keys[new].values()), payee=r.PAYEES[-1]), valid_for=2)
        def sign(name, message):
            return r.wallet.sign_message(chain.crypto, keys[name], message)
        holder = r.authority_drill.HOLDER
        request = chain.transaction(r.founder_authority.KIND, holder,
             dict(decision="authorize", action=body, through_height=chain.height+2,
                  evidence=r.codec.digest("disposable-seat-review", body)))
        votes = {name: sign(name, r.ledger.tx_message(body)) for name in r.GOV[:3]}
        change = r.ledger.envelope(body, proof=sign(new, r.ledger.proof_message(body)), approvals=votes)
        r.refuse(lambda: chain.prepare_block([change]), "missing permission")
        permit = r.ledger.envelope(request, sign(holder, r.founder_authority.message(request)))
        r.need(admit(permit)["accepted"], "permission")
        collect(2, permit, r.SEATS)
        weak = dict(change, approvals={n: votes[n] for n in r.GOV[:2]})
        r.need(not admit(weak)["accepted"] and admit(change)["accepted"], "governor threshold")
        collect(3, change, r.SEATS)
        net.stop(d)
        net.start((new,))
        joined = net.status(new,3)
        r.need(joined["initial_height"] == 0 and joined["tip"] == net.ledger.tip and joined["active"]
               and joined["store_height"] == 3 and set(joined["sources"]) == {"1", "2", "3"}
               and set(joined["sources"].values()) == {"peer-sync"}, "successor catch-up")
        net.stop(b)
        final = pay(11)["envelope"]
        r.need(admit(final, new)["accepted"], "post-handover payment")
        collect(4, final, (new,a,c))
        net.start((b,))
        state = net.status(b,4)
        r.need(state["initial_height"] == 3 and state["store_height"] == 4 and state["sources"]["4"] == "peer-sync"
               and state["tip"] == net.ledger.tip, "returning peer")
        witness.stop.set()
        watch.result()
        current = r.wallet.read_json(root / "checkpoint.json")
        anchor, _ = r.history.authenticate(witness.policy, witness.pin, current,
                                           at_unix=int(time.time()), minimum_height=4)
        r.wallet_readback(SimpleNamespace(root=root, witness=witness, initial=start, chain=net.ledger,
                                         seals=net.seals), current, first["id"])
        binding = dict(chain=start.chain_id, policy=witness.pin, payment=first["id"], height=4, anchor=anchor)
        result = dict(genesis=start.genesis, checkpoint=current, policy=witness.policy,
                      anchor=binding, renewal=renewal, consents=consent)
        result.update({str(i): seal for i, seal in enumerate(net.seals,1)})
        r.need(set(result) == set(lab.PUBLIC), "unexpected history")
        public.mkdir()
        for name, value in result.items():
            r.wallet.write_json(public / (name + ".json"), value)
        return node.digest(public / "anchor.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "wheel", "proof"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--run-software-test", action="store_true", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    lab.require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize,
                "use CPython 3.12 -ISB")
    lab.require(args.proof.is_absolute() and args.proof.resolve()==args.proof and not os.path.lexists(args.proof),
                "new absolute proof directory")
    with TemporaryDirectory(dir="/tmp") as tmp:
        os.environ.clear()
        os.environ.update(PATH=os.defpath, HOME=tmp, LANG="C.UTF-8", TMPDIR="/tmp")
        node = lab.install(Path(tmp) / "installed", args.source, args.wheel)
        import rehearsal as r
        public = Path(tmp) / "history"
        pin = exercise(public, node, r)
        report = lab.replay(public, pin, r, node)
        r.refuse(lambda: node.observer(public, "0"*64), "foreign pin")
        args.proof.mkdir()
        shutil.copytree(public, args.proof / "history")
        report["fixture"] = dict(scope="software TEST keys, single-host LiveNetwork loopback mTLS",
            initial_peer_count=4, replacement="seat-3 to seat-4", interrupted_intake_recovered=True,
            minority_held=True, replay_refused=True, missing_permission_refused=True,
            two_governors_refused=True, successor_peer_sync=[1, 2, 3], returning_peer_sync=[4],
            independent_custody=False, supervised_broker="UNTESTED", ipfs="UNTESTED", live_hours=0)
        (args.proof / "result.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
