"""Prepare local TEST enrollment and observe live native certificates."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
import platform
import re
from shutil import disk_usage, rmtree
import stat
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, time

from . import governance, ledger, wallet
from .codec import canonical, loads
from .peer_tls import Credentials, PeerClient, certificate_pin
from .research_storage import read_bounded, sha256
from .validator_status import component_reader
from .validator_registry_governance import FIELD as REGISTRY
from qualification import proof_components
from qualification.component_operator import HEAD_PATH, test_genesis
from qualification.component_topology import read_component_topology
from qualification.component_transport import ComponentPull, MANIFEST_TYPE, PageCache
from qualification.native_history import NativeHistory, seal_reader
from qualification.testnet_history_ops import checkpoint_pin
from qualification.unified_network import StandardCrypto, verify_certified


LIVE_SCHEMA = "sovereign.guardian-live-test.v1"
IDENTITY_SCHEMA = "sovereign.guardian-test-enrollment.v1"
FRESHNESS_SECONDS = 30
ENROLLMENT_DOMAIN = b"SOVEREIGN/guardian-test-enrollment/v1\x00"


@contextmanager
def trusted_history(evidence, anchor):
    pin = checkpoint_pin(anchor)
    genesis = wallet.read_json(evidence / "genesis.json")
    initial = test_genesis(genesis, pin["chain_id"])
    seals = evidence / "seals"
    reader = (component_reader(seals, initial.chain_id) if (seals / "00000001").is_dir()
              else seal_reader(seals))
    history = NativeHistory(genesis, initial.chain_id, reader, retain_blocks=False, backend=initial.crypto)
    try:
        history.advance(pin["height"], pin["tip"])
        if "state_root" in anchor and anchor["state_root"] != history.ledger.state_commitment():
            raise ledger.LedgerError("retained state commitment differs from the verified history")
        yield history.ledger
    finally:
        history.close()


def private_directory(path):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError("select a private local directory owned by your desktop account")
    return path.resolve(strict=True)


def host_readiness(storage):
    """Check the Linux verification runtime and report actual local resources."""
    if platform.system() != "Linux":
        raise ValueError("this TEST guardian workflow requires a Linux desktop")
    storage = private_directory(storage)
    provider = StandardCrypto()
    probe = b"SOVEREIGN guardian local provider check"
    for algorithm in ledger.PQ_ONLY_ALGORITHMS:
        key = provider.generate(algorithm)
        if not provider.verify(algorithm, key.public_key, provider.sign(key, probe), probe):
            raise ValueError("native post-quantum provider failed its verification check")
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    return {"cpu_count": os.cpu_count(), "machine": platform.machine(), "memory_bytes": memory,
            "disk_free_bytes": disk_usage(storage).free}

def create_identity(evidence, checkpoint, role, destination):
    """Create a dedicated native wallet and TLS CSR, plus a public enrollment handoff."""
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,17}", role):
        raise ValueError("choose a lowercase operator role of up to 18 letters, digits or hyphens")
    anchor = wallet.read_json(checkpoint)
    with trusted_history(evidence, anchor) as chain:
        return create_verified_identity(chain, role, destination)


def create_verified_identity(chain, role, destination):
    """Prepare a local identity after replay, including a rotating TEST feed."""
    test_genesis(chain.genesis, chain.chain_id)
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,17}", role):
        raise ValueError("choose a lowercase operator role of up to 18 letters, digits or hyphens")
    anchor = {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip}
    state = chain.state
    if (role in state.get(REGISTRY, {}) or role in state["validators"] or role in state.get("retired_validators", ())
            or role in state["accounts"] or role in state.get("governors", ())):
        raise ValueError("the role is already present in the certified history")
    parent = private_directory(destination)
    local = parent / role
    local.mkdir(mode=0o700)
    try:
        keys = wallet.new_keys(chain.crypto, ledger.PQ_ONLY_ALGORITHMS)
        policy = ledger.make_policy(keys.values())
        wallet.save_wallet(local / "wallet-1.json", keys)
        cert = local / "transport.csr"
        subprocess.run(["openssl", "req", "-new", "-newkey", "ec", "-pkeyopt",
                        "ec_paramgen_curve:P-256", "-noenc", "-subj", f"/CN={role}",
                        "-keyout", str(local / "peer-key.pem"), "-out", str(cert)],
                       umask=0o077, capture_output=True, check=True, timeout=20)
        request = {"schema": IDENTITY_SCHEMA, "checkpoint": checkpoint_pin(anchor), "role": role,
                   "policy": policy, "transport_csr": cert.read_text(encoding="ascii")}
        proof = wallet.sign_message(chain.crypto, keys, ENROLLMENT_DOMAIN + canonical(request))
        wallet.write_json(local / "enrollment-public.json", {**request, "proof": proof})
    except BaseException:
        rmtree(local)
        raise
    return local / "enrollment-public.json"


def verify_identity(chain, public):
    """Bind enrollment, scope and the transport CSR to the applicant's native keys."""
    ledger._object(public, {"schema", "checkpoint", "role", "policy", "transport_csr", "proof"},
                   "public TEST enrollment")
    if public["schema"] != IDENTITY_SCHEMA or checkpoint_pin(public["checkpoint"])["chain_id"] != chain.chain_id:
        raise ValueError("the enrollment request is for a different TEST chain")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,17}", public["role"]):
        raise ValueError("the enrollment request uses an invalid role")
    csr = public["transport_csr"]
    if type(csr) is not str or not csr.startswith("-----BEGIN CERTIFICATE REQUEST-----\n") or len(csr) > 8192:
        raise ValueError("the enrollment requires a bounded public transport certificate request")
    retired = chain.state["retired_families"]
    chain._policy(public["policy"], retired, expected_version=1, admitted=ledger.PQ_ONLY_ALGORITHMS)
    unsigned = {key: value for key, value in public.items() if key != "proof"}
    chain._authorize(public["policy"], public["proof"], ENROLLMENT_DOMAIN + canonical(unsigned), retired, all_keys=True)

