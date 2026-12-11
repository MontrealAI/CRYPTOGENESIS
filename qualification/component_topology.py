"""Independently pinned local enrollment for remote native TEST components."""

from types import MappingProxyType

from cryptogenesis.codec import loads
from cryptogenesis.ledger import COMPONENT_TEST_LIMIT, _identifier
from cryptogenesis.peer_tls import CHAIN_ID, Endpoint, Topology, _address, _pinned
from cryptogenesis.research_storage import read_bounded, sha256
from .component_directory import FORMAT as PAGED_FORMAT, PagedEndpoints


FORMAT = "cryptogenesis.component-test-topology.v1"


def read_component_topology(path, expected_sha256, chain_id):
    raw = read_bounded(path, 128 * 1024)
    if not _pinned(expected_sha256) or sha256(raw) != expected_sha256:
        raise ValueError("component topology differs from its independent SHA-256 pin")
    value = loads(raw)
    if type(value) is dict and value.get("format") == PAGED_FORMAT:
        endpoints = PagedEndpoints(path.parent / "pages", value, chain_id)
        return Topology(endpoints, endpoints.observer_pins)
    if (type(value) is not dict or value.keys() != {"format", "chain_id", "peers", "observer_pins"}
            or value["format"] != FORMAT or type(chain_id) is not str or not CHAIN_ID.fullmatch(chain_id)
            or value["chain_id"] != chain_id):
        raise ValueError("component topology is outside the trusted TEST chain or format")
    peers = value["peers"]
    if type(peers) is not dict or not 1 <= len(peers) <= COMPONENT_TEST_LIMIT:
        raise ValueError("component topology falls outside the enrolled TEST seat budget")
    endpoints = {}
    for name, entry in peers.items():
        _identifier(name, "component topology role")
        if type(entry) is not dict or entry.keys() != {"address", "port", "name", "pin"}:
            raise ValueError("invalid component TLS role")
        endpoints[name] = Endpoint(**entry)
    leaves = {entry.pin for entry in endpoints.values()}
    addresses = {(_address(entry.address), entry.port) for entry in endpoints.values()}
    if len(leaves) != len(endpoints) or len(addresses) != len(endpoints):
        raise ValueError("component TLS roles require distinct leaves and numeric endpoints")
    observers = value["observer_pins"]
    if (type(observers) is not list or len(observers) > 32 or any(not _pinned(pin) for pin in observers)
            or len(set(observers)) != len(observers) or leaves.intersection(observers)):
        raise ValueError("component observer leaves must be distinct from enrolled peers")
    return Topology(MappingProxyType(endpoints), tuple(observers))
