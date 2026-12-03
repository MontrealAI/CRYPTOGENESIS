"""Read-only audit of an enrolled valueless SOV history against an external head."""

import argparse
from base64 import b32encode
from hashlib import sha256
import json
from pathlib import Path

from . import sdk, wallet
from .codec import MAX_INT, digest
from .custody import _commitment
from .ledger import LedgerError


def _units(value):
    if type(value) is not int or not 0 <= value <= MAX_INT:
        raise LedgerError("native units must be nonnegative protocol integers")
    return value


def _opening(genesis):
    asset = genesis.get("native_asset", {})
    if (not asset or "financial_authority" in genesis
            or "omega_reserve" not in genesis or "omega_treasury" not in genesis):
        raise LedgerError("audit requires an enrolled valueless SOV reserve and treasury")
    allocations = {name: _units(record["balance"]) for name, record in genesis["accounts"].items()}
    reserve = genesis["omega_reserve"]["account"]
    treasury = genesis["omega_treasury"]["account"]
    if reserve not in allocations or treasury not in allocations or treasury == reserve:
        raise LedgerError("reserve and treasury require distinct allocated accounts")
    ceiling = _units(genesis["omega_reserve"]["ceiling"])
    if sum(allocations.values()) != ceiling:
        raise LedgerError("allocation sum differs from the committed ceiling")
    return allocations, reserve, treasury, ceiling


def _custody(state, reserve, treasury):
    balances = {name: _units(record["balance"]) for name, record in state["accounts"].items()}
    compute = state.get("compute", {})
    if set(compute) - {"contracts", "jobs", "evm", "storage", "grants", "receipts"}:
        raise LedgerError("unrecognized Compute custody layout requires a reviewed auditor")
    return {
        "frontier_reserve": balances.pop(reserve),
        "treasury": balances.pop(treasury),
        "liquid_non_designated_accounts": sum(balances.values()),
        "wasm_contracts": sum(_units(c["balance"]) for c in compute.get("contracts", {}).values()),
        "evm_contracts": sum(_units(c["balance"]) for c in compute.get("evm", {}).values()),
        "job_escrow": sum(_units(j["escrow"]) for j in compute.get("jobs", {}).values()),
    }


def _circulation(genesis, state, height, buckets):
    """Partition all base units under an explicit account-based circulation convention."""
    from .monetary_constitution import inspection
    from .monetary_treasury import budgets

    accounts = state["accounts"]
    budget_units = sum(_units(accounts[name]["balance"]) for name in budgets(genesis).values())
    pool = genesis.get("contribution_pool", {}).get("account")
    pool_units = _units(accounts[pool]["balance"]) if pool is not None else 0
    locked = 0
    if "monetary_constitution" in genesis:
        for name, terms in inspection(genesis, state, height)["vesting"].items():
            if terms["locked"] > accounts[name]["balance"]:
                raise LedgerError("unvested principal exceeds the certified account balance")
            locked += terms["locked"]
    eligible = buckets["liquid_non_designated_accounts"] - budget_units - pool_units - locked
    if eligible < 0:
        raise LedgerError("circulation exclusions exceed the remaining account balance")
    excluded = {"original_reserve": buckets["frontier_reserve"], "treasury": buckets["treasury"],
                "governed_budgets": budget_units, "contribution_pool_cash": pool_units,
                "unvested_principal": locked, "wasm_contracts": buckets["wasm_contracts"],
                "evm_contracts": buckets["evm_contracts"],
                "all_job_escrow": buckets["job_escrow"] + buckets.get("original_job_escrow", 0)}
    if eligible + sum(excluded.values()) != sum(buckets.values()):
        raise LedgerError("circulation categories do not partition the certified supply")
    return {"account_circulation_units": str(eligible),
            "excluded_units_by_category": {name: str(n) for name, n in excluded.items()}}