def approve_enrollment(evidence, checkpoint, local, reviewed_request, destination):
    """Produce the entrant's native proof fragments for one exact governance request."""
    local = private_directory(local)
    public = wallet.read_json(local / "enrollment-public.json")
    request = wallet.read_json(reviewed_request)
    with trusted_history(evidence, wallet.read_json(checkpoint)) as chain:
        verify_identity(chain, public)
        selected = governance.inspect_request(chain, request)
        body = selected["transaction"]
        if (body["kind"] != "add_validator" or body["payload"]["incoming"] != public["role"]
                or body["payload"]["policy"] != public["policy"]):
            raise ValueError("the reviewed admission does not match this role and signing policy")
        fragments = [governance.sign_request(chain, request, selected["request_id"], local / "wallet-1.json",
                                             public["role"], algorithm, purpose="proof")
                     for algorithm in ledger.PQ_ONLY_ALGORITHMS]
        wallet.write_json(destination, fragments)
    return destination


class LiveObserver:
    """Read the nominated role and an independent endpoint through enrolled observer mTLS."""

    def __init__(self, profile_path):
        profile = ledger._object(wallet.read_json(profile_path), {
            "schema", "role", "readback_peer", "evidence", "checkpoint", "topology", "topology_sha256",
            "ca", "ca_sha256", "observer_certificate", "observer_tls_key",
        }, "independently retained TEST live profile")
        if profile["schema"] != LIVE_SCHEMA:
            raise ValueError("unsupported TEST live profile")
        self.role = ledger._identifier(profile["role"], "local validator role")
        reader = ledger._identifier(profile["readback_peer"], "readback peer")
        if reader == self.role:
            raise ValueError("choose a separate readback peer")
        folder = Path(profile_path).resolve().parent
        anchor = profile["checkpoint"]
        topology = read_component_topology(folder / profile["topology"], profile["topology_sha256"], anchor["chain_id"])
        if reader not in topology.endpoints:
            raise ValueError("the readback peer has no endpoint in the pinned topology")
        ca = folder / profile["ca"]
        pem = read_bounded(ca, 1024 * 1024)
        if sha256(pem) != profile["ca_sha256"]:
            raise ValueError("the CA does not match its independently retained pin")
        leaf = folder / profile["observer_certificate"]
        if certificate_pin(leaf) not in topology.observer_pins:
            raise ValueError("use the separately enrolled observer transport certificate")
        self.client = PeerClient(Credentials(ca, leaf, folder / profile["observer_tls_key"], ca_pem=pem.decode("ascii")))
        self.peers = {name: topology.endpoints[name] for name in (reader, self.role) if name in topology.endpoints}
        with trusted_history(folder / profile["evidence"], anchor) as chain:
            self.chain = chain
        self.last_signature = None
        self.activity_time = None
        self.tracking = False
        self.quarantined = False
        self.cache = TemporaryDirectory(prefix="sovereign-guardian-")
        self.pull = ComponentPull(self.client, PageCache(Path(self.cache.name) / "pages"))

    def close(self):
        self.cache.cleanup()

    def _successor(self, endpoint, alternate, scope):
        try:
            record = self.pull.packet(endpoint, scope, "seal", alternate=alternate)
            if record is not None:
                seal = record["seal"]
                return verify_certified(self.chain, seal), seal
        except (OSError, KeyError, ValueError, TypeError):
            return None
        return None

    def _head(self, name):
        raw, _ = self.pull.read(self.peers[name], HEAD_PATH, 4096, MANIFEST_TYPE)
        if raw is None:
            return None
        try:
            value = ledger._object(loads(raw), {"chain_id", "role", "height", "tip", "voting", "observed_unix"},
                                   "native operator readback")
            if (value["role"] == name and value["chain_id"] == self.chain.chain_id
                    and type(value["height"]) is int and type(value["voting"]) is bool
                    and type(value["observed_unix"]) is int
                    and 0 <= int(time()) - value["observed_unix"] <= FRESHNESS_SECONDS):
                return value
        except ValueError:
            return None
        return None

    def refresh(self):
        if self.quarantined:
            raise ledger.LedgerError("conflicting valid certificates require operator review")
        peers = list(self.peers.values())
        with ThreadPoolExecutor(max_workers=len(peers)) as pool:
            for _ in range(3):
                scope = proof_components.anchor(self.chain)
                candidates = {}
                for result in pool.map(lambda peer: self._successor(peer, next(
                        (other for other in peers if other != peer), None), scope), peers):
                    if result is not None:
                        candidates[result[0].tip] = result
                if len(candidates) > 1:
                    self.quarantined = True
                    raise ledger.LedgerError("conflicting valid certificates require operator review")
                if not candidates:
                    break
                old_policy = self.chain._state["validators"].get(self.role)
                self.chain, seal = next(iter(candidates.values()))
                policy = self.chain._state["validators"].get(self.role)
                if old_policy != policy:
                    self.last_signature = None
                    self.activity_time = None
                block = seal["native_block"]
                if policy is not None and policy == old_policy and self.role in block["certificate"]:
                    self.last_signature = self.chain.height
                    self.activity_time = monotonic() if self.tracking else None
            heads = dict(zip(self.peers, pool.map(self._head, self.peers), strict=True))
        connected = {name: head is not None for name, head in heads.items()}
        matching = ({name for name, head in heads.items() if head is not None and
                     (head["height"], head["tip"]) == (self.chain.height, self.chain.tip)})
        self.tracking = len(connected) == 2 and all(connected.values()) and matching == set(connected)
        state = self.chain.state
        if self.role in state.get("retired_validators", ()):
            status = "retired"
            self.last_signature = None
        elif self.role not in state["validators"]:
            status = "awaiting_admission"
        elif not all(connected.values()) or self.role not in connected:
            status = "degraded"
        elif not self.tracking:
            status = "synchronizing"
        elif (heads[self.role]["voting"] and self.activity_time is not None
              and monotonic() - self.activity_time <= FRESHNESS_SECONDS
              and self.last_signature == self.chain.height):
            status = "validating"
        else:
            status = "assigned"
        if status in ("retired", "degraded", "awaiting_admission"):
            self.activity_time = None
        return {"schema": "sovereign.guardian-live-observation.v1", "network": "TEST",
                "role": self.role, "chain_id": self.chain.chain_id, "height": self.chain.height,
                "tip": self.chain.tip, "peers_authenticated": connected, "status": status,
                "last_observed_cosignature_height": self.last_signature}
