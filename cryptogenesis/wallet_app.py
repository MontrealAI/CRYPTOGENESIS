"""Serve the self-custodial SOVEREIGN wallet to the operator's local browser."""

from argparse import ArgumentParser
from base64 import b64decode
from contextlib import nullcontext
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import os
from pathlib import Path
import re
import secrets
import sys
from threading import BoundedSemaphore, Lock
from time import time
import webbrowser

from . import custody, wallet
from ._wallet_qrcode import QrCode
from .certified_time import preview_at_head
from .codec import MAX_BYTES, canonical, digest, loads
from .history_renewal import retained_checkpoint
from .ledger import FEE_SPONSORSHIP, SUSTAINED_ROUND_PROFILE, _identifier, _object
from .sdk import balance_proof, transfer_payload
from .submission import transaction_id
from .wallet_local import LocalWalletState
from .wallet_network import WalletNetwork
from .wallet_storage import AlreadyLocked as WalletAlreadyOpen, private_directory, private_lock
from .wallet_sdk import (
    Gateway, Vault, activity, address, agent_revocation_review, assemble, certify, inspect_agent, inspect_receive, parse_amount, parse_display_amount,
    prepare, prepare_transfer_handoff, receive_card, recipient, sign_with_device,
)


ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/wallet.css": ("wallet.css", "text/css; charset=utf-8"),
          "/wallet.js": ("wallet.js", "text/javascript; charset=utf-8"),
          "/scan-qr.js": ("scan-qr.js", "text/javascript; charset=utf-8")}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
       "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
_DECIMAL_LENGTH = re.compile(r"[0-9]{1,7}")
_SESSION_URL = re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/#[A-Za-z0-9_-]{43}")


def _password(value):
    if type(value) is not str or not 1 <= len(value) <= 5464:
        raise ValueError("invalid local passphrase encoding")
    return b64decode(value, validate=True).decode("utf-8")


def _review(checked):
    body = checked["transaction"]
    payload = body["payload"]
    sponsor = payload.get("fee_sponsor", {}).get("account")
    owner_fee = 0 if sponsor else payload.get("fee", 0)
    result = {"approval": checked["request_id"], "operation": body["kind"], "actor": body["actor"],
            "recipient": payload.get("to", payload.get("account")), "amount": (
                str(payload["amount"]) if "amount" in payload else None),
            "fee": str(payload["fee"]) if "fee" in payload else "0",
            "fee_sponsor": sponsor,
            "total": str(payload["amount"] + owner_fee) if "amount" in payload else None,
            "expires": str(body["valid_until"]), "height": str(checked["anchor"]["height"]),
            "tip": checked["anchor"]["tip"], "chain_id": body["chain_id"],
            "new_keys": digest("wallet-reviewed-policy", payload["policy"]) if "policy" in payload else None,
            "proof_required": checked["possession_policy"] is not None}
    if body["kind"] == "compute":
        from sovereign_compute.native_jobs import BUNDLE_ACTION
        from sovereign_compute.native_sdk import review_data

        result["compute"] = canonical(review_data(payload)).decode("ascii")
        action, details = payload["action"], payload["input"]
        if payload["action"] == BUNDLE_ACTION:
            steps = details["steps"]
            amount = sum(step["amount"] for step in steps)
            result.update(milestones=str(len(steps)), amount=str(amount), total=str(amount + owner_fee))
        if action in ("economic_grant", "economic_act", "economic_revoke"):
            result.update(application_action=action, grant=details["grant"], fee_payer=body["actor"])
        if action == "economic_grant":
            result.update(grantee=details["agent"], mandate_owner=body["actor"], scope=details["scope"]["kind"],
                          grant_limit=str(details["limit"]), grant_per_use=str(details["per_use"]),
                          grant_expires=str(details["expires"]), max_actions=str(details["max_uses"]),
                          stage_limit=str(details["stage_limit"]), stage_actions=str(details["stage_size"]))
        if action == "economic_act":
            principal = details["request"]["quote"]["offer"]["amount"] if details["kind"] == "hire" else 0
            result.update(scope=details["kind"], sequence=str(details["next_use"]), owner_escrow=str(principal),
                          delegate_fee=str(owner_fee), combined_exposure=str(principal + owner_fee))
        if action == "job_commission":
            result.update(amount=str(details["amount"]), total=str(details["amount"] + owner_fee))
        if action == "capital_reinvest":
            principal = details["successor"]["amount"]
            refund = details["refund_units"]
            result.update(amount=str(principal), work_refund=str(refund), total=str(principal + refund + owner_fee))
        if action in ("grant", "revoke", "agent_invoke"):
            result.update(application_action="compute_" + action, grant=details["grant"])
        if action == "grant":
            result.update(grantee=details["agent"], grant_contract=str(details["contract"]),
                          grant_limit=str(details["limit"]), grant_per_use=str(details["per_use"]),
                          grant_expires=str(details["expires"]))
    return result


class WalletHistory:
    def __init__(self, genesis, seals, trust, chain_id):
        from qualification.native_history import NativeHistory, seal_reader
        self.trust, self.chain_id = Path(trust), chain_id
        self.history = NativeHistory(genesis, chain_id, seal_reader(seals), retain_blocks=False)
        self.ledger()

    def ledger(self):
        pin = retained_checkpoint(self.trust)
        if pin["chain_id"] != self.chain_id:
            raise ValueError("wallet history belongs to a different pinned chain")
        if self.history.ledger.height != pin["height"] or self.history.ledger.tip != pin["block_id"]:
            self.history.advance(pin["height"], pin["block_id"], checkpoint=pin)
        return self.history.ledger

    def receipt(self, identity):
        self.ledger()
        return certify(self.history.blocks, identity)

    def activity(self, account, before):
        self.ledger()
        return {**activity(reversed(self.history.blocks), account, before=before), "retained_from": 1}


class CheckpointWalletHistory:
    def __init__(self, genesis=None, chain_id=None, storage=None, policy=None, policy_pin=None,
                 minimum_height=1, *, network=None):
        self.genesis, self.chain_id, self.storage = genesis, chain_id, storage
        self.policy, self.policy_pin, self.minimum_height = policy, policy_pin, minimum_height
        self.network = network

    def _load(self, *, fresh=True):
        from qualification.checkpoint_sync import Follower
        follower = self.network.follower(read_snapshot=True) if self.network else Follower(
            self.storage, self.genesis, self.chain_id, self.policy, self.policy_pin,
            minimum_height=self.minimum_height, read_snapshot=True)
        if not follower.base_height or (fresh and int(time()) >= follower.valid_until):
            follower.close()
            raise ValueError("refresh the independently authenticated wallet checkpoint")
        return follower

    def ledger(self):
        with self._load() as follower:
            return follower.ledger

    def receipt(self, identity):
        with self._load(fresh=False) as follower, follower.certified_blocks(newest=True, include_archive=True) as blocks:
            return certify(blocks, identity)

    def activity(self, account, before):
        with self._load(fresh=False) as follower, follower.certified_blocks(newest=True, include_archive=True) as blocks:
            return {**activity(blocks, account, before=before), "retained_from": follower.archive_status()[0] + 1}


