"""A watch-only client for witnessed balances and detached transaction assembly."""

from pathlib import Path

from . import archive, custody, native_accounts, state_proof
from .ledger import LedgerError, SUSTAINED_ROUND_PROFILE, _identifier, _integer, _object
from .history_renewal import retained_checkpoint


BALANCE_PROOF = "cryptogenesis.native-balance.v1"
ACCOUNT_RECORD = "cryptogenesis.native-account-page.v1"


def balance_proof(ledger, account):
    """Export an exact account record from a certified native paged state."""
    _identifier(account, "account")
    if ledger.genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE:
        raise ValueError("balance page proofs require the sustained native profile")
    return {"schema": BALANCE_PROOF, "chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip,
            "state_root": ledger.state_commitment(), "account": account,
            "record": state_proof.record_proof(ledger, "accounts", account, ACCOUNT_RECORD)}


def verify_balance_proof(proof, *, chain_id, height, tip, state_root, account):
    """Use the original chain, height, tip and state root from the verifier's own trusted head."""
    _identifier(account, "account")
    _integer(height, label="certified height")
    _object(proof, {"schema", "chain_id", "height", "tip", "state_root", "account", "record"}, "balance proof")
    if (proof["schema"] != BALANCE_PROOF or type(proof["height"]) is not int
            or (proof["chain_id"], proof["height"], proof["tip"], proof["state_root"], proof["account"])
            != (chain_id, height, tip, state_root, account)):
        raise ValueError("balance proof differs from the selected account or independently certified checkpoint")
    record = state_proof.verify_record_proof(proof["record"], state_root, "accounts", account, ACCOUNT_RECORD)
    return str(_integer(record["balance"], label="native balance"))


def native_supply(ledger):
    """Reconcile native balances at a verified head against its genesis allocation."""
    state = ledger._state
    owners = state["accounts"]
    accounts = owners.supply if isinstance(owners, native_accounts.Accounts) else sum(
        record["balance"] for record in owners.values())
    compute = state.get("compute", {})
    contracts = sum(item["balance"] for item in compute.get("contracts", {}).values())
    escrow = sum(item["escrow"] for item in compute.get("jobs", {}).values())
    evm = sum(item["balance"] for item in compute.get("evm", {}).values())
    total = accounts + contracts + escrow + evm
    if total != sum(item["balance"] for item in ledger.genesis["accounts"].values()):
        raise ValueError("native custody buckets differ from the genesis allocation")
    buckets = {"accounts": str(accounts), "contracts": str(contracts), "job_escrow": str(escrow), "total": str(total)}
    if "evm" in compute:
        buckets["evm_contracts"] = str(evm)
    return buckets


def certified_transaction_fee(packet, state, height):
    """Read the charge at this position in a verified history."""
    body = packet["body"]
    payload = body["payload"]
    fee = payload.get("fee", 0)
    if body["kind"] != "compute":
        return fee

    from sovereign_compute import evm, prague_state_intent

    profile = prague_state_intent.PROFILE
    if payload["action"] not in evm.ACTIONS or payload["input"].get("runtime") != profile:
        return fee

    from .submission import transaction_id

    # Prague V5 messages are exclusive blocks. Their post-state has the exact
    # receipt even when a later block drops it from the retained receipt window.
    receipt = state["compute"]["receipts"].get(transaction_id(packet))
    sponsor = payload.get("fee_sponsor", {}).get("account")
    if (receipt is None or receipt["height"] != height or receipt["action"] != payload["action"]
            or receipt.get("evm_profile") != profile or receipt.get("fee_sponsor") != sponsor
            or receipt.get("evm_meter", {}).get("reserved_fee") != fee):
        raise LedgerError("Prague V5 fee requires the exact certified Compute receipt")
    return _integer(receipt["fee"], 1, fee, "certified fee")


def monetary_accounts(genesis):
    """Return only custody roles explicitly designated in the chain's genesis."""
    roles = {role: genesis[field]["account"] for role, field in
            (("reserve", "omega_reserve"), ("treasury", "omega_treasury")) if field in genesis}
    if "monetary_constitution" in genesis:
        roles.update({f"budget.{label}": name for label, name in genesis["monetary_constitution"]["budgets"].items()})
        roles.update({f"vesting.{name}": name for name in genesis["monetary_constitution"]["vesting"]})
    if "contribution_pool" in genesis:
        roles["sponsored"] = genesis["contribution_pool"]["account"]
    return roles


