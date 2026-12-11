"""Bind live TEST committee selection to pinned transport leaves."""

from hashlib import sha256

from cryptogenesis import dynamic_roster_policy, native_committee_handoff, validator_registry_governance
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import LedgerError, SOV_DYNAMIC_ROSTER_OPERATION
from cryptogenesis.peer_tls import Endpoint

from .component_directory import PagedEndpoints


def leaf_commitment(pin):
    return digest("native-committee-transport-leaf-v1", pin)


class CommitteeTestTransport:
    """Validate candidate endpoints and fence permanently exited TEST identities."""

    def __init__(self, endpoints, allowed_clients):
        if isinstance(endpoints, PagedEndpoints):
            self.endpoints = endpoints
            self.observers = frozenset(endpoints.observer_pins)
            return
        self.endpoints = dict(endpoints)
        if (not self.endpoints or any(not isinstance(endpoint, Endpoint) or len(endpoint.pins()) != 1
                                      for endpoint in self.endpoints.values())):
            raise LedgerError("TEST committee peers require explicit pinned endpoints and one leaf each")
        leaves = {endpoint.pin for endpoint in self.endpoints.values()}
        self.allowed_clients = frozenset(allowed_clients)
        if len(leaves) != len(self.endpoints) or not leaves <= self.allowed_clients:
            raise LedgerError("TEST committee peers require distinct admitted transport leaves")
        self.observers = self.allowed_clients - leaves

    def _endpoint(self, role):
        endpoint = self.endpoints.get(role)
        if endpoint is None:
            raise LedgerError("eligible TEST committee role lacks a pinned endpoint")
        return endpoint

    def topology_sha256(self, chain_id, roles):
        peers = {}
        for role in roles:
            endpoint = self._endpoint(role)
            peers[role] = {field: getattr(endpoint, field) for field in ("address", "port", "name", "pin")}
        return sha256(canonical({"schema": "sovereign.test-committee-active-topology.v1",
                                 "chain_id": chain_id, "peers": peers, "observer_pins": sorted(self.observers)})).hexdigest()

    def _check_leaf(self, role, commitment):
        if leaf_commitment(self._endpoint(role).pin) != commitment:
            raise LedgerError("certified committee role differs from its pinned transport leaf")

    def check_intent(self, ledger, item):
        body = item["body"]
        if body["kind"] != SOV_DYNAMIC_ROSTER_OPERATION:
            return
        payload = body["payload"]
        change = payload["change"]
        roles = ledger._state["validators"]
        if change["kind"] == validator_registry_governance.REGISTER:
            self._check_leaf(change["role"], change["operator_evidence"]["transport"])
        elif change["kind"] == native_committee_handoff.ROTATE:
            roles = change["members"]
            for role, evidence in payload[dynamic_roster_policy.OPERATORS].items():
                self._check_leaf(role, evidence["transport"])
        if payload["topology_sha256"] != self.topology_sha256(ledger.chain_id, roles):
            raise LedgerError("committee intent differs from the pinned active TEST topology")

    def allowed_at(self, ledger):
        rows = ledger._state[validator_registry_governance.FIELD]
        if isinstance(self.endpoints, PagedEndpoints):
            for role in ledger._state["validators"]:
                self._check_leaf(role, rows[role]["transport"])
            return _PagedClientFence(self.endpoints, self.observers, rows, ledger._state["retired_validators"])
        exited = set()
        for role, row in rows.items():
            if row["exited"]:
                endpoint = self.endpoints.get(role)
                if endpoint is not None:
                    self._check_leaf(role, row["transport"])
                    exited.add(endpoint.pin)
            else:
                self._check_leaf(role, row["transport"])
        return self.allowed_clients - exited


class _PagedClientFence:
    """Authorize a pinned transport read against the current certified state."""

    def __init__(self, endpoints, observers, reservations, retired):
        self.endpoints = endpoints
        self.observers = observers
        self.reservations = reservations
        self.retired = retired

    def __contains__(self, pin):
        if pin in self.observers:
            return True
        try:
            role = self.endpoints.role_for_pin(pin)
        except (KeyError, OSError, ValueError):
            return False
        if role in self.retired:
            return False
        row = self.reservations.get(role)
        # A pre-enrolled transport can catch up. Only the native ledger
        # grants a role the authority to produce consensus votes.
        return row is None or not row["exited"] and row["transport"] == leaf_commitment(pin)


def permanently_exited(ledger, role):
    return ledger._state.get(validator_registry_governance.FIELD, {}).get(role, {}).get("exited", False)
