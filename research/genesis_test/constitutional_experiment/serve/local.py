"""Exercise the private TEST service over TLS on four separately stored loopback nodes."""
from multiprocessing import get_context
from pathlib import Path
import socket
import sys
import time

from newnet import operate, profile, fixture, client, node, continuity
from newnet.custody import require


def run(root):
    root.mkdir(mode=0o700)
    servers = {}
    for key in ["server", "owner", "trust", "wallet", "wrapping"]:
        (root / key).mkdir(mode=0o700)
    sockets = [socket.socket() for i in range(5)]
    for s in sockets:
        s.bind(("127.0.0.1", 0))
    hosts = dict(zip(profile.NODES, [s.getsockname() for s in sockets]))
    port = sockets[-1].getsockname()[1]
    for s in sockets:
        s.close()
    for name in profile.NODES:
        for part in ("data", "key", "exchange"):
            (root / name / part).mkdir(mode=0o700, parents=True)
    wallet, wrapping, ca = root / "wallet", root / "wrapping", root / "trust/ca.crt"
    client.bootstrap(wallet, wrapping, root / "owner/owner.json")
    fixture.tls(root / "owner", root / "server", root / "trust")
    for name in profile.NODES:
        operate.provision(name, root / name / "key", node.read(root / "owner/owner.json"))

    def launch(name):
        dirs = [root / name / x for x in ("data", "key", "exchange")]
        config = root / ("server" if name == "node1" else "owner")
        proc = get_context("spawn").Process(target=operate.run, args=(name,*dirs,config),
                                           kwargs={"hosts": hosts, "port": port})
        proc.start()
        servers[name] = proc

    def healthy():
        require(all(p.is_alive() for p in servers.values()), "node stopped")

    def stop(name):
        proc = servers.pop(name)
        if proc.is_alive():
            proc.terminate()
        proc.join()

    def wait(height):
        while not all((root / name / "data" / f"witness-{height}").exists() for name in servers):
            healthy()
            time.sleep(.2)

    def ready():
        while True:
            healthy()
            try:
                fixture.pages("127.0.0.1", port, ca, pin)
                return
            except OSError:
                time.sleep(.3)

    try:
        for name in profile.NODES:
            launch(name)
        wait(12)
        pin = profile.sha((root / "node4/data/genesis.json").read_bytes())
        ready()
        params = f"https://127.0.0.1:{port}", ca, wallet, wrapping, pin
        print("Pinned private EN/FR reader",pin,flush=True)
        stop("node3")
        initial = client.send(*params, amount=250, lose_response=True)
        print(initial,flush=True)
        require(initial["status"] == "PENDING", "expected a lost acknowledgement")
        wait(13)
        for name in list(servers):
            stop(name)
        for name in profile.NODES:
            launch(name)
        ready()
        first = client.reconcile(*params)
        print(first,flush=True)
        require(first["status"] == "FINALIZED" and first["id"] == initial["id"] and
                first["height"] == 13, "lost response did not reconcile")
        wait(13)
        second = client.send(*params, amount=700)
        print(second,flush=True)
        require(second["status"] == "FINALIZED" and second["height"] == 14, "next payment failed")
        wait(14)
        require(client.reconcile(*params) == second, "returning wallet differs")
        for n in (13,14):
            for file in (f"block-{n}",f"witness-{n}"):
                require(len({(root / k / "data" / file).read_bytes() for k in profile.NODES}) == 1,
                        "nodes disagree")
        final = continuity.replay(root / "node3/data", pin)
        require(final.height == 14 and final.state["accounts"]["visitor"]["balance"] == 9032,
                "unexpected recovered wallet or fee accounting")
        print("H14 and 9032 atoms verified on returned witness node", flush=True)
    finally:
        for name in list(servers):
            stop(name)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
