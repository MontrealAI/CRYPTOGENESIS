"""Proposed progressive delegation. Closed, valueless TEST ledger extension only."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re

from cryptogenesis import codec, ledger as L, sov_constitution as money
from cryptogenesis.ledger import _object, _integer, _identifier
from cryptogenesis import reserve_mandates as native
from . import recovery

EDITION = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"
AMENDMENT = "1e9d276ce9366b716ffa3215a97159d112e4d703a9138ea0f6d20d97efeebbdf"
PROFILES = ("constitutional-test", "financial-design-shadow-test")
PURPOSE = dict(frontier="discovery", security="operations", ecosystem="builders", treasury="continuity")
PAYERS = (*PURPOSE, "personal")
OPENING = {k: money.OPENING_ATOMS * bps // 10000
           for k, (_, bps) in zip(PAYERS, money.ALLOCATION_BPS, strict=True)}
OPENING.update(provider=0, fees=0)
VALIDATORS = ("v1", "v2", "v3", "v4")
REVIEWS = ("review1", "review2", "review3", "review4")
ROLES = ("founder", "operator", *REVIEWS, *recovery.ROLES)
SIGNERS = ("founder", "operator", *PAYERS, *recovery.FOUNDERS)
TERMS = dict(founder="Vincent Boucher", unit="valueless-TEST", opening=4, expiry=80,
             budget=2000, fee=9, purposes=PURPOSE, recipient="provider",
             authority=["create", "assign", "mandate", "revoke", "order"],
             appointment="unpaid-voluntary-additive-8.6-until-lawful-exit",
             delegation="exact-invoice-only-no-subdelegation",
             priority="fully-reserved-first-earned-first-paid-per-payer",
             recovery="same-holder-only", control="one-fixture-operator-no-field-independence",
             status="unsigned-review-no-activation")


def build():
    files = [Path(__file__), Path(recovery.__file__), Path(L.__file__), Path(money.__file__),
             Path(native.__file__)]
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in files}


def require(ok, why):
    if not ok:
        raise L.LedgerError(why)


def message(role, body):
    return b"PD/TEST/1\0" + codec.canonical([role, body])


def capacity(action, mode):
    # A single record can bind F and B. No absent Governor signature is invented.
    if action in ("create", "assign", "mandate", "revoke"):
        return "F+" + mode
    if action == "order":
        return mode
    if action == "pay":
        return "G" if mode == "G" else "exact-prior-B"
    if action in ("appoint", "terminate", "veto", "strategy"):
        return "F"
    if action in recovery.ACTIONS:
        return "G-confirmation" if mode == "G" else "two-panels"
    if action == "constitute":
        return "readiness"
    return "owner" if action == "personal" else "execution"


def threshold(n):
    return n * 2 // 3 + 1


def get(records, name):
    require(_identifier(name) in records, "unknown record")
    return records[name]


def reserve(pd, payer):
    """All unpaid claims plus uncommitted live capacity. Never count the same unit twice."""
    held = sum(m["terms"]["cap"] - m["used"] for m in pd["mandates"].values()
               if m["terms"]["payer"] == payer and not (m["revoked"] or m["veto"]))
    return held + sum(c["order"]["amount"] + c["order"]["fee"] for c in pd["claims"].values()
                      if c["status"] in ("due", "approved")
                      and pd["mandates"][c["order"]["id"]]["terms"]["payer"] == payer)


def void_unused(pd, ids):
    for claim in pd["claims"].values():
        order = claim["order"]
        if order["id"] in ids and claim["status"] == "approved":
            claim["status"] = "void"
            pd["mandates"][order["id"]]["used"] -= order["amount"] + order["fee"]


def move(accounts, payer, data):
    require(data["recipient"] == "provider" and data["fee"] == TERMS["fee"], "payment terms")
    source = accounts[payer]
    gross = _integer(data["amount"], 1) + data["fee"]
    require(gross <= source["balance"], "unfunded payment")
    source["balance"] -= gross
    source["nonce"] += 1
    accounts["provider"]["balance"] += data["amount"]
    accounts["fees"]["balance"] += data["fee"]


class Trial(L.Ledger):
    """Only the two disposable identities are admitted. Both share the same transition."""

    def __init__(self, origin, pin, amendment, crypto=None):
        _object(origin, {"instrument", "signatures"})
        x = _object(deepcopy(origin["instrument"]),
                    {"genesis", "roles", "terms", "edition", "amendment", "build", "profile"})
        require(pin == codec.digest("instrument-pd", x) and x["edition"] == EDITION
                and x["amendment"] == amendment == AMENDMENT
                and x["build"] == build() and x["profile"] in PROFILES
                and codec.canonical(x["terms"]) == codec.canonical(TERMS), "instrument mismatch")
        g = x["genesis"]
        require(g == L.make_genesis(g["accounts"], g["validators"], x["profile"], pq_only=True)
                and set(g["validators"]) == set(VALIDATORS)
                and {n: a["balance"] for n, a in g["accounts"].items()} == OPENING, "origin mismatch")
        super().__init__(g, crypto)
        self._chain_id = self._tip = pin
        roles = _object(x["roles"], set(ROLES))
        pd = self._state["pd"] = dict(roles=roles, seats={}, mode="B", epoch=0,
            direction="founding", queue={p: [] for p in PURPOSE}, offices={}, mandates={}, claims={}, recovery=recovery.initial(),
            used_keys=[])
        for p in [*roles.values(), *g["validators"].values(), *(a["policy"] for a in g["accounts"].values())]:
            self._fresh(pd, p, 1)
        self._check(self._state, x, origin["signatures"], set(SIGNERS), review=True)

    def _fresh(self, pd, policy, version):
        self._policy(policy, [], version, admitted=L.PQ_ONLY_ALGORITHMS)
        for key in policy["keys"].values():
            fingerprint = sha256(key.encode("ascii")).hexdigest()
            require(fingerprint not in pd["used_keys"], "used or retired key")
            pd["used_keys"].append(fingerprint)
        pd["used_keys"].sort()

    def _check(self, state, body, signatures, required, review=False, governors=False, extra=None):
        pd, accounts = state["pd"], state["accounts"]
        signed = set(_object(signatures))
        allowed = set(required)
        if review:
            allowed.update(REVIEWS)
            require(len(signed.intersection(REVIEWS)) >= threshold(len(REVIEWS)), "review quorum")
        if governors:
            allowed.update(pd["seats"])
            require(len(signed.intersection(pd["seats"])) >= threshold(len(pd["seats"])), "Governor quorum")
        require(required <= signed <= allowed, "missing or unadmitted signer")
        require("founder" not in signed or pd["recovery"]["active"], "Founder unavailable")
        require(signed.isdisjoint(pd["recovery"]["frozen"]), "custody unavailable")
        policies = {n: a["policy"] for n, a in accounts.items()}
        policies.update(pd["roles"])
        policies.update({n: a["policy"] for n, a in pd["seats"].items()})
        policies.update(extra or {})
        for role, sig in signatures.items():
            self._authorize(policies[role], sig, message(role, body), [], all_keys=True)

    def proposal(self, action, data):
        pd = self._state["pd"]
        return dict(kind="pd", origin=self.chain_id, parent=self.tip, height=self.height+1,
                    mode=pd["mode"], epoch=pd["epoch"], capacity=capacity(action, pd["mode"]),
                    action=action, data=deepcopy(data))

    def _execute(self, transactions, height, **options):
        require(type(transactions) is list and len(transactions) == 1, "one decision per certificate")
        return super()._execute(transactions, height, **options)

    def _apply(self, state, item, height):
        _object(item, {"body", "signatures"})
        b = _object(item["body"])
        action, data = _identifier(b.get("action")), deepcopy(_object(b.get("data")))
        require(codec.canonical(b) == codec.canonical(self.proposal(action, data)), "stale decision")
        pd, accounts = state["pd"], state["accounts"]
        mode, seats, offices = pd["mode"], pd["seats"], pd["offices"]
        grants, claims = pd["mandates"], pd["claims"]

        expired = {i for i, grant in grants.items() if height > grant["terms"]["until"]}
        void_unused(pd, expired)
        for i in expired:
            grants[i]["revoked"] = True
        if mode == "B" and height > TERMS["expiry"]:
            void_unused(pd, grants)
            pd["mode"] = mode = "hold"
            pd["epoch"] += 1

        def authorize(required, review=False, governors=False, extra=None):
            self._check(state, b, item["signatures"], required, review, governors, extra)

        def fresh(policy, version):
            self._fresh(pd, policy, version)

        def control():
            name = _identifier(data["control"])
            used = set(ROLES) | set(VALIDATORS) | set(accounts)
            used.update(s["control"] for s in [*seats.values(), *offices.values()])
            require(name not in used, "shared control")
            fresh(data["policy"], 1)

        def institutional(required, extra=None):
            require(mode == "G" or mode == "B" and height <= TERMS["expiry"], "no institutional authority")
            require(action in TERMS["authority"], "outside instrument")
            if mode == "B" or action != "order":
                required.add("founder")
            if action != "order":
                required.add("operator")
            authorize(required, review=True, governors=mode == "G", extra=extra)

        if action in recovery.ACTIONS:
            recovery.apply(state, action, data, height, authorize, fresh)
            if action == "incapacity":
                void_unused(pd, grants)
        elif action == "strategy":
            _object(data, {"direction"})
            authorize({"founder"})
            pd["direction"] = _identifier(data["direction"])
        elif action in ("appoint", "constitute", "terminate"):
            if action == "appoint":
                _object(data, {"seat", "control", "policy", "evidence", "eligible", "voluntary", "conflict"})
                name = _identifier(data["seat"])
                require(re.fullmatch(r"gov[1-9][0-9]*", name) and name not in seats
                        and data["eligible"] is True and data["voluntary"] is True
                        and data["conflict"] is False and _identifier(data["evidence"]), "ineligible appointment")
                control()
                authorize({"founder", "accept"}, review=True, extra={"accept": data["policy"]})
                seats[name] = dict(policy=data["policy"], control=data["control"])
            elif action == "constitute":
                _object(data, set())
                require(mode != "G" and len(seats) >= TERMS["opening"], "opening or terminal boundary")
                # The signatures certify readiness of the actual roster. They cast no vote on appointment.
                authorize({"operator"}, review=True, governors=True)
                pd["mode"] = "G"
            else:
                _object(data, set())
                require(mode == "B", "already retired")
                authorize({"founder"})
                pd["mode"] = "hold"
            pd["epoch"] += 1
            void_unused(pd, grants)
        elif action == "create":
            _object(data, {"office", "purpose"})
            name = _identifier(data["office"])
            require(name not in offices and data["purpose"] in PURPOSE.values(), "scope or existing office")
            institutional(set())
            offices[name] = dict(purpose=data["purpose"], policy=None, control=None, generation=0)
        elif action == "assign":
            _object(data, {"office", "control", "policy"})
            office = get(offices, data["office"])
            control()
            proof = {"accept": data["policy"]}
            if office["policy"]:
                proof["holder"] = office["policy"]
            institutional(set(proof), proof)
            for i, m in grants.items():
                if m["terms"]["office"] == data["office"]:
                    m["revoked"] = True
                    void_unused(pd, {i})
            office.update(policy=data["policy"], control=data["control"], generation=office["generation"]+1)
        elif action == "mandate":
            _object(data, {"id", "office", "payer", "purpose", "recipient", "limit", "cap", "until", "report", "exit"})
            office = get(offices, data["office"])
            payer = _identifier(data["payer"])
            require(_identifier(data["id"]) not in grants and office["policy"] and payer in PURPOSE
                    and data["purpose"] == office["purpose"] == PURPOSE[payer]
                    and data["recipient"] == "provider" and data["report"] == "certified-receipt"
                    and data["exit"] == "preserve-earned", "mandate scope or reuse")
            _integer(data["until"], height+1)
            _integer(data["limit"], TERMS["fee"]+1, _integer(data["cap"], 1, TERMS["budget"]))
            # One conservative aggregate envelope, including paid and reserved amounts across all grants.
            allocated = sum(m["used"] if m["revoked"] or m["veto"] else m["terms"]["cap"]
                            for m in grants.values())
            require(allocated + data["cap"] <= TERMS["budget"], "aggregate exposure")
            institutional({payer, "provider", "holder"}, {"holder": office["policy"]})
            grants[data["id"]] = dict(terms=deepcopy(data), generation=office["generation"],
                                       used=0, revoked=False, veto=False)
        elif action in ("veto", "revoke"):
            _object(data, {"id"})
            grant = get(grants, data["id"])
            require(not grant["revoked"], "already revoked")
            if action == "veto":
                require(not grant["veto"], "already vetoed")
                authorize({"founder"})
                grant["veto"] = True
            else:
                institutional({grant["terms"]["payer"]})
                grant["revoked"] = True
            void_unused(pd, {data["id"]})
        elif action in ("order", "execute", "pay"):
            _object(data, {"id", "claim", "amount", "fee", "recipient", "purpose"}
                    if action == "order" else {"claim"})
            name = _identifier(data["claim"])
            claim = claims.get(name)
            require((claim is None) == (action == "order"), "unknown or duplicate claim")
            order = data if action == "order" else claim["order"]
            grant = get(grants, order["id"])
            terms = grant["terms"]
            payer = terms["payer"]
            office = offices[terms["office"]]
            if action == "pay":
                require(claim["status"] == "due", "no earned claim")
                # Accrual order follows the certified execute blocks, independently of JSON key ordering.
                require(pd["queue"][payer][0] == name, "earlier claim has priority")
                require(mode == "G" or mode == "B" and claim["mode"] == "B"
                        and height <= TERMS["expiry"], "fresh institutional approval needed")
                require(mode == "G" or height <= terms["until"], "expired preapproval")
                authorize({"operator", payer}, governors=mode == "G")
                move(accounts, payer, order)
                pd["queue"][payer].pop(0)
                claim["status"] = "paid"
            else:
                require(not grant["revoked"] and not grant["veto"] and height <= terms["until"]
                        and office["generation"] == grant["generation"], "mandate not active")
                holder = {"holder": office["policy"]}
                if action == "order":
                    amount = _integer(order["amount"], 1)
                    gross = amount + _integer(order["fee"], TERMS["fee"], TERMS["fee"])
                    require(order["recipient"] == terms["recipient"] and order["purpose"] == terms["purpose"]
                            and gross <= terms["limit"] and gross <= terms["cap"] - grant["used"],
                            "wrong purpose, beneficiary or fee-inclusive limit")
                    institutional({"holder", "provider", payer}, holder)
                    # Apply the stock reserve charging predicate to this exact authorization.
                    # This is a bounded compatibility check, never a stock ledger activation.
                    shadow = dict(id=order["id"], revoked=False, spent_atoms=grant["used"],
                                  terms=dict(recipients=[terms["recipient"]], from_height=height,
                                             through_height=terms["until"], total_atoms=terms["cap"],
                                             per_payment_atoms=terms["limit"]))
                    native.charge(shadow, dict(kind="transfer", payload={
                        "amount": amount, "fee": order["fee"], "to": order["recipient"],
                        native.PAYMENT_FIELD: order["id"]}), height)
                    require(shadow["spent_atoms"] == grant["used"] + gross, "charge mismatch")
                    grant["used"] = shadow["spent_atoms"]
                    claims[name] = dict(order=deepcopy(order), mode=mode, epoch=pd["epoch"],
                                        generation=office["generation"], status="approved")
                else:
                    require(claim["status"] == "approved" and claim["epoch"] == pd["epoch"]
                            and mode == claim["mode"] and (mode == "G" or height <= TERMS["expiry"]),
                            "no executable approval")
                    authorize({"holder", "operator"}, extra=holder)
                    claim["status"] = "due"
                    pd["queue"][payer].append(name)
        elif action == "personal":
            _object(data, {"amount", "recipient", "fee"})
            authorize({"personal"})
            move(accounts, "personal", data)
        else:
            raise L.LedgerError("outside enumerated powers")
        for payer in PURPOSE:
            require(reserve(pd, payer) <= accounts[payer]["balance"], "coverage shortfall")