class _Awards:
    """Reconstruct the funding journal from certified instructions, separately from consensus code."""

    def __init__(self, scalable=False, institutional=False):
        from .commission_archive import Index
        self.index = Index() if scalable else None
        self.institutional = institutional
        self.canceled = {}
        self.orders = {}
        self.awards = {}
        self.artifacts = set()
        self.evidence = set()
        self.paid = 0

    def record(self, envelope, height, parent):
        body = envelope["body"]
        kind, payload = body["kind"], body["payload"]
        if kind in ("cancel_instrument", "refund_sponsored_work") and self.institutional:
            job = payload["job"]
            if job not in self.orders or job in self.canceled or job in self.awards:
                raise LedgerError("canceled milestone is missing, paid or previously refunded")
            self.canceled[job] = kind
            if self.index is not None:
                self.index.record(envelope, height)
            return
        if kind not in ("commission_contribution", "commission_instrument", "reward_contribution"):
            return
        if self.index is not None:
            self.index.record(envelope, height)
        if kind in ("commission_contribution", "commission_instrument"):
            for step in payload["steps"] if kind == "commission_instrument" else [payload]:
                job = step["job"]
                if job in self.orders or (self.institutional and step.get("parent") != parent):
                    raise LedgerError("repeated commission identity or unauthorized predecessor")
                self.orders[job] = {k: v for k, v in step.items() if k not in ("job", "parent", "archive_paths")}
                self.orders[job].update(commission_height=height, commissioners=sorted(envelope["approvals"]))
            return
        job = payload["job"]
        order = self.orders.get(job)
        if (order is None or payload.get("parent") != parent or body["actor"] != order["payee"] or payload["criteria"] != order["criteria"]
                or job in self.awards or job in self.canceled or payload["artifact"] == payload["evidence"]
                or any(tag in self.artifacts or tag in self.evidence for tag in (payload["artifact"], payload["evidence"]))
                or not order["commission_height"] < height <= order["deadline"]):
            raise LedgerError("reward does not identify a distinct, timely commissioned artifact")
        self.awards[job] = {"artifact": payload["artifact"], "evidence": payload["evidence"], "reward_height": height,
                            "reviewers": sorted(envelope["proof"]["reviewers"])}
        self.artifacts.add(payload["artifact"])
        self.evidence.add(payload["evidence"])
        if order.get("funding") != "sponsored":
            self.paid += _units(order["amount"])

    def reconcile(self, state, height):
        summary = state["omega_reserve"]
        if self.index is not None:
            reconstructed = {"root": self.index.root, "issued": len(self.orders), "settled": len(self.awards)}
            if reconstructed != summary["archive"]:
                raise LedgerError("reconstructed historical receipt archive differs from consensus")
        elif set(summary["commissions"]) != set(self.orders):
            raise LedgerError("reserve order register differs from certified instructions")
        if self.paid != _units(summary["paid"]):
            raise LedgerError("reserve register differs from certified instructions")
        if not summary["commissions"].keys() <= self.orders.keys():
            raise LedgerError("retained work order lacks a certified signed instruction")
        committed = 0
        for job, order in self.orders.items():
            active = job not in self.awards and job not in self.canceled and height < order["deadline"]
            if not active and job not in summary["commissions"] and self.index is not None:
                continue
            stored = summary["commissions"].get(job)
            expected = order | self.awards.get(job, {})
            if stored != expected:
                raise LedgerError("certified commission or award differs from its retained record")
            if active and order.get("funding") != "sponsored":
                committed += _units(order["amount"])
        return committed


    def escrow(self, genesis, state):
        """Match every unsettled signed milestone to the exact credited source and native Job."""
        sources = {"endowment": genesis["omega_reserve"]["account"], "sponsored": genesis["contribution_pool"]["account"]}
        expected = {}
        held = dict.fromkeys(sources, 0)
        returned = dict.fromkeys(sources, 0)
        for job, order in self.orders.items():
            source = order.get("funding", "endowment")
            if job in self.canceled:
                returned[source] += _units(order["amount"])
            elif job not in self.awards:
                key = sha256(b"SOV/sponsored-native-job/v1\0" + job.encode("ascii")).digest()
                prefix = "pool." if source == "sponsored" else "end."
                ident = prefix + b32encode(key).decode("ascii").lower().rstrip("=")
                expected[ident] = (sources[source], order["payee"], order["amount"], order["deadline"])
                held[source] += _units(order["amount"])
        observed = {ident: (record["sponsor"], record["worker"], _units(record["escrow"]), record["expires"])
                    for ident, record in state.get("compute", {}).get("jobs", {}).items()
                    if record["sponsor"] in sources.values() and record["escrow"]}
        if expected != observed:
            raise LedgerError("unpaid milestone opens, cancellations and awards differ from the funded Job escrows")
        return held, returned


