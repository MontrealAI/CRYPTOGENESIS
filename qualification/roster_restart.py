"""Independently pinned restart of a native operator after a certified seat replacement."""

from dataclasses import dataclass
import os
import stat

from cryptogenesis.codec import loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.peer_tls import CHAIN_ID, FINGERPRINT, read_topology
from cryptogenesis.research_storage import read_bounded, sha256
from cryptogenesis.wallet import _read_regular, write_json


FORMAT = "cryptogenesis.native-roster-restart.v1"
MARKER = "roster-restart.json"


def _fingerprint(value):
    return type(value) is str and FINGERPRINT.fullmatch(value) is not None


def _manifest(document, chain_id):
    _object(document, {"format", "chain_id", "checkpoint", "topology_sha256",
                       "previous_topology_sha256", "ca_sha256", "retired_leaves"}, "native roster restart")
    if (document["format"] != FORMAT or document["chain_id"] != chain_id
            or not all(_fingerprint(document[field]) for field in
                       ("topology_sha256", "previous_topology_sha256", "ca_sha256"))):
        raise LedgerError("roster restart manifest has an unexpected chain or transport binding")
    anchor = _object(document["checkpoint"], {"height", "block_id"}, "native roster restart checkpoint")
    _integer(anchor["height"], 1, label="native roster restart height")
    if type(anchor["block_id"]) is not str or not CHAIN_ID.fullmatch(anchor["block_id"]):
        raise LedgerError("roster restart requires an exact certified block commitment")
    retired = _object(document["retired_leaves"], label="retired transport leaves")
    if not 1 <= len(retired) <= 32:
        raise LedgerError("roster restart requires a bounded nonempty inventory of retired transport roles")
    for identity, pins in retired.items():
        _identifier(identity, "retired transport role")
        if (type(pins) is not list or not 1 <= len(pins) <= 32 or not all(_fingerprint(pin) for pin in pins)
                or pins != sorted(set(pins))):
            raise LedgerError("retired transport leaves must be unique, sorted SHA-256 fingerprints")
    return document


def _position(document):
    return document["checkpoint"]["height"], document["checkpoint"]["block_id"]


@dataclass(frozen=True)
class RosterRestart:
    document: dict
    pin: str
    ca_pem: str
    retained: dict | None

    @property
    def floors(self):
        current = _position(self.document)
        return (current,) if self.retained is None else tuple(dict.fromkeys((current, _position(self.retained))))

    def check_topology(self, topology):
        retired = self.document["retired_leaves"]
        deny = {pin for pins in retired.values() for pin in pins}
        if retired.keys() & topology.endpoints.keys() or deny.intersection(topology.allowed_clients()):
            raise LedgerError("active transport reintroduces a retired role or leaf")

    def check_roster(self, ledger, endpoints):
        state = ledger.state
        if state["validators"].keys() != endpoints.keys():
            raise LedgerError("active transport endpoints must equal the certified validator roster")
        if set(state.get("retired_validators", ())) != self.document["retired_leaves"].keys():
            raise LedgerError("retired transport inventory must equal the certified retired roster")

    def require_persisted_files(self, role):
        try:
            paths = [role / "native", role / "seals"]
            for directory in paths:
                info = directory.lstat()
                if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
                    raise LedgerError("roster restart requires private local native and seal directories")
            files = [paths[0] / "ledger.sqlite3", *(paths[1] / f"{height:08d}.json" for height, _ in self.floors)]
            for path in files:
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
                    raise LedgerError("roster restart requires private regular native and round evidence files")
        except FileNotFoundError as error:
            raise LedgerError("roster restart requires existing native state and seals at its trusted checkpoint") from error

    def persist(self, role):
        if self.retained != self.document:
            write_json(role / MARKER, {"manifest": self.document, "manifest_sha256": self.pin},
                       replace=self.retained is not None)


def read_restart(role, path, pin, predecessor_path, *, chain_id, topology_pin, ca, topology):
    """Check the independently retained restart floor, old transport and new allowlist."""
    marker = role / MARKER
    pinned = marker.exists() or marker.is_symlink()
    if path is None and pin is None and predecessor_path is None:
        if pinned:
            raise LedgerError("this role must supply its independent active roster restart manifest")
        return None
    if path is None or pin is None or predecessor_path is None:
        raise LedgerError("roster restart requires a manifest, independent SHA-256 pin and predecessor topology")
    source = read_bounded(path, 64 * 1024)
    if not _fingerprint(pin) or sha256(source) != pin:
        raise LedgerError("roster restart manifest differs from its independent SHA-256 pin")
    document = _manifest(loads(source), chain_id)
    ca_bytes = read_bounded(ca, 128 * 1024)
    if document["topology_sha256"] != topology_pin or document["ca_sha256"] != sha256(ca_bytes):
        raise LedgerError("roster restart does not bind the supplied active topology and CA")
    prior = read_topology(predecessor_path, document["previous_topology_sha256"], chain_id)
    retained = None
    if pinned:
        previous = _object(_read_regular(marker, private=True), {"manifest", "manifest_sha256"},
                           "retained native roster restart")
        retained = _manifest(previous["manifest"], chain_id)
        if (not _fingerprint(previous["manifest_sha256"])
                or (previous["manifest_sha256"] == pin) != (retained == document)):
            raise LedgerError("retained active roster restart differs from the accepted manifest")
        if retained != document and (
            _position(document)[0] <= _position(retained)[0]
            or document["previous_topology_sha256"] != retained["topology_sha256"]
            or document["ca_sha256"] != retained["ca_sha256"]
            or any(not set(pins) <= set(document["retired_leaves"].get(identity, ()))
                   for identity, pins in retained["retired_leaves"].items())
        ):
            raise LedgerError("roster restart cannot roll back its checkpoint, active topology, or retired leaves")
    retired = document["retired_leaves"]
    known_roles = prior.endpoints.keys() | (retained["retired_leaves"].keys() if retained else set())
    if (retired.keys() - known_roles or (prior.endpoints.keys() - topology.endpoints.keys()) - retired.keys()
            or any(identity in prior.endpoints and not set(prior.endpoints[identity].pins()) <= set(pins)
                   for identity, pins in retired.items())):
        raise LedgerError("retired transport inventory does not cover the independently pinned predecessor roles and leaves")
    restart = RosterRestart(document, pin, ca_bytes.decode("ascii"), retained)
    restart.check_topology(topology)
    return restart