class WalletApplication:
    def __init__(self, history, vault, gateway=None, *, network=None, proposal_inbox=None, agent_store=None, device=None,
                 desktop_release=None, updates=None):
        self.history, self.vault, self.fixed_gateway = history, vault, gateway
        self.network = network
        self.proposal_inbox = proposal_inbox
        self.agent_store = agent_store
        self.device = device
        self.desktop_release = desktop_release
        self.updates = updates
        self.device_lock = Lock()
        self.local = LocalWalletState(vault.root / "local-state")
        self.routes = {
            "overview": self.overview, "create": self.create, "restore": self.restore, "backup": self.backup,
            "check-backup": self.check_backup,
            "receive": self.receive, "prepare": self.prepare, "inspect": self.inspect, "sign": self.sign,
            "assemble": self.assemble, "submit": self.submit, "verify": self.verify,
            "activity": self.activity, "balance-proof": self.balance_proof, "track": self.track, "address": self.address, "open-account": self.open_account,
            "payment-recipient": self.payment_recipient,
            "connect": self.connect, "sync": self.sync, "sync-archive": self.sync_archive, "gateway": self.select_gateway,
            "prepare-handoff": self.prepare_handoff, "prepare-compute": self.prepare_compute,
            "inspect-compute": self.inspect_compute, "prepare-asset": self.prepare_asset, "inspect-asset": self.inspect_asset,
            "revoke-compute-grant": self.prepare_grant_revoke,
            "omega-asset": self.omega_asset,
            "omega-usage": self.omega_usage,
            "jobs": self.jobs, "job-proof": self.job_proof, "job-action": self.job_action,
            "job-commission": self.job_commission,
            "retry": self.retry, "forget": self.forget,
            "proposal-inbox": self.list_handoffs, "review-inbox": self.review_handoff,
            "dismiss-inbox": self.dismiss_handoff,
            "review-agent": self.review_agent, "authorize-agent": self.authorize_agent,
            "agent-drafts": self.agent_drafts, "review-agent-draft": self.review_agent_draft, "sign-device": self.sign_device,
            "review-agent-revocation": self.review_agent_revocation, "revoke-agent": self.revoke_agent,
        }
        if updates is not None:
            self.routes.update({"check-update": updates.check, "install-update": updates.install})

    @property
    def gateway(self):
        return self.network.gateway if self.network else self.fixed_gateway

    def _network(self):
        if self.network is None:
            raise ValueError("this wallet uses a network profile selected at launch")
        return self.network

    def connect(self, data):
        _object(data, {"profile", "pin", "origin"}, "network selection")
        return self._network().configure(data["profile"], data["pin"], data["origin"])

    def select_gateway(self, data):
        _object(data, {"origin"}, "gateway selection")
        return self._network().select_gateway(data["origin"])

    def sync(self, data):
        _object(data, set(), "network refresh")
        return self._network().sync()

    def sync_archive(self, data):
        _object(data, set(), "older history synchronization")
        return self._network().sync_archive()

    def overview(self, data):
        _object(data, {"account"}, "wallet selection")
        try:
            ledger = self.history.ledger()
        except (ValueError, OSError):
            if self.network is None:
                raise
            ledger = None
        network = self.network.describe() if self.network else {
            "configured": True, "scope": "financial" if "financial_authority" in ledger.genesis else "research",
            "chain_id": ledger.chain_id, "origin": self.gateway.origin if self.gateway else None}
        result = {"account": None, "chain_id": network["chain_id"], "tip": None, "height": None, "fees": None,
                  "vaults": [entry["name"] for entry in self.vault.list()], "gateway": self.gateway is not None,
                  "network": network, "managed": self.network is not None, "verified": ledger is not None,
                  "accounts": [], "pending": [], "decimals": 0, "compute_enabled": False,
                  "device_signing": self.device is not None, "agent_drafts": self.agent_store is not None}
        if self.desktop_release is not None:
            result["desktop_release"] = {"sequence": self.desktop_release, "updates": self.updates is not None}
        if network["chain_id"]:
            tracked = self.local.accounts(network["chain_id"])
            result["accounts"] = [{"name": name, "watch_only": vault is None} for name, vault in tracked.items()]
            interrupted = self.local.interrupted(network["chain_id"])
            if interrupted is not None:
                result["interrupted_outbox"] = interrupted
            if interrupted is None or interrupted["ids"]:
                result["pending"] = self.local.pending(network["chain_id"])
        if ledger is None:
            return result
        state = ledger.state
        account = None
        if data["account"]:
            name = _identifier(data["account"], "account")
            owner = state["accounts"].get(name)
            account = {"id": name, "active": owner is not None}
            if owner is not None:
                account.update(balance=str(owner["balance"]), nonce=str(owner["nonce"]),
                               recovery="recovery" in owner, policy_version=owner["policy"]["version"])
        metadata = ledger.genesis
        config = ledger.compute_config() or {}
        commerce = config.get("omega_commerce")
        lot_settlement = False
        if commerce:
            from sovereign_compute import omega_commerce

            lot_settlement = commerce == omega_commerce.LOT_PROFILE
        fees = metadata.get("native_fees")
        return {**result, "account": account, "tip": ledger.tip, "height": str(ledger.height),
                "decimals": metadata.get("native_asset", {}).get("decimals", 0),
                "native_symbol": metadata.get("native_asset", {}).get("symbol"),
                "balance_proofs": metadata.get("round_protocol") == SUSTAINED_ROUND_PROFILE,
                "compute_enabled": bool(config),
                **({"wide_economy_enabled": True} if "wide_economy" in config else {}),
                "omega_enabled": "omega_assets" in config,
                "omega_commerce_enabled": "omega_commerce" in config,
                "omega_lot_enabled": lot_settlement,
                "compute_fee_sponsorship": "fee_sponsorship" in metadata.get("native_compute", {}),
                "omega_usage_enabled": "omega_usage" in config,
                "proposal_inbox": self.proposal_inbox is not None and bool(config),
                "transfer_sponsorship": bool(fees and fees.get("sponsorship") == FEE_SPONSORSHIP),
                "fees": {name: str(fees[name]) for name in ("transfer", "registration")} if fees else None}

    def balance_proof(self, data):
        _object(data, {"account", "tip"}, "balance proof selection")
        ledger = self.history.ledger()
        if data["tip"] != ledger.tip:
            raise ValueError("the certified head changed; refresh before exporting its balance proof")
        return {"document": canonical(balance_proof(ledger, data["account"])).decode("ascii")}

    def track(self, data):
        _object(data, {"account"}, "watch-only account")
        ledger = self.history.ledger()
        name = _identifier(data["account"], "watch-only account")
        if name not in ledger.state["accounts"]:
            raise ValueError("the account is absent from the certified head")
        present = self.local.accounts(ledger.chain_id)
        if name not in present:
            self.local.track(ledger.chain_id, name)
        return {"name": name}

    def address(self, data):
        _object(data, {"account"}, "receiving address")
        ledger = self.history.ledger()
        name = _identifier(data["account"], "receiving account")
        if name not in ledger.state["accounts"]:
            raise ValueError("account still requires certified sponsorship")
        uri = address(ledger.chain_id, name)
        qr = QrCode.encode_text(uri, QrCode.Ecc.MEDIUM)
        matrix = ["".join("1" if qr.get_module(x, y) else "0" for x in range(qr.get_size()))
                  for y in range(qr.get_size())]
        result = {"address": uri, "account": name, "qr": matrix}
        # Optional display only: the QR and clipboard retain the complete native
        # network-bound address. No external account mapping is trusted.
        from .wallet_evm_address import describe, payment_address

        try:
            ref = describe(ledger, name)
            payment = payment_address(ledger, name)
            qr = QrCode.encode_text(payment, QrCode.Ecc.MEDIUM)
            result.update(evm_address=ref["evm_address"], payment_address=payment,
                          payment_qr=["".join("1" if qr.get_module(x, y) else "0"
                                              for x in range(qr.get_size()))
                                      for y in range(qr.get_size())])
        except (ValueError, OSError):
            # Preserve native access on older profiles or unavailable providers.
            pass
        return result

    def payment_recipient(self, data):
        _object(data, {"address", "chain_id"}, "payment destination")
        ledger = self.history.ledger()
        if data["chain_id"] != ledger.chain_id:
            raise ValueError("selected network changed; rescan the payment address")
        name = recipient(data["address"], ledger.chain_id, verified_ledger=ledger)
        if name not in ledger._state["accounts"]:
            raise ValueError("payment recipient is not registered on the verified network")
        return {"account": name, "chain_id": ledger.chain_id, "address": data["address"]}

    def activity(self, data):
        _object(data, {"account", "before"}, "wallet activity")
        return self.history.activity(data["account"], data["before"])

    def open_account(self, data):
        _object(data, {"name", "password"}, "new sponsored account")
        ledger = self.history.ledger()
        name = _identifier(data["name"], "new account")
        if name in ledger.state["accounts"]:
            raise ValueError("the account is already registered; add it as watch-only or restore its vault")
        self.vault.create(name, _password(data["password"]))
        card = receive_card(ledger.chain_id, name, self.vault.policy(name))
        self.local.track(ledger.chain_id, name, name)
        return {"name": name, "card": card}

    def create(self, data):
        _object(data, {"name", "password"}, "wallet creation")
        result = self.vault.create(data["name"], _password(data["password"]))
        return {"name": result["name"]}

    def restore(self, data):
        _object(data, {"name", "backup", "password"}, "wallet restoration")
        result = self.vault.restore(data["name"], loads(data["backup"]), _password(data["password"]))
        return {"name": result["name"]}

    def backup(self, data):
        _object(data, {"name"}, "wallet backup")
        return self.vault.extract(data["name"])

    def check_backup(self, data):
        _object(data, {"backup", "password", "account", "chain_id"}, "wallet backup check")
        account, chain_id = data["account"], data["chain_id"]
        if account is not None or chain_id is not None:
            _identifier(account, "account to check")
            if type(chain_id) is not str or not re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", chain_id):
                raise ValueError("choose a pinned network for the account check")
        keys = self.vault.check_backup(loads(data["backup"]), _password(data["password"]))
        if account is None:
            return {"status": "local"}
        try:
            ledger = self.history.ledger()
        except (ValueError, OSError):
            return {"status": "unavailable"}
        if ledger.chain_id != chain_id:
            return {"status": "unavailable"}
        state = ledger.state
        entry = state["accounts"].get(account)
        if entry is None:
            return {"status": "unavailable"}
        status = "mismatch"
        retired = set(state["retired_families"])
        for role, field in (("spending", "policy"), ("recovery", "recovery")):
            policy = entry.get(field)
            if policy is None:
                continue
            matching = {ledger._family(algorithm) for algorithm, key in keys.items()
                        if policy["keys"].get(algorithm) == key}
            if len(matching - retired) >= policy["threshold"]:
                status = role
                break
        return {"status": status, "account": account, "height": str(ledger.height), "tip": ledger.tip}

    def receive(self, data):
        _object(data, {"account", "vault"}, "receiving identity")
        ledger = self.history.ledger()
        name = _identifier(data["account"], "receive account")
        entry = ledger.state["accounts"].get(name)
        policy = self.vault.policy(data["vault"], version=entry["policy"]["version"] if entry else 1)
        card = receive_card(ledger.chain_id, name, policy)
        return {"card": inspect_receive(card, ledger, fresh=entry is None), "active": entry is not None}

    def prepare(self, data):
        _object(data, {"operation", "actor", "input"}, "wallet intent")
        ledger = self.history.ledger()
        operation, actor, values = data["operation"], data["actor"], data["input"]
        if operation in ("transfer", "sponsor_account"):
            amount_key = "display_amount" if type(values) is dict and "display_amount" in values else "amount"
            fields = {("to" if operation == "transfer" else "card"), amount_key}
            if operation == "transfer" and type(values) is dict and "fee_sponsor" in values:
                fields.add("fee_sponsor")
                _identifier(values["fee_sponsor"], "fee sponsor")
            _object(values, fields, "payment fields")
            if amount_key == "display_amount":
                decimals = ledger.genesis.get("native_asset", {}).get("decimals", 0)
                amount = parse_display_amount(values[amount_key], decimals)
            else:
                amount = parse_amount(values[amount_key])
        if operation == "transfer":
            payload = transfer_payload(ledger, recipient(values["to"], ledger.chain_id, verified_ledger=ledger), amount,
                                       fee_sponsor=values.get("fee_sponsor"))
        elif operation == "sponsor_account":
            card = inspect_receive(loads(values["card"]), ledger, fresh=True)
            payload = {"account": card["account"], "policy": card["policy"], "amount": amount}
        elif operation in {"rotate", "recover", "set_recovery"}:
            _object(values, {"vault"}, "replacement key fields")
            owner = ledger.state["accounts"].get(actor)
            if owner is None:
                raise ValueError("account is absent from the certified ledger")
            version = owner["policy"]["version"] + (operation != "set_recovery")
            payload = {"policy": self.vault.policy(values["vault"], version=version)}
        else:
            _object(values, set(), "wallet operation fields")
            payload = {}
        planned = prepare(ledger, operation, actor, payload)
        return {"request": canonical(planned["request"]).decode("ascii"), "review": _review(planned["review"])}

    def prepare_handoff(self, data):
        _object(data, {"account", "proposal"}, "local transfer handoff review")
        if type(data["proposal"]) is not str or len(data["proposal"]) > 2048:
            raise ValueError("choose a bounded transfer proposal file")
        planned = prepare_transfer_handoff(self.history.ledger(), loads(data["proposal"]), data["account"])
        return {"request": canonical(planned["request"]).decode("ascii"), "review": _review(planned["review"])}

    def _handoff_inbox(self):
        if self.proposal_inbox is None:
            raise ValueError("no local proposal inbox is configured")
        from sovereign_compute.handoff import Inbox

        return Inbox(self.proposal_inbox)

    def list_handoffs(self, data):
        _object(data, {"account"}, "local proposal listing")
        ledger = self.history.ledger()
        with self._handoff_inbox() as inbox:
            return {"proposals": inbox.list_current(ledger, data["account"])}

    def review_handoff(self, data):
        _object(data, {"account", "id"}, "local inbox review")
        ledger = self.history.ledger()
        with self._handoff_inbox() as inbox:
            proposal = inbox.proposal(ledger, data["account"], data["id"])
        return self._review_compute(ledger, data["account"], proposal)

    def dismiss_handoff(self, data):
        _object(data, {"account", "id"}, "local proposal dismissal")
        ledger = self.history.ledger()
        with self._handoff_inbox() as inbox:
            inbox.dismiss(ledger, data["account"], data["id"])
        return {"dismissed": data["id"]}

    def prepare_compute(self, data):
        from sovereign_compute.native_sdk import wallet_document

        _object(data, {"account", "proposal"}, "local Compute proposal review")
        value = wallet_document(data["proposal"])
        return self._review_compute(self.history.ledger(), data["account"], value)

    def prepare_grant_revoke(self, data):
        from sovereign_compute.native_sdk import proposal

        _object(data, {"account", "grant"}, "agent grant revocation")
        ledger = self.history.ledger()
        account = _identifier(data["account"], "selected owner account")
        grant = _identifier(data["grant"], "agent grant ID")
        from sovereign_compute import economic_delegation
        if ledger.state["compute"]["grants"].get(grant, {}).get("type") == economic_delegation.PROFILE:
            value = economic_delegation.revoke(ledger, account, grant)
        else:
            value = proposal(ledger, account, "revoke", {"grant": grant})
        return self._review_compute(ledger, account, value)

    @staticmethod
    def _review_compute(ledger, account, value):
        from sovereign_compute import evm_review, native_jobs, omega_assets, omega_meter, open_collections, wide_economy
        from sovereign_compute.native_sdk import read_proposal, simulate

        payload = read_proposal(ledger, account, value)
        planned = prepare(ledger, "compute", account, payload, valid_for=1)
        preview = simulate(ledger, planned["review"]["transaction"])
        review = _review(planned["review"])
        review["compute_status"] = preview["execution"]["status"]
        if "evm_preview_time" in preview["input"]:
            review["evm_preview_time"] = preview["input"]["evm_preview_time"]
        if review["compute_status"] != "committed":
            raise ValueError("Compute simulation reverted at the verified height")
        review.update(omega_assets.review(ledger, payload))
        review.update(open_collections.signing_review(ledger, payload))
        review.update(evm_review.signing_review(ledger, payload))
        economic = wide_economy.review(ledger, payload)
        if economic is not None:
            review["compute"] = canonical(economic).decode("ascii")
        details = payload["input"]
        if payload["action"] in ("economic_act", "economic_revoke"):
            mandate = ledger.state["compute"]["grants"][details["grant"]]
            review.update(mandate_owner=mandate["owner"], grantee=mandate["agent"], grant_limit=str(mandate["limit"]),
                          grants_spent_before=str(mandate["spent"]), grant_expires=str(mandate["expires"]),
                          signed_scope=mandate["scope"], stage_limit=str(mandate["stage_limit"]))
        if "capital" in preview["input"]:
            review["capital"] = preview["input"]["capital"]
            successor = details["successor"]
            review.update(work_worker=successor["worker"], work_reviewer=successor["reviewer"],
                          work_arbiter=successor["arbiter"], work_spec=successor["spec"],
                          work_deadline=str(successor["expires"]))
        if payload["action"].startswith("job_") and "job" in details:
            action = payload["action"]
            job = ledger.state["compute"]["jobs"].get(details["job"])
            review.update(application_action=action, work_job=details["job"])
            terms = details if action == "job_commission" else job
            if terms:
                sponsor = account if action == "job_commission" else terms["sponsor"]
                review.update(work_sponsor=sponsor, work_worker=terms["worker"], work_reviewer=terms["reviewer"],
                              work_arbiter=terms["arbiter"], work_spec=terms["spec"], work_deadline=str(terms["expires"]))
                if action == "job_review":
                    review["work_approve"] = details["approve"]
                if action in ("job_settle", "job_refund", "job_cancel"):
                    payment = native_jobs.payable(job) if action == "job_settle" else 0
                    review.update(work_paid=str(payment), work_refund=str(job["escrow"] - payment))
        if payload["action"] == omega_meter.FUND:
            review.update(usage_cap=str(sum(step["amount"] for step in details["steps"])),
                          usage_rate=str(details["rate"]), usage_windows=str(len(details["steps"])))
        elif "job" in details:
            job = ledger.state["compute"]["jobs"].get(details["job"])
            if job and "meter" in job:
                meter = job["meter"]
                review.update(usage_job=details["job"], usage_cap=str(job["amount"]), usage_rate=str(meter["rate"]),
                              usage_count=str(meter["used"]), usage_end=str(meter["end"]))
                if payload["action"] == "job_settle":
                    amount = native_jobs.payable(job)
                    review.update(usage_pay=str(amount), usage_refund=str(job["escrow"] - amount))
                elif payload["action"] in ("job_cancel", "job_refund"):
                    review.update(usage_pay="0", usage_refund=str(job["escrow"]))
        if payload["action"] == "revoke":
            record = ledger.state["compute"]["grants"][payload["input"]["grant"]]
            review.update(grantee=record["agent"], grant_contract=str(record["contract"]),
                          grant_remaining=str(record["remaining"]), grant_expires=str(record["expires"]))
        return {"request": canonical(planned["request"]).decode("ascii"), "review": review}

    def jobs(self, data):
        from sovereign_compute import job_workspace

        _object(data, {"account", "after", "root"}, "certified Job page")
        return job_workspace.page(self.history.ledger(), data["account"], after=data["after"], root=data["root"])

    def job_proof(self, data):
        from sovereign_compute import job_workspace

        _object(data, {"account", "job", "root"}, "certified Job proof")
        item = job_workspace.proof(self.history.ledger(), data["account"], data["job"], data["root"])
        return {"document": canonical(item).decode("ascii")}

    def job_action(self, data):
        from sovereign_compute import job_workspace

        _object(data, {"account", "job", "root", "action", "decision"}, "certified Job intent")
        ledger = self.history.ledger()
        draft = job_workspace.prepare(ledger, data["account"], data["job"], data["action"], data["root"], data["decision"])
        return self._review_compute(ledger, data["account"], draft["proposal"])

    def job_commission(self, data):
        from sovereign_compute import job_workspace

        _object(data, {"account", "terms"}, "Job commission request")
        fields = {"job", "worker", "reviewer", "arbiter", "spec", "display_amount", "expires"}
        terms = _object(data["terms"], fields, "exact wallet commission terms")
        ledger = self.history.ledger()
        decimals = ledger.genesis.get("native_asset", {}).get("decimals", 0)
        contract = {key: terms[key] for key in fields - {"display_amount", "expires"}}
        contract["amount"] = parse_display_amount(terms["display_amount"], decimals)
        contract["expires"] = parse_amount(terms["expires"])
        draft = job_workspace.commission(ledger, data["account"], contract)
        return self._review_compute(ledger, data["account"], draft["proposal"])

    def omega_usage(self, data):
        from sovereign_compute import omega_arrangements, omega_meter

        _object(data, {"account", "action", "job", "parameters"}, "metered wallet intent")
        account = _identifier(data["account"], "selected native principal")
        action = _identifier(data["action"], "usage action")
        ledger = self.history.ledger()
        if not omega_meter.enabled((ledger.compute_config() or {})):
            raise ValueError("the pinned chain did not enable agreement-bound usage")
        params = _object(data["parameters"], label="usage parameters")
        if action == "fund":
            _object(params, {"document"}, "schedule file")
            raw = params["document"]
            if data["job"] or type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 32 * 1024:
                raise ValueError("choose one bounded service schedule file")
            document = _object(loads(raw), {"schedule", "asset"}, "funded usage schedule")
            if _object(document["schedule"], label="service schedule").get("sponsor") != account:
                raise ValueError("the selected wallet account must sponsor the service schedule")
            proposal = omega_arrangements.fund_schedule(ledger, document["schedule"], document["asset"])
        else:
            job = _identifier(data["job"], "metered Job ID")
            shape = {"operate": {"capability"}, "review": {"approve", "verdict"}, "dispute": {"challenge"}}
            _object(params, shape.get(action, set()), "exact usage action parameters")
            if action == "inspect":
                receipt = omega_arrangements.usage_receipt(ledger, job)
                state = receipt["job"]
                return {"identity": job, "status": state["status"], "sponsor": state["sponsor"], "worker": state["worker"],
                        "cap": str(state["amount"]), "escrow": str(state["escrow"]),
                        "paid": str(receipt["reviewed_test_units"]), "refunded": str(receipt["refunded_test_units"]),
                        "proof": canonical({"root": receipt["root"], "proof": receipt["proof"], "job": job}).decode("ascii")}
            capability = parse_amount(params["capability"]) if action == "operate" else None
            proposal = omega_arrangements.prepare_usage(ledger, account, action, job, capability=capability, decision=params)
        return self._review_compute(ledger, account, proposal["proposal"])

    def omega_asset(self, data):
        from sovereign_compute import omega_assets

        fields = {"account", "action", "contract", "parameters"}
        if type(data) is dict and data.get("action") != "inspect" and "fee_sponsor" in data:
            fields.add("fee_sponsor")
            _identifier(data["fee_sponsor"], "fee sponsor")
        _object(data, fields, "Ω Asset wallet intent")
        action = _identifier(data["action"], "Ω Asset action")
        contract = parse_amount(data["contract"])
        account = _identifier(data["account"], "account")
        parameters = dict(_object(data["parameters"], label="Ω Asset parameters"))
        ledger = self.history.ledger()
        if action in ("register", "inspect"):
            _object(parameters, {"description"}, "Ω Asset description file")
            value = parameters["description"]
            if type(value) is not str or len(value.encode("utf-8")) > omega_assets.METADATA_BYTES:
                raise ValueError("select one bounded Ω Asset description file")
            parameters = {"description": loads(value)}
        if action == "inspect":
            doc = parameters["description"]
            view = omega_assets.inspect(ledger, contract, doc, account=account)
            principal = view["principal"]
            if principal["offer"]:
                principal["offer_terms"] = str(principal["offer_terms"])
                principal["offer"]["expires"] = str(principal["offer"]["expires"])
            principal["licence"]["expires"] = str(principal["licence"]["expires"])
            principal["operation_sequence"] = str(principal["operation_sequence"])
            ids = {data["compute_id"]: name for name, data in ledger.state["accounts"].items()}
            if principal.get("paid_quote"):
                quote = principal["paid_quote"]
                view["quote_seller"] = ids[quote["seller"]]
                view["quote_rights"] = omega_assets.decode_terms(quote["terms"])
                view["quote_rights"]["expires"] = str(view["quote_rights"]["expires"])
                principal["paid_quote"] = {key: str(value) for key, value in quote.items()}
            view.update(owner=ids[view["owner_id"]], issuer=ids[view["issuer_id"]], height=str(view["height"]))
            return {"asset": view, "proof": canonical(omega_assets.prove(ledger, contract, doc)).decode("ascii")}
        for field in ("until", "exact_terms", "capability", "price", "deadline", "payment_contract", "payment_lot"):
            if field in parameters:
                parameters[field] = parse_amount(parameters[field])
        if action == "buy-licence":
            parameters["quote"] = {key: parse_amount(value) for key, value in
                                   _object(parameters.get("quote"), label="exact reviewed licence quote").items()}
        prepared = omega_assets.prepare(ledger, account, action, contract, parameters, fee_sponsor=data.get("fee_sponsor"))
        return self._review_compute(ledger, account, prepared["proposal"])

    def prepare_asset(self, data):
        from sovereign_compute import assets

        _object(data, {"account", "action", "contract", "asset", "other", "amount"}, "wallet asset intent")
        ledger = self.history.ledger()
        action = _identifier(data["action"], "wallet asset action")
        contract = parse_amount(data["contract"])
        if action == "deploy":
            if any(data[key] != "" for key in ("asset", "other", "amount")):
                raise ValueError("clear other fields before installing a collection")
            value = assets.prepare(ledger, data["account"], action, contract)
        else:
            asset = parse_amount(data["asset"])
            amount = parse_amount(data["amount"])
            other = parse_amount(data["other"]) if action == "define" else recipient(data["other"], ledger.chain_id)
            value = assets.prepare(ledger, data["account"], action, contract, asset=asset, other=other, amount=amount)
        planned = prepare(ledger, "compute", data["account"], value["payload"], valid_for=1)
        review = _review(planned["review"])
        review.update(asset_action="asset_" + action, asset_contract=str(contract))
        if action != "deploy":
            review.update(asset_identity=str(asset), asset_quantity=str(amount),
                          asset_recipient=str(other) if action != "define" else None,
                          asset_kind=assets.KINDS[other] if action == "define" else None)
        return {"request": canonical(planned["request"]).decode("ascii"), "review": review}

    def inspect_asset(self, data):
        from sovereign_compute import assets

        _object(data, {"account", "contract", "asset"}, "wallet asset lookup")
        return assets.inspect(self.history.ledger(), parse_amount(data["contract"]),
                              parse_amount(data["asset"]), data["account"])

    def inspect_compute(self, data):
        from sovereign_compute.native_sdk import inspect_application

        _object(data, {"section", "key"}, "application inspection")
        if data["section"] not in ("contracts", "jobs", "grants", "receipts", "evm", "wide_economy"):
            raise ValueError("choose a current authenticated application section")
        result = inspect_application(self.history.ledger(), data["section"], data["key"])
        return {"document": canonical(result).decode("ascii")}

    def inspect(self, data):
        _object(data, {"request"}, "wallet review")
        ledger = self.history.ledger()
        checked = custody.inspect_request(ledger, loads(data["request"]))
        review = _review(checked)
        if checked["transaction"]["kind"] == "compute":
            from sovereign_compute import evm_review, omega_assets, open_collections, wide_economy
            payload = checked["transaction"]["payload"]
            review.update(omega_assets.review(ledger, payload))
            review.update(open_collections.signing_review(ledger, payload))
            review.update(evm_review.signing_review(ledger, payload))
            economic = wide_economy.review(ledger, payload)
            if economic is not None:
                review["compute"] = canonical(economic).decode("ascii")
        return review

    @staticmethod
    def _agent_statement(data):
        document = _object(loads(data["mandate"]), label="agent mandate")
        if set(document) == {"authority", "statement", "budget"} and document["authority"] == "unsigned-only":
            document = _object(document["statement"], label="agent mandate")
        if document.get("owner") != data["account"]:
            raise ValueError("the mandate belongs to another wallet account")
        return document

    def review_agent(self, data):
        _object(data, {"account", "mandate"}, "wallet agent review")
        ledger = self.history.ledger()
        statement = self._agent_statement(data)
        return {**inspect_agent(ledger, statement), "statement": canonical(statement).decode("ascii")}

    def agent_drafts(self, data):
        _object(data, {"account"}, "wallet agent drafts")
        if self.agent_store is None:
            raise ValueError("the wallet has no selected agent journal")
        from sovereign_compute.agent import Journal

        ledger = self.history.ledger()
        with Journal(self.agent_store, ledger.chain_id) as journal:
            return {"drafts": [{"id": row["id"], "objective": row["statement"]["objective"]}
                               for row in journal.drafts(ledger, data["account"])]}

    def review_agent_draft(self, data):
        _object(data, {"account", "draft"}, "wallet draft review")
        if self.agent_store is None:
            raise ValueError("the wallet has no selected agent journal")
        from sovereign_compute.agent import Journal

        ledger = self.history.ledger()
        with Journal(self.agent_store, ledger.chain_id) as journal:
            statement = next((row["statement"] for row in journal.drafts(ledger, data["account"])
                              if row["id"] == data["draft"]), None)
        if statement is None:
            raise ValueError("select an active draft belonging to the wallet account")
        return {**inspect_agent(ledger, statement), "statement": canonical(statement).decode("ascii")}

    def review_agent_revocation(self, data):
        _object(data, {"mission", "account"}, "agent revocation review")
        if self.agent_store is None:
            raise ValueError("the wallet has no selected agent journal")
        from sovereign_compute.agent import Journal

        ledger = self.history.ledger()
        with Journal(self.agent_store, ledger.chain_id) as journal:
            mission = journal.status(ledger, data["mission"])
        if mission["owner"] != data["account"] or mission["revoked"]:
            raise ValueError("select an active mandate belonging to the wallet account")
        return agent_revocation_review(ledger, data["mission"], data["account"])

    def revoke_agent(self, data):
        _object(data, {"mission", "account", "approval", "vault", "password"}, "agent revocation authorization")
        if self.agent_store is None:
            raise ValueError("the wallet has no selected agent journal")
        from sovereign_compute.agent import Journal

        ledger = self.history.ledger()
        with Journal(self.agent_store, ledger.chain_id) as journal:
            mission = journal.status(ledger, data["mission"])
            if mission["owner"] != data["account"] or mission["revoked"]:
                raise ValueError("select an active mandate belonging to the wallet account")
            signatures = self.vault.revoke_agent(data["vault"], _password(data["password"]), ledger,
                                                 data["mission"], data["account"], data["approval"])
            journal.revoke(ledger, data["mission"], signatures)
        return {"mission": data["mission"], "revoked": True}

    def authorize_agent(self, data):
        _object(data, {"account", "mandate", "approval", "vault", "password"}, "wallet agent authorization")
        ledger = self.history.ledger()
        statement = self._agent_statement(data)
        packet = self.vault.authorize_agent(data["vault"], _password(data["password"]), ledger, statement, data["approval"])
        result = {"document": canonical(packet).decode("ascii"), "mission": None}
        if self.agent_store is not None:
            from sovereign_compute.agent import Journal

            with Journal(self.agent_store, ledger.chain_id) as journal:
                result["mission"] = journal.enroll(ledger, packet["statement"], packet["signatures"],
                                                   service_approvals=packet.get("service_approvals"))
        return result

    def sign(self, data):
        _object(data, {"request", "approval", "credentials"}, "wallet authorization")
        items = data["credentials"]
        if type(items) is not list or not 1 <= len(items) <= 2:
            raise ValueError("select one or two signing roles")
        ledger = self.history.ledger()
        request = loads(data["request"])
        fragments, roles = [], set()
        for entry in items:
            _object(entry, {"vault", "password", "purpose"}, "wallet signing credential")
            purpose = entry["purpose"]
            if purpose in roles:
                raise ValueError("each signing role may be supplied once")
            roles.add(purpose)
            fragments.extend(self.vault.prove(entry["vault"], _password(entry["password"]), ledger, request,
                                              data["approval"], purpose))
        return {"fragments": canonical(fragments).decode("ascii")}

    def sign_device(self, data):
        _object(data, {"request", "approval", "algorithm", "purpose"}, "device signing request")
        if self.device is None or not self.device_lock.acquire(blocking=False):
            raise ValueError("the selected custody device is unavailable")
        try:
            ledger = self.history.ledger()
            with self.device() as device:
                fragment = sign_with_device(ledger, loads(data["request"]), data["approval"],
                                            data["algorithm"], data["purpose"], device)
            return {"fragments": canonical([fragment]).decode("ascii")}
        finally:
            self.device_lock.release()

    def assemble(self, data):
        _object(data, {"request", "approval", "fragments"}, "wallet signature collection")
        batches = data["fragments"]
        if type(batches) is not list or not 1 <= len(batches) <= 4:
            raise ValueError("provide one to four bounded signing fragment bundles")
        fragments = []
        for bundle in batches:
            value = loads(bundle)
            if type(value) is not list:
                raise ValueError("invalid signing fragment bundle")
            fragments.extend(value)
        result = assemble(self.history.ledger(), loads(data["request"]), data["approval"], fragments)
        return {"id": result["id"], "envelope": canonical(result["envelope"]).decode("ascii")}

    def submit(self, data):
        _object(data, {"envelope"}, "wallet publication")
        if self.gateway is None:
            raise ValueError("set the wallet's authorized transaction gateway")
        envelope = loads(data["envelope"])
        ledger = self.history.ledger()
        self.local.require_clear(ledger.chain_id)
        identity = transaction_id(envelope)
        if identity in self.local.pending(ledger.chain_id) and self.history.receipt(identity) is not None:
            return {"id": identity, "delivery": "verified"}
        preview_at_head(ledger, [envelope])
        self.local.stage(ledger.chain_id, envelope)
        try:
            report = self.gateway.submit(envelope)
        except (ValueError, OSError):
            return {"id": identity, "delivery": "unknown"}
        return {"id": identity, "delivery": "reported", "gateway_report": report["state"]}

    def retry(self, data):
        _object(data, {"id"}, "retained transaction retry")
        ledger = self.history.ledger()
        self.local.require_clear(ledger.chain_id)
        envelope = self.local.pending(ledger.chain_id, data["id"])
        return self.submit({"envelope": canonical(envelope).decode("ascii")})

    def forget(self, data):
        _object(data, {"id"}, "local outbox removal")
        ledger = self.history.ledger()
        self.local.discard(ledger.chain_id, data["id"])
        return {"id": data["id"]}

    def verify(self, data):
        # An older local client may send the ID alone. New clients bind both
        # attempts to the same network, even if another window switches it.
        if type(data) is dict and "chain_id" in data:
            _object(data, {"id", "chain_id"}, "transaction receipt lookup")
            chain = self.network.describe()["chain_id"] if self.network else self.history.chain_id
            if not chain or data["chain_id"] != chain:
                raise ValueError("selected network changed; refresh the wallet")
        else:
            _object(data, {"id"}, "transaction receipt lookup")
            chain = self.network.describe()["chain_id"] if self.network else getattr(self.history, "chain_id", None)
        verified = self.history.receipt(data["id"])
        reported = None
        # During an interruption even an unconfirmed lookup hint stays local.
        if verified is None and self.gateway and chain and self.local.interrupted(chain) is None:
            try:
                reported = self.gateway.receipt(data["id"])["state"]
            except (KeyError, ValueError):
                pass
        return {"certificate": verified, "gateway_report": reported}


class WalletServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 8

    def __init__(self, application, port=0):
        self.wallet = application
        self.token = secrets.token_urlsafe(32)
        self.clients = BoundedSemaphore(8)
        self.operation = Lock()
        super().__init__(("127.0.0.1", port), WalletHandler)
        self.authority = "127.0.0.1:" + str(self.server_port)
        self.origin = "http://" + self.authority

    def process_request(self, request, address):
        if not self.clients.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.clients.release()
            raise

    def process_request_thread(self, request, address):
        try:
            request.settimeout(5)
            super().process_request_thread(request, address)
        finally:
            self.clients.release()


class WalletHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, code, content, kind):
        self.close_connection = True
        self.send_response(code)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(content))), ("Connection", "close"),
                            ("Content-Security-Policy", CSP), ("X-Content-Type-Options", "nosniff"),
                            ("Referrer-Policy", "no-referrer"), ("Cache-Control", "no-store"),
                            ("Cross-Origin-Resource-Policy", "same-origin"), ("X-Frame-Options", "DENY")):
            self.send_header(name, value)
        try:
            self.end_headers()
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError):
            # A closed browser cannot receive a response. The client can recover the certified result.
            return

    def _json(self, code, record):
        self._send(code, canonical(record), "application/json")

    def _trusted(self):
        return (self.headers.get_all("Host", []) == [self.server.authority]
                and self.headers.get_all("Origin", []) in ([], [self.server.origin])
                and self.headers.get_all("Sec-Fetch-Site", []) in ([], ["same-origin"], ["none"]))

    def do_GET(self):
        if not self._trusted():
            return self._json(403, {"error": "local wallet origin required"})
        asset = ASSETS.get(self.path)
        if asset is None:
            return self._json(404, {"error": "wallet route not found"})
        name, content_type = asset
        self._send(200, files("cryptogenesis").joinpath("wallet_web", name).read_bytes(), content_type)

    def do_POST(self):
        from sovereign_compute.isolated_vm import WorkerUnavailable

        header = self.headers.get_all("Authorization", [])
        if (not self._trusted() or len(header) != 1 or not header[0].isascii()
                or not compare_digest(header[0], "Bearer " + self.server.token)):
            return self._json(403, {"error": "local wallet session required"})
        route = self.server.wallet.routes.get(self.path[5:]) if self.path.startswith("/api/") else None
        if route is None:
            return self._json(404, {"error": "wallet route not found"})
        sizes = self.headers.get_all("Content-Length", [])
        if (self.headers.get_all("Content-Type", []) != ["application/json"]
                or self.headers.get_all("Transfer-Encoding", []) or len(sizes) != 1
                or not _DECIMAL_LENGTH.fullmatch(sizes[0]) or not 1 <= int(sizes[0]) <= MAX_BYTES):
            return self._json(400, {"error": "bounded JSON request required"})
        try:
            raw = self.rfile.read(int(sizes[0]))
            if len(raw) != int(sizes[0]):
                raise ValueError("incomplete wallet request")
            data = loads(raw)
            # A second local window can arrive during sync or vault work.
            # Keep admission bounded while allowing it to wait for the active operation.
            if not self.server.operation.acquire(timeout=8):
                return self._json(503, {"error": "wallet is processing another operation"})
            try:
                result = route(data)
            finally:
                self.server.operation.release()
            self._json(200, result)
        except WorkerUnavailable:
            return self._json(503, {"error": "isolated Compute is unavailable on this host"})
        except (ValueError, OSError, KeyError, TypeError) as error:
            self._json(400, {"error": str(error).encode("ascii", "replace").decode("ascii")[:256]})


