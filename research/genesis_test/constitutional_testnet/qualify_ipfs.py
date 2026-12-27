"""Rehearse actual Kubo peer retrieval for public, disposable TEST proofs only.

All listeners and peer connections are loopback, private swarm, no public DHT,
bootstrap, mDNS, NAT mapping, gateway or external publication. The release is
pinned; no live NODE state, wallet, or operational signing custody is accessed.
"""
from contextlib import ExitStack
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import time

KUBO_VERSION = "0.43.2"
KUBO_AMD64_SHA256 = "1cdd3f5b915bdef2682aae49a14a15ee042c758d57b4d291758f269888c37941"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


class Peer:
    def __init__(self, base, binary, name, swarm_key, used_ports):
        self.path = base / name
        self.path.mkdir(mode=0o700)
        self.binary = str(binary)
        # Do not inherit cloud credentials, proxy settings, or another IPFS/home profile.
        self.env = {"PATH": os.defpath, "HOME": str(self.path),
                    "XDG_CONFIG_HOME": str(self.path), "IPFS_PATH": str(self.path),
                    "LIBP2P_FORCE_PNET": "1", "LANG": "C.UTF-8"}
        self.process = None
        def unique_port():
            chosen = port()
            while chosen in used_ports:
                chosen = port()
            used_ports.add(chosen)
            return chosen
        self.swarm_port, self.api_port = unique_port(), unique_port()
        # No user IPFS configuration is read; init and config edit precede start.
        self.cmd("init", "--empty-repo", "--profile=lowpower")
        config_path = self.path / "config"
        config = json.loads(config_path.read_bytes())
        config["Addresses"]["Swarm"] = [f"/ip4/127.0.0.1/tcp/{self.swarm_port}"]
        config["Addresses"]["API"] = f"/ip4/127.0.0.1/tcp/{self.api_port}"
        config["Addresses"]["Gateway"] = []
        config["Addresses"]["Announce"] = []
        config["Addresses"]["AppendAnnounce"] = []
        config["Bootstrap"] = []
        config["Routing"]["Type"] = "none"
        config["Routing"]["DelegatedRouters"] = []
        config["AutoConf"]["Enabled"] = False
        config["AutoTLS"]["Enabled"] = False
        config["Ipns"]["DelegatedPublishers"] = []
        config["DNS"]["Resolvers"] = {}
        config["Discovery"]["MDNS"]["Enabled"] = False
        config["Swarm"]["DisableNatPortMap"] = True
        config["Swarm"]["RelayClient"]["Enabled"] = False
        config["Swarm"]["RelayService"]["Enabled"] = False
        config["AutoNAT"]["ServiceMode"] = "disabled"
        config_path.write_text(json.dumps(config))
        key = self.path / "swarm.key"
        with key.open("x", encoding="ascii") as stream:
            stream.write(swarm_key)
        key.chmod(0o600)

    def cmd(self, *args, timeout=45):
        return subprocess.check_output([self.binary, *args], env=self.env,
                                       stderr=subprocess.PIPE, timeout=timeout)

    def start(self):
        require(self.process is None, "peer already running")
        self.process = subprocess.Popen([self.binary, "daemon"], env=self.env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 30
            # Read daemon's actual API marker first; commands never start a daemon.
            while time.monotonic() < deadline:
                require(self.process.poll() is None, "Kubo daemon exited")
                if (self.path / "api").is_file():
                    try:
                        self.identity = json.loads(self.cmd("id", timeout=3))["ID"]
                        return
                    except (subprocess.SubprocessError, json.JSONDecodeError, KeyError):
                        pass
                time.sleep(.1)
            raise RuntimeError("Kubo loopback API not ready")
        except BaseException:
            self.stop()
            raise

    def stop(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            self.process = None

    def address(self):
        return f"/ip4/127.0.0.1/tcp/{self.swarm_port}/p2p/{self.identity}"

    def connect(self, other):
        self.cmd("swarm", "connect", other.address())
        peers = self.cmd("swarm", "peers").decode().splitlines()
        require(len(peers) == 1 and peers[0].startswith("/ip4/127.0.0.1/")
                and peers[0].endswith("/p2p/" + other.identity), "isolated peer set mismatch")


def exercise_ipfs(repo, root, binary, public, replay):
    """Transport public fixture bytes over real private Bitswap peers, then replay."""
    binary = Path(binary).resolve(strict=True)
    with binary.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == KUBO_AMD64_SHA256,
                "Kubo binary digest mismatch; use exact authenticated linux-amd64 release")
    require(subprocess.check_output([str(binary), "version"]).decode().strip()
            == "ipfs version " + KUBO_VERSION, "Kubo release mismatch")
    spec = spec_from_file_location("h7_mirror", repo / "docs/continuity/source/mirror.py")
    mirror = module_from_spec(spec)
    spec.loader.exec_module(mirror)
    base = root / "ipfs"
    base.mkdir(mode=0o700)
    # Fresh swarm key and identities are ephemeral and never included in receipts.
    swarm_key = "/key/swarm/psk/1.0.0/\n/base16/\n" + secrets.token_hex(32) + "\n"
    files = {"constitutional.json": public["constitutional"],
             "community-comparison.json": public["community-comparison"]}
    cid, car = mirror.pack(files, True)
    path = base / "public-fixture.car"
    path.write_bytes(car)
    with ExitStack() as cleanup:
        used_ports = set()
        a, b, reader = (Peer(base, binary, name, swarm_key, used_ports)
                        for name in ("origin", "replica", "reader"))
        for peer in (a, b, reader):
            cleanup.callback(peer.stop)
        a.start()
        b.start()
        a.cmd("dag", "import", "--pin-roots=true", str(path))
        b.connect(a)
        # Replica has no direct CAR input. It must fetch from the sole connected peer.
        b.cmd("pin", "add", cid)
        for name, payload in files.items():
            require(b.cmd("cat", f"/ipfs/{cid}/{name}") == payload, "replica bytes differ")
        a.stop()
        b.stop()
        b.start()
        reader.start()
        reader.connect(b)
        require(a.process is None, "original peer must remain stopped")
        for name, payload in files.items():
            restored = reader.cmd("cat", f"/ipfs/{cid}/{name}")
            require(restored == payload, "fresh peer received wrong content")
            replay(name.removesuffix(".json"), restored)
        # Repacking independently received files binds their content to the original CID.
        require(mirror.pack({name: reader.cmd("cat", f"/ipfs/{cid}/{name}") for name in files}, True)
                == (cid, car), "retrieved CAR content differs from exact expected root")
    return {"kubo_version": KUBO_VERSION, "scope": "real loopback private IPFS peers, disposable public TEST proofs",
            "native_replays": 2, "cold_replica_restart": "PASS", "fresh_reader_after_origin_loss": "PASS",
            "exact_car_cid_rebuild": "PASS", "public_ipfs_or_internet_availability": "NOT TESTED",
            "public_deployment": False}