def verify_history(genesis, seals, *, pins, accounts=(), backend=None):
    """Audit from genesis. The caller authenticates pins independently of the supplied export."""
    from qualification.unified_network import StandardCrypto, verify_certified
    from qualification.unified_rules import StandardNativeLedger

    if type(pins) is not dict or set(pins) != {"chain_id", "height", "block_id", "state_root"}:
        raise LedgerError("supply the independently retained chain ID, height, block ID and state root")
    terminal_height = _units(pins["height"])
    for key in ("chain_id", "block_id", "state_root"):
        _commitment(pins[key], key)
    allocations, reserve, treasury, ceiling = _opening(genesis)
    chain = StandardNativeLedger(genesis, StandardCrypto() if backend is None else backend)
    if chain.chain_id != pins["chain_id"]:
        raise LedgerError("genesis differs from the retained chain identity")
    institutional = "frontier_institution" in genesis
    awards = _Awards("commission_archive" in genesis, institutional)
    constitution = genesis.get("monetary_constitution")
    clock = constitution["start_utc"] if constitution else None
    annual_paid = 0
    pool_receipts = dict.fromkeys(("treasury", "voluntary", "commercial"), 0)

    def inspect(block=None):
        nonlocal clock, annual_paid
        state = chain.state
        buckets = _custody(state, reserve, treasury)
        committed = awards.reconcile(state, chain.height)
        escrowed, returned = awards.escrow(genesis, state) if institutional else ({"endowment": 0}, {})
        original_escrow = escrowed["endowment"]
        if (sum(buckets.values()) != ceiling
                or allocations[reserve] != awards.paid + buckets["frontier_reserve"] + original_escrow):
            raise LedgerError("custody or reserve movements differ from immutable genesis")
        if institutional:
            if "returned" in state["frontier_institution"] and state["frontier_institution"]["returned"] != len(awards.canceled):
                raise LedgerError("archived return count differs from certified refund instructions")
            buckets["original_job_escrow"] = original_escrow
            buckets["job_escrow"] -= original_escrow
            committed = original_escrow
            available = buckets["frontier_reserve"]
        else:
            available = buckets["frontier_reserve"] - committed
        if available < 0:
            raise LedgerError("outstanding reserve commitments exceed remaining funds")
        extra = {}
        if constitution and institutional:
            from .monetary_constitution import complete_months
            fund = genesis["contribution_pool"]["account"]
            for envelope in block["transactions"] if block else ():
                body = envelope["body"]
                data = body["payload"]
                if body["kind"] == "attest_monetary_time":
                    origin = constitution["start_utc"]
                    if complete_months(origin, data["utc"]) // 12 != complete_months(origin, clock) // 12:
                        annual_paid = 0
                    clock = data["utc"]
                elif body["kind"] == "reward_contribution":
                    annual_paid += awards.orders[data["job"]]["amount"]
                elif body["kind"] == "fund_contributions":
                    pool_receipts[data["source"]] += data["amount"]
                elif body["kind"] == "treasury_disbursement" and data["recipient"] == fund:
                    pool_receipts["treasury"] += data["amount"]
            sponsored_paid = sum(awards.orders[job]["amount"] for job in awards.awards
                                 if awards.orders[job].get("funding") == "sponsored")
            book = state["contribution_pool"]
            room = constitution["annual_limit"] - annual_paid - sum(escrowed.values())
            if (state["monetary_constitution"]["utc"] != clock or room < 0
                    or state["monetary_constitution"]["current_year_total"] != annual_paid
                    or book["funded"] != {source: str(n) for source, n in pool_receipts.items()}
                    or str(sponsored_paid) != book["paid"] or sum(pool_receipts.values()) !=
                    state["accounts"][fund]["balance"] + escrowed["sponsored"] + sponsored_paid):
                raise LedgerError("calendar, pool or obligation totals differ from the certified journal")
            extra["annual_available"] = str(room)
            extra["year_paid"] = str(annual_paid)
        if institutional:
            extra["milestone_escrow_by_source"] = {k: str(v) for k, v in escrowed.items()}
            extra["cumulative_principal_returned_by_source"] = {k: str(v) for k, v in returned.items()}
        return {**extra, "height": chain.height, "block_id": chain.tip, "state_root": chain.state_commitment(),
                "supply": str(ceiling), "custody": {name: str(n) for name, n in buckets.items()},
                "circulation": _circulation(genesis, state, chain.height, buckets),
                "reserve_committed": str(committed), "reserve_available": str(available),
                "reserve_paid": str(awards.paid), "reward_count": len(awards.awards)}

    checkpoints = [inspect()]
    for seal in seals:
        if chain.height >= terminal_height:
            raise LedgerError("history contains a seal beyond the retained height")
        chain = verify_certified(chain, seal)
        block = seal["native_block"]["body"]
        for envelope in block["transactions"]:
            awards.record(envelope, chain.height, block["parent_hash"])
        checkpoints.append(inspect(block))
    if (chain.height, chain.tip, chain.state_commitment()) != (terminal_height, pins["block_id"], pins["state_root"]):
        raise LedgerError("certified history differs from retained terminal pins")

    wallets = {}
    for account in accounts:
        proof = sdk.balance_proof(chain, account)
        balance = sdk.verify_balance_proof(proof, chain_id=pins["chain_id"], height=terminal_height,
                                           tip=pins["block_id"], state_root=pins["state_root"], account=account)
        wallets[account] = {"base_units": balance, "proof": proof}
    return {"schema": "sov.valueless-monetary-audit.v1", "pins": dict(pins), "native_asset": genesis["native_asset"],
            "ceiling_base_units": str(ceiling), "allocations": {name: str(n) for name, n in sorted(allocations.items())},
            "reserve_account": reserve, "treasury_account": treasury, "checkpoints": checkpoints,
            "account_proofs": wallets, "evolution_constitution": genesis.get("evolution_registry", {}).get("constitution"),
            "supply_rule": "fixed-genesis-allocation", "genesis_commitment": digest("genesis", genesis)}


def main():
    from qualification.native_history import seal_reader

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("seals", type=Path)
    parser.add_argument("--pins", required=True, type=Path)
    parser.add_argument("--account", action="append", default=[])
    args = parser.parse_args()
    pins = wallet.read_json(args.pins)
    if set(pins) == {"chain_id", "height", "tip", "root"}:
        pins = {"chain_id": pins["chain_id"], "height": pins["height"],
                "block_id": pins["tip"], "state_root": pins["root"]}
    read = seal_reader(args.seals)
    seals = (read(h) for h in range(1, _units(pins["height"]) + 1))
    report = verify_history(wallet.read_json(args.genesis), seals, pins=pins, accounts=args.account)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
