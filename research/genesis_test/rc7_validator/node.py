"""Linux TEST operator. No generation of operational credentials or financial launch."""
import argparse
from contextlib import closing, contextmanager
from hashlib import sha256
from ipaddress import ip_address
import json
import os
from pathlib import Path
import signal
import stat
import sys
from threading import Event
import time

HERE = Path(__file__).resolve().parent
RUNTIME = HERE / "runtime"


def need(ok, message):
    if not ok:
        raise ValueError("HOLD · " + message)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def integrity():
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize,
         "python3 -ISB node.py")
    need(os.geteuid() != 0 and sys.version_info[:2] == (3, 12) and os.uname()[:1] == ("Linux",)
         and os.uname().machine == "x86_64", "Linux x86-64, non-root CPython 3.12")
    os.umask(0o077)
    expected = json.loads((HERE / "inventory.json").read_bytes())
    actual = {}
    for p in HERE.rglob("*"):
        info = p.lstat()
        need(info.st_uid == os.geteuid() and not info.st_mode & 0o077 and
             (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode) and info.st_nlink == 1),
             "private installation")
        if p.is_file() and p != HERE / "inventory.json":
            actual[str(p.relative_to(HERE))] = digest(p)
    need(expected == actual, "installed files differ")
    sys.path[:0] = [str(RUNTIME), str(HERE)]
    for var, lib in (("CRYPTOGENESIS_BUNDLED_LIBCRYPTO", "libcrypto.so.3"),
                     ("CRYPTOGENESIS_LIBSODIUM", "libsodium.so.23")):
        os.environ[var] = "/usr/lib/x86_64-linux-gnu/" + lib


def profile(root, pin):
    from cryptogenesis import constitutional_test, genesis_ceremony, peer_tls, wallet, wallet_storage
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    need(root.is_absolute() and root.resolve(strict=True) == root, "absolute, unlinked TEST home")
    wallet_storage.private_directory(root, "private TEST home", create=False)
    raw = (root / "profile.json").read_bytes()
    need(sha256(raw).hexdigest() == pin, "profile pin")
    from cryptogenesis.codec import loads
    data = loads(raw)
    need(set(data) == {"scope", "chain", "role", "topology", "ca", "expiry"} and
         data["scope"] == "disposable-constitutional-rc7" and type(data["expiry"]) is int
         and time.time() < data["expiry"], "expired or foreign profile")
    genesis = wallet.read_json(root / "genesis.json")
    constitutional_test.check(genesis)
    need(genesis["constitutional_test"] == constitutional_test.instrument(), "unsupported authority profile")
    initial = StandardNativeLedger(genesis, StandardCrypto())
    need(initial.chain_id == data["chain"] and initial.quorum == 3 and
         digest(root / "ca.pem") == data["ca"], "chain, quorum or CA")
    topology = peer_tls.read_topology(root / "peers.json", data["topology"], initial.chain_id)
    role = data["role"]
    need(role in topology.endpoints and set(initial.state["validators"]) <= topology.endpoints.keys(),
         "unenrolled transport identity")
    possession = wallet.read_json(root / "consents.json")
    genesis_ceremony.verify_native_consents(initial, possession)
    need(possession["ports"] == {v: topology.endpoints[v].port for v in initial.state["validators"]},
         "ceremony ports differ")
    for endpoint in topology.endpoints.values():
        need(endpoint.address == "127.0.0.1", "private rehearsal only")
    credentials = topology.credentials_for(role, root / "ca.pem", root / "peer.pem", root / "peer-key.pem")
    return data, initial, possession, topology, credentials


def active(root, data):
    return not os.path.lexists(root / "STOP") and time.time() < data["expiry"]


def validator(root, pin):
    from cryptogenesis import wallet, wallet_storage
    from qualification.live_peer import _listener, open_operator
    from qualification.service_supervision import poll_operator
    data, initial, possession, topology, credentials = profile(root, pin)
    role = data["role"]
    seat = wallet_storage.private_directory(root / role, "private seat", create=False)
    with wallet_storage.private_lock(root / "service.lock"):
        need(active(root, data), "STOP")
        registry = seat / "signers-1.json"
        need(registry.is_file() and not any(seat.glob("wallet-*")), "external brokers required")
        binding = {"chain": initial.chain_id, "role": role, "registry": digest(registry)}
        marker = root / "enrollment.json"
        if marker.exists():
            need(wallet.read_json(marker) == binding and
                 all((seat / p).is_file() for p in ("native/ledger.sqlite3", "pending.sqlite3", "status.json")),
                 "missing native continuity")
        else:
            need(set(p.name for p in seat.iterdir()) == {registry.name}, "partial or old enrollment")
            wallet.write_json(marker, binding)
        done = Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: done.set())
        endpoint = topology.endpoints[role]
        with open_operator(role, root, initial, possession, initial.crypto, topology, credentials,
                           _listener(ip_address(endpoint.address), endpoint.port),
                           governed=True, external_signing=True) as peer:
            class Guard:
                def poll(self):
                    if not active(root, data):
                        done.set()
                        return
                    peer.poll()
            poll_operator(Guard(), done)