def monetary_inspection(ledger):
    genesis = ledger.genesis
    roles = monetary_accounts(genesis)
    if not roles:
        return None
    state = ledger._state
    balances = state["accounts"]
    designated = {role: str(balances[name]["balance"]) for role, name in roles.items()}
    ordinary = sum(entry["balance"] for name, entry in balances.items() if name not in roles.values())
    view = {"accounts": roles, "designated_balances": designated, "other_account_balances": str(ordinary),
            "genesis_allocation_total": str(sum(entry["balance"] for entry in genesis["accounts"].values()))}
    if "reserve" in roles:
        from .omega_reserve import committed
        obligations = committed(state, ledger.height + 1)
        reserve = int(designated["reserve"])
        if "active_commission_pages" in genesis:
            from .active_commissions import SIZE
            used = len(state["omega_reserve"]["commissions"])
            pages = state["omega_reserve"]["active_pages"]
            view["active_commission_storage"] = {"reserved_pages": pages, "occupied_pages": (used + SIZE - 1) // SIZE,
                                                 "retained_rows": used, "reserved_slots": pages * SIZE}
        available = reserve - obligations
        if "frontier_institution" in genesis:
            from . import frontier_institution as institution
            obligations = institution.held(genesis, state, institution.ENDOWMENT)
            available = reserve
            view["unspent_original_endowment"] = str(reserve + obligations)
            view["sponsored_job_escrow"] = str(institution.held(genesis, state, "sponsored"))
        view.update(reserve_paid=str(state["omega_reserve"]["paid"]), reserve_committed=str(obligations),
                    reserve_available=str(available))
    if "monetary_constitution" in genesis:
        from . import monetary_constitution as civil
        calendar = civil.inspection(genesis, state, ledger.height)
        view["calendar"] = {key: str(value) for key, value in calendar.items() if key != "vesting"}
        view["vesting"] = {account: {key: str(value) for key, value in amounts.items()}
                           for account, amounts in calendar["vesting"].items()}
    if "sponsored" in roles:
        pool = state["contribution_pool"]
        view["sponsored_pool"] = {"funded": dict(pool["funded"]), "paid": pool["paid"],
                                  "liquid": designated["sponsored"]}
    return view


def fee_sponsor_reference(ledger, payer):
    account = ledger._state["accounts"].get(_identifier(payer, "fee sponsor"))
    if account is None:
        raise ValueError("unknown fee sponsor")
    return {"account": payer, "nonce": account["nonce"], "policy_version": account["policy"]["version"]}


def transfer_payload(ledger, recipient, amount, *, fee_sponsor=None):
    payload = {"to": recipient, "amount": amount}
    if fee_sponsor is not None:
        payload["fee_sponsor"] = fee_sponsor_reference(ledger, fee_sponsor)
    return payload


class WitnessedClient:
    """Use the client's protected local witness state and a portable public archive."""

    def __init__(self, archive_path, trust_state):
        self._trust_state = Path(trust_state)
        self._checkpoint = retained_checkpoint(self._trust_state)
        self._ledger = archive.verify_archive(Path(archive_path), checkpoint=self._checkpoint,
                                              expected_tip=self._checkpoint["block_id"])
        if self._ledger.height != self._checkpoint["height"]:
            raise ValueError("archive must end at the currently witnessed height")

    def _current(self):
        if retained_checkpoint(self._trust_state) != self._checkpoint:
            raise ValueError("witnessed head advanced; open the updated archive")
        return self._ledger

    def head(self):
        ledger = self._current()
        return {"chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip,
                "native_asset": ledger.genesis.get("native_asset")}

    def supply(self):
        ledger = self._current()
        return {"chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip,
                "state_root": ledger.state_commitment(), "base_units": native_supply(ledger)}

    def balance_proof(self, account):
        return balance_proof(self._current(), account)

    def balance(self, account):
        record = self._current()._state["accounts"].get(account)
        if record is None:
            raise ValueError("account is absent from the witnessed head")
        return record["balance"]

    def transfer_request(self, owner, recipient, amount, *, valid_for=20, fee_sponsor=None):
        """Prepare the exact unsigned object reviewed by the offline custody signer."""
        ledger = self._current()
        payload = transfer_payload(ledger, recipient, amount, fee_sponsor=fee_sponsor)
        return custody.prepare_request(ledger, "transfer", owner, payload, valid_for=valid_for)

    def sponsorship_request(self, sponsor, account, policy, amount, *, valid_for=20):
        return custody.prepare_request(self._current(), "sponsor_account", sponsor,
                                      {"account": account, "policy": policy, "amount": amount}, valid_for=valid_for)

    def review(self, request):
        return custody.inspect_request(self._current(), request)

    def assemble(self, request, approved_request, fragments):
        """Return a validated signed transaction for the operator's ordinary submit RPC workflow."""
        return custody.combine_fragments(self._current(), request, approved_request, fragments)
