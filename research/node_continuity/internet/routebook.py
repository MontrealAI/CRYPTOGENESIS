"""Optional two-family endorsements of bounded TEST discovery contact sets.

Only the pinned route publishers can introduce an endpoint in this mode. They
have no checkpoint or signing authority on the chain. No private keys here.
"""
import asyncio
import re
import time

from cryptography.exceptions import InvalidSignature

from cryptogenesis import history, ledger
from cryptogenesis.codec import canonical, digest
from .routes import check, diverse, require


DOMAIN = b"CRYPTOGENESIS/test/routes/endorsement/v1\0"
SCHEMA = "cryptogenesis.test.routes.v1"
REFUSALS = (InvalidSignature, KeyError, ValueError, TypeError, AttributeError, OSError,
            asyncio.IncompleteReadError, asyncio.LimitOverrunError)


def message(body):
    return DOMAIN + canonical(body)


def policy_id(policy):
    return digest("test-route-publisher-policy-v1", policy)


class Routebook:
    def __init__(self, config, backend):
        self.profile = config["pin"]
        self.policy = policy = config["route_policy"]
        self.pin = policy_id(policy)
        self.backend = backend
        require(set(policy) == {"threshold", "publishers", "minimum_generation"}, "publisher policy")
        members = policy["publishers"]
        require(type(members) is dict and type(policy["threshold"]) is int
                and len(members) // 2 < policy["threshold"] <= len(members)
                and type(policy["minimum_generation"]) is int and policy["minimum_generation"] >= 1,
                "publisher quorum")
        used = set()
        for name, member in members.items():
            require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name)
                    and set(member) == {"keys", "threshold"} and member["threshold"] == 2
                    and type(member["keys"]) is dict and set(member["keys"]) == set(ledger.PQ_ONLY_ALGORITHMS),
                    "publisher families")
            for algorithm, key in member["keys"].items():
                require(key not in used and backend.validate_public_key(algorithm, key), "publisher key")
                used.add(key)
        for witness in config["profile"]["witness_policy"]["witnesses"].values():
            require(not used.intersection(witness["keys"].values()), "publisher and witness overlap")
        self.keys = frozenset(used)

    def verify(self, book, lab, *, current=True):
        require(type(book) is dict and set(book) == {"body", "approvals"}, "route envelope")
        body = book["body"]
        require(type(body) is dict and set(body) == {"schema", "profile", "policy", "generation",
                                                       "issued", "expires", "contacts"}
                and body["schema"] == SCHEMA and body["profile"] == self.profile
                and body["policy"] == self.pin, "route binding")
        issue, expiry = body["issued"], body["expires"]
        require(type(body["generation"]) is int and body["generation"] >= self.policy["minimum_generation"]
                and type(issue) is type(expiry) is int and 0 <= issue < expiry <= issue + 86400, "route lifetime")
        if current:
            require(issue <= time.time() < expiry, "route expired")
        contacts = body["contacts"]
        require(type(contacts) is list and contacts, "missing contacts")
        policy = {"witnesses": self.policy["publishers"], "witness_threshold": self.policy["threshold"]}
        # Reuse the existing family verifier, under a separate routing-only signature domain.
        history.verify_approvals(policy, book["approvals"], message(body), self.backend)
        identities = set()
        for row in contacts:
            b = check(row, self.profile, lab) if current else row["body"]
            require(b["issued"] <= issue and b["expires"] >= expiry, "contact lifetime")
            identities.add(b["identity"])
        require(len(identities) >= 2 and any(x["body"]["role"] != "directory" for x in contacts),
                "need multiple route identities and a history source")
        return body

    async def refresh(self, io, seeds, retained, conflict):
        """Request a newer signed catalog and reject equal-generation disagreements."""
        errors = []
        best = None
        generation = 0
        rows = list(seeds)
        if retained:
            previous = self.verify(retained, io.lab, current=False)
            generation = previous["generation"]
            best = retained
            rows = previous["contacts"] + rows
        current = {}
        for row in rows:
            try:
                b = check(row, self.profile, io.lab)
                endpoint = tuple(b[name] for name in ("identity", "address", "port", "tls"))
                if endpoint not in current or b["issued"] > current[endpoint]["body"]["issued"]:
                    current[endpoint] = row
            except REFUSALS as exc:
                errors.append(type(exc).__name__)

        async def fetch(row):
            try:
                book = await io.get(row, "routes")
                self.verify(book, io.lab)
                return book
            except REFUSALS as exc:
                errors.append(type(exc).__name__)
                return None

        selected = list(diverse(current.values()))[:io.budget.probes]
        for offset in range(0, len(selected), io.budget.fanout):
            for book in await asyncio.gather(*(fetch(row) for row in selected[offset:offset+io.budget.fanout])):
                if book is None:
                    continue
                body = book["body"]
                number = body["generation"]
                if number < generation or (best and number > generation and body["issued"] < best["body"]["issued"]):
                    errors.append("StaleCatalog")
                elif number == generation:
                    if canonical(body) != canonical(best["body"]):
                        conflict = max(conflict, number)
                        errors.append("ConflictingCatalog")
                else:
                    generation, best = number, book
        active = []
        if best and generation > conflict:
            try:
                active = self.verify(best, io.lab)["contacts"]
            except REFUSALS as exc:
                errors.append(type(exc).__name__)
        return best, conflict, list(diverse(active))[:io.budget.probes], errors

    def current(self, selected, peer):
        body = selected["body"]
        require(body["issued"] <= time.time() < body["expires"] and peer in body["contacts"],
                "route catalog changed or expired")