def discover(root, pin):
    from cryptogenesis.peer_tls import PeerClient
    data, _, _, topology, credentials = profile(root, pin)
    client = PeerClient(credentials)
    return sorted(name for name, peer in topology.endpoints.items()
                  if name != data["role"] and type(client.fetch(peer, "/messages")) is list)


def observer(root, pin, target=None):
    from cryptogenesis import history, wallet, wallet_sdk
    from cryptogenesis.node import Store
    from qualification.native_history import NativeHistory, restore
    from qualification.unified_network import StandardCrypto

    class Reader(StandardCrypto):
        def sign(self, *_):
            raise RuntimeError("keyless reader")
        generate = sign

    raw = (root / "anchor.json").read_bytes()
    need(sha256(raw).hexdigest() == pin, "untrusted backup")
    from cryptogenesis.codec import loads
    binding = loads(raw)
    genesis = wallet.read_json(root / "genesis.json")
    from cryptogenesis import constitutional_test
    constitutional_test.check(genesis)
    policy = wallet.read_json(root / "policy.json")
    bundle = wallet.read_json(root / "checkpoint.json")
    crypto = Reader()
    anchor, witnesses = history.authenticate(policy, binding["policy"], bundle,
        at_unix=bundle["statement"]["issued_at"], minimum_height=binding["height"], backend=crypto)
    need(anchor == binding["anchor"] and anchor["chain_id"] == binding["chain"], "witness binding")
    height, tip = anchor["height"], anchor["block_id"]
    with closing(NativeHistory(genesis, binding["chain"], lambda h: wallet.read_json(root / f"{h}.json"),
                               backend=crypto, witness_keys=witnesses)) as reader:
        if target:
            restore(reader, height, tip, target)
            with closing(Store(target, genesis, crypto=crypto)) as cold:
                need(cold.validator is None and cold.ledger.tip == tip and
                     cold.ledger.state_commitment() == anchor["state_root"], "cold store")
        else:
            reader.advance(height, tip)
        need(reader.ledger.state_commitment() == anchor["state_root"] and
             sum(x["balance"] for x in reader.ledger.state["accounts"].values()) == 10**18,
             "terminal state or conservation")
        payment = wallet_sdk.certify(reader.blocks, binding["payment"])
        need(payment and payment["height"] == 1 and payment["block_id"] == reader.tip_at(1), "original receipt")
    return dict(height=height, tip=tip, first_payment=binding["payment"], atoms=10**18,
                restored=bool(target), signing=False, historical_only=True)


def main():
    integrity()
    from cryptogenesis import wallet
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ("doctor", "qualify", "validator", "discover", "observer", "submit", "stop"):
        p = sub.add_parser(cmd)
        if cmd in ("doctor", "qualify"):
            continue
        p.add_argument("home", type=Path)
        p.add_argument("pin")
        if cmd == "observer":
            p.add_argument("--restore", type=Path)
        if cmd == "submit":
            p.add_argument("envelope", type=Path)
    args = parser.parse_args()
    if args.cmd == "doctor":
        from qualification.unified_network import StandardCrypto
        from cryptogenesis import ledger, backup
        import subprocess
        crypto = StandardCrypto()
        need(crypto.memory is not None and backup._backend(), "native providers")
        for key in wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS).values():
            need(crypto.verify(key.algorithm, key.public_key, crypto.sign(key, b"TEST"), b"TEST"), "provider")
        version = subprocess.check_output([HERE / "ipfs", "version"], env={"PATH": os.defpath, "HOME": str(HERE)}, timeout=10)
        need(version.strip() == b"ipfs version 0.43.2", "Kubo")
        result = dict(version="8.8.8rc7", ipfs="0.43.2", ready="local TEST only", live=False)
    elif args.cmd == "qualify":
        import rehearsal
        result = rehearsal.run()
    elif args.cmd == "validator":
        validator(args.home, args.pin)
        return
    elif args.cmd == "observer":
        result = observer(args.home, args.pin, args.restore)
    elif args.cmd == "discover":
        result = discover(args.home, args.pin)
    else:
        data, *_ = profile(args.home, args.pin)
        if args.cmd == "stop":
            wallet.write_json(args.home / "STOP", {"hold": True}, replace=True)
            result = dict(requested=True, confirmed=False)
        else:
            from qualification.live_admission import submit_file
            need(active(args.home, data), "STOP")
            result = submit_file(args.home / data["role"], args.envelope, standard=True, governed=True)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
