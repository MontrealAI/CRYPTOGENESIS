"""Qualification only. Carry native progress over four authenticated loopback bridges."""
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, replace
from hashlib import sha256
from itertools import permutations
import json, os, socket, threading, time
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from qualification.live_admission import LiveRoutes
from qualification.peer_tls_fixture import lab_transport, OBSERVER, UNLISTED

# Pin the published #291 blob using Git's exact blob preimage.
PROGRESS_BLOB = "4f5d7c3127d530c89917e47b3fa60a0a65863260"

class Transport:
    def __init__(self, bridges, progress, lab):
        self.bridges, self.progress, self.lab = bridges, progress, lab
        self.directions, self.reads, self.rounds, self.maximum = set(), 0, 0, 0
        self.rejected = False

    def poll(self, source, dest, anchor):
        wire = self.bridges[source].poll(dest, anchor)
        if wire is None:
            return None
        limit = self.progress.LIMIT + 128
        if not wire.endswith(b"\n") or b"\n" in wire[:-1]:
            raise ValueError("exactly one framed poll required")
        op, frame = loads(wire[:-1], max_bytes=limit)
        if (op != "poll" or canonical(frame["anchor"]) != canonical(anchor)
                or wire != canonical([op, frame], max_bytes=limit) + b"\n"):
            raise ValueError("wrong command, frame or active anchor")
        self.directions.add((source, dest))
        self.reads += 1
        self.maximum = max(self.maximum, len(wire))
        return wire

    def clear(self, anchor):
        for bridge in self.bridges.values():
            bridge.clear()
        for a,b in zip(sorted(self.bridges),sorted(self.bridges)[1:]):
            assert self.bridges[a].poll(b,anchor) is None, "stale bridge cache"

    def settle(self, peers, chain):
        anchor = LiveRoutes(chain, governed=True).anchor
        self.clear(anchor)
        def feed(source, dest):
            wire = self.poll(source, dest, anchor)
            assert wire is not None, (source, dest)
            reply = peers[source][0](wire)
            self.bridges[source].publish(reply["frame"], anchor)
            return reply["seal"]
        try:
            # Only local empty drives bypass TLS. No remote frame enters stdio otherwise.
            for name,(command,_) in peers.items():
                result = command("poll",[])
                assert result["seal"] is None
                self.bridges[name].publish(result["frame"],anchor)
            seal = None
            for source,dest in permutations(peers,2):
                observed = feed(source,dest)
                seal = seal or observed
            if not self.rejected:
                a,b = sorted(self.bridges)[:2]
                left,right = self.bridges[a],self.bridges[b]
                for outsider in (OBSERVER, UNLISTED):
                    assert self.lab.client(outsider).fetch(right.endpoint,self.progress.PATH) is None
                assert left.client.fetch(replace(right.endpoint,pin=left.endpoint.pin),self.progress.PATH) is None
                try:
                    self.poll(a,b,dict(anchor,height=anchor["height"]+1))
                except ValueError:
                    pass
                else:
                    raise AssertionError("wrong frame height accepted")
                self.rejected = True
            deadline = time.monotonic() + 18
            while seal is None and time.monotonic() < deadline:
                for source,dest in permutations(peers,2):
                    seal = feed(source,dest)
                    if seal:
                        break
                if seal is None:
                    time.sleep(0.08)
            assert seal is not None, "native validators did not certify via mTLS"
            self.rounds += 1
            return seal
        finally:
            self.clear(anchor)

    def result(self, expected):
        assert len(self.directions)==12 and self.rejected and self.rounds==expected
        print(f"mTLS PASS: 4 distinct pinned TLS leaves, {len(self.directions)}/12 directed routes; "
              f"{self.reads} authenticated progress frames, maximum {self.maximum} framed bytes; "
              f"{expected} certified rounds. Both unlisted same-CA clients, wrong server pin, "
              "wrong frame height and stale cache rejected.")

@contextmanager
def open_transport(root, seats, chain_id):
    # The independent build receipt checks the Git object. Require SHA-256 pin at runtime.
    path = Path(os.environ["SOVEREIGN_MTLS_PROGRESS_REVIEW"]).resolve()
    content = path.read_bytes()
    if sha256(content).hexdigest() != "a0817934ca027672209a40435f82b21497d980cdc12aac979446c46a30c67fe8":
        raise ValueError("unreviewed private progress adapter")
    import types
    progress = types.ModuleType("reviewed_private_progress")
    exec(compile(content,str(path),"exec"),progress.__dict__)
    with ExitStack() as stack:
        sockets = {}
        for name in seats:
            sock = stack.enter_context(socket.socket())
            sock.bind(("127.0.0.1",0))
            sockets[name] = sock
        lab = lab_transport(Path(root)/"transport-certs",{k:s.getsockname() for k,s in sockets.items()})
        mappings = {name:asdict(lab.endpoints[name]) for name in seats}
        for value in mappings.values():
            del value["alternate_pins"]
        assert len({entry["pin"] for entry in mappings.values()}) == len(seats) == 4
        topo = Path(root)/"topology.json"
        data = canonical(dict(format="cryptogenesis.peer-topology.v1",chain_id=chain_id,
                              peers=mappings,observer_pins=[]))
        topo.write_bytes(data)
        pin = sha256(data).hexdigest()
        bridges = {}
        for name,sock in sockets.items():
            creds = lab.credentials[name]
            bridge = bridges[name] = progress.Progress(name,topo,pin,chain_id,creds.ca,creds.certificate,creds.key)
            server = stack.enter_context(bridge.server(sock))
            thread = threading.Thread(target=server.serve_forever,args=(0.02,))
            thread.start()
            stack.callback(thread.join,3)
            stack.callback(server.shutdown)
        yield Transport(bridges,progress,lab)