def default_storage():
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "SovereignWallet"
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "SovereignWallet"
    share = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return share / "sovereign-wallet"


def desktop_instance(directory):
    return private_lock(directory / "instance.lock")


def open_wallet_window(url):
    match = _SESSION_URL.fullmatch(url)
    if match is None or int(match[1]) > 65535 or not webbrowser.open(url, new=1):
        raise ValueError("could not open the active local wallet window")


def main(argv=None, *, desktop=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path)
    parser.add_argument("--seals", type=Path)
    parser.add_argument("--trust-state", type=Path)
    parser.add_argument("--follower", type=Path)
    parser.add_argument("--witness-policy", type=Path)
    parser.add_argument("--witness-pin")
    parser.add_argument("--minimum-height", type=int, default=1)
    parser.add_argument("--chain-id")
    parser.add_argument("--vault", type=Path)
    parser.add_argument("--proposal-inbox", type=Path, help="private local folder for unsigned companion handoffs")
    parser.add_argument("--agent-store", type=Path, help="optional private journal for reviewed signed mandates")
    parser.add_argument("--ledger-hid-path", help="exact local Ledger HID path approved by the wallet operator")
    parser.add_argument("--data-dir", type=Path, default=default_storage())
    parser.add_argument("--launch", action="store_true", help="open the local wallet window in your browser")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--gateway")
    parser.add_argument("--valueless-loopback-gateway", action="store_true")
    args = parser.parse_args(argv)
    try:
        network, gateway = None, None
        if args.genesis is None:
            if any((args.chain_id, args.seals, args.trust_state, args.follower, args.witness_policy, args.witness_pin,
                    args.gateway, args.vault)):
                parser.error("choose either managed wallet storage or an explicit operator network")
            if os.name == "nt":
                private_directory(args.data_dir, "wallet data root must be private")
            network = WalletNetwork(args.data_dir / "network", allow_valueless_loopback=args.valueless_loopback_gateway)
            chain = CheckpointWalletHistory(network=network)
            vault = Vault(args.data_dir / "vault")
        else:
            if not (args.chain_id and args.vault):
                parser.error("explicit operator mode requires a chain commitment and vault directory")
            genesis = wallet.read_json(args.genesis)
            if args.follower:
                if args.seals or args.trust_state or not (args.witness_policy and args.witness_pin):
                    parser.error("checkpoint wallet requires its independent witness policy and pin")
                chain = CheckpointWalletHistory(genesis, args.chain_id, args.follower, wallet.read_json(args.witness_policy),
                                                args.witness_pin, args.minimum_height)
            else:
                if not (args.seals and args.trust_state):
                    parser.error("provide certified seals and protected witness trust or a checkpoint follower")
                chain = WalletHistory(genesis, args.seals, args.trust_state, args.chain_id)
            if args.gateway:
                gateway = Gateway(args.gateway, allow_loopback=args.valueless_loopback_gateway
                                  and "financial_authority" not in genesis)
            vault = Vault(args.vault, chain.ledger().crypto)
        device = None
        if args.ledger_hid_path:
            from functools import partial
            from .ledger_adapter import open_ledger

            device = partial(open_ledger, args.ledger_hid_path)
        desktop_release, updates = None, None
        if desktop is not None:
            resources, release = desktop
            desktop_release = release["sequence"]
            if release["policy_pin"] is not None:
                from .wallet_update import DesktopUpdates
                updates = DesktopUpdates(args.data_dir / "updates", wallet.read_json(resources / "update-policy.json"),
                                         release["policy_pin"], release["target"], desktop_release)
        application = WalletApplication(chain, vault, gateway, network=network, proposal_inbox=args.proposal_inbox,
                                        agent_store=args.agent_store, device=device, desktop_release=desktop_release,
                                        updates=updates)
        guard = desktop_instance(vault.root) if network is not None else nullcontext()
        marker = application.local.root / "launch-session.json"
        try:
            with guard, WalletServer(application, args.port) as server:
                url = server.origin + "/#" + server.token
                if network is not None:
                    wallet.write_json(marker, {"url": url}, replace=True)
                try:
                    if args.launch:
                        open_wallet_window(url)
                    else:
                        print(url, flush=True)
                    server.serve_forever()
                finally:
                    if network is not None:
                        marker.unlink(missing_ok=True)
        except WalletAlreadyOpen:
            if not (network is not None and args.launch):
                raise
            existing = _object(wallet._read_regular(marker, private=True), {"url"}, "active local wallet")
            open_wallet_window(existing["url"])
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
