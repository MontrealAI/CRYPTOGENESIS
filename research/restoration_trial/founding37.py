"""Isolated A27 native rehearsal. No route into a commissioned ledger."""
from copy import deepcopy
from . import ledger as L, codec, opening_restoration as opening

PROFILE = "r37-disposable-test-1"
ROLES = ("admitter", "founder", "review1", "review2", "review3", "review4")
REVIEW = set(ROLES[2:])
TERMS = "independent-unpaid-test-seat-8.3-8.4"
SCOPE = "reserve-test-service-only"


def require(condition, reason):
    if not condition:
        raise L.LedgerError(reason)


def threshold(n):
    return 2*n//3 + 1 if n else None


def message(role, record):
    return b"R37/TEST/1\0" + codec.canonical([role, record])


def status(book):
    n = len(book["seats"])
    return dict(mode=book["mode"], enrolled=n, required=threshold(n),
                epoch=book["epoch"], opening=book["opening"], due=book["due"],
                unused=book["remaining"])


class TrialLedger(L.Ledger):
    """Only transfers and the narrow signed TEST actions below are admitted."""

    def __init__(self, origin, trusted, crypto=None):
        origin = deepcopy(origin)
        L._object(origin, {"instrument", "signatures"}, "origin")
        x = L._object(origin["instrument"], {"genesis", "roles", "opening", "budget",
                     "expiry", "profile", "scope", "pins", "build"}, "instrument")
        require(x["profile"] == PROFILE and x["scope"] == SCOPE and x["pins"] == opening.PINS
                and x["build"] == trusted["build"] and x["roles"]["admitter"] == trusted["admitter"]
                and codec.digest("instrument37", x) == trusted["origin"], "wrong TEST instrument")
        g = x["genesis"]
        accounts, validators = g["accounts"], g["validators"]
        require(g == L.make_genesis(accounts, validators, PROFILE, pq_only=True)
                and set(accounts) == {"reserve", "provider", "human", "agent"}
                and set(validators) == {"v1", "v2", "v3", "v4"}, "foreign genesis")
        super().__init__(g, crypto)
        roles = L._object(x["roles"], set(ROLES), "roles")
        seen = set()
        for policy in [a["policy"] for a in accounts.values()] + list(validators.values()) + list(roles.values()):
            self._policy(policy, [], 1, admitted=L.PQ_ONLY_ALGORITHMS)
            self._unique_genesis_keys(policy, seen)
        self._chain_id = self._tip = trusted["origin"]
        self._state["a27"] = dict(roles=roles, seats={}, mode="B", epoch=0, sequence=0,
            anchor=self.chain_id, opening=L._integer(x["opening"], 1), expiry=L._integer(x["expiry"], 1),
            remaining=L._integer(x["budget"], 1, accounts["reserve"]["balance"]), due=0)
        self.check(origin["signatures"], x, {"admitter", "founder", "reserve"}, roles, accounts)

    def check(self, signatures, record, required, roles, accounts, voters=None):
        L._object(signatures, label="approvals")
        voters = voters or {}
        extra = set(signatures) - required
        require(required <= set(signatures) and extra <= REVIEW | set(voters),
                "missing or unrecognized capacity")
        require(len(extra & REVIEW) >= threshold(len(REVIEW)), "review quorum")
        if voters:
            require(len(extra & set(voters)) >= threshold(len(voters)), "Governor quorum")
        for role, signature in signatures.items():
            policy = (accounts[role]["policy"] if role in accounts else
                      voters[role]["policy"] if role in voters else roles[role])
            self._authorize(policy, signature, message(role, record), [], all_keys=True)

    def proposal(self, action, data, until=None):
        b = self._state["a27"]
        return dict(kind="a27", origin=self.chain_id, mode=b["mode"], epoch=b["epoch"],
                    sequence=b["sequence"], until=self.height+1 if until is None else until,
                    anchor=b["anchor"],
                    action=action, data=deepcopy(data))

    def _execute(self, transactions, height, **options):
        require(type(transactions) is list and len(transactions) == 1, "single certified step")
        return super()._execute(transactions, height, **options)

    def _apply(self, state, item, height):
        b = state["a27"]
        accounts = state["accounts"]
        L._object(item, label="envelope")
        body = L._object(item.get("body"), label="body")
        if body.get("kind") in ("recover", "set_recovery", "rotate", "clear_recovery"):
            require(body.get("actor") in ("human", "agent"), "participant custody only")
            super()._apply(state, item, height)
            actor = accounts[body["actor"]]
            for key in ("policy", "recovery"):
                if key in actor:
                    seen = set()
                    for policy in [*b["roles"].values(), *(s["policy"] for s in b["seats"].values()),
                                   actor[key]]:
                        self._unique_genesis_keys(policy, seen)
            return
        if body.get("kind") == "transfer":
            require("actor" in body and "payload" in body, "payment fields")
            if body["actor"] == "reserve":
                require(b["due"] > 0 and body["payload"] == {"to": "provider", "amount": b["due"]},
                        "only accrued settlement")
                b["due"] = 0
            return super()._apply(state, item, height)
        L._object(item, {"body", "signatures"}, "decision")
        L._object(body, {"kind", "origin", "epoch", "sequence", "mode", "until", "anchor",
                         "action", "data"}, "proposal")
        action, data = body["action"], body["data"]
        require(codec.canonical(body) == codec.canonical(self.proposal(action, data, body["until"])), "stale decision")
        L._integer(body["until"], height)
        roles = dict(b["roles"])
        required, voters = {"founder"}, {}
        if action == "appoint":
            L._object(data, {"seat", "policy", "terms", "evidence", "eligible", "unlinked",
                             "control", "conflict", "voluntary"}, "pure appointment")
            name = L._identifier(data["seat"])
            require(name.startswith("gov-") and name not in b["seats"], "new seat only")
            require(data["terms"] == TERMS and data["eligible"] is True and data["unlinked"] is True
                    and data["conflict"] is False and data["voluntary"] is True, "8.6 review required")
            L._identifier(data["evidence"])
            control = L._identifier(data["control"])
            require(control not in set(roles) | set(accounts) | set(state["validators"])
                    | {s["control"] for s in b["seats"].values()}, "shared control")
            policy = data["policy"]
            self._policy(policy, [], 1, admitted=L.PQ_ONLY_ALGORITHMS)
            seen = set()
            for p in [*roles.values(), *state["validators"].values(),
                      *(a[k] for a in accounts.values() for k in ("policy", "recovery") if k in a),
                      *(s["policy"] for s in b["seats"].values()), policy]:
                self._unique_genesis_keys(p, seen)
            roles["accept"] = policy
            required.add("accept")
            b["seats"][name] = dict(data, effective=height)
            b["epoch"] += 1
        elif action == "constitute":
            require(data == {} and b["mode"] != "G" and len(b["seats"]) >= b["opening"],
                    "opening roster or one-way boundary")
            # Fresh proofs of readiness, never a vote on an appointment.
            required.clear()
            voters = b["seats"]
            b["mode"] = "G"
            b["epoch"] += 1
        elif action == "terminate":
            require(data == {} and b["mode"] == "B", "no active mandate")
            b["mode"] = "hold"
        elif action == "commit":
            L._object(data, {"amount", "purpose", "capacity"}, "service")
            require(data["purpose"] == SCOPE and data["capacity"] == b["mode"], "scope")
            amount = L._integer(data["amount"], 1, b["remaining"])
            required = {"reserve", "provider"}
            if b["mode"] == "G":
                voters = b["seats"]
            else:
                require(b["mode"] == "B" and height <= b["expiry"], "mandate unavailable")
                required.add("founder")
            b["remaining"] -= amount
            b["due"] += amount
            require(b["due"] <= accounts["reserve"]["balance"], "funding")
        else:
            raise L.LedgerError("outside disposable TEST")
        self.check(item["signatures"], body, required, roles, accounts, voters)
        b["anchor"] = codec.digest("certified-decision37", [height, self.tip, body])
        b["sequence"] += 1
