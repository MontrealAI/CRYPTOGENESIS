"""Unsigned native Compute handoffs and certified receipt readback on pinned TEST."""

from hmac import compare_digest

from cryptogenesis import ledger, submission
from . import assets, native, native_sdk


def _require_test(chain, chain_pin):
    genesis = chain.genesis
    if (type(chain_pin) is not str or not compare_digest(chain.chain_id, chain_pin)
            or "financial_authority" in genesis
            or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
            or genesis.get("native_compute", {}).get("profile") != native.PROFILE):
        raise ledger.LedgerError("select the pinned valueless native Compute TEST chain")


def prepare_contract(chain, chain_pin, actor, action, inputs):
    """Prepare an unsigned deploy/call proposal for existing local wallet review."""
    _require_test(chain, chain_pin)
    if action not in ("deploy", "invoke"):
        raise ledger.LedgerError("choose a native contract deploy or call")
    return native_sdk.proposal(chain, actor, action, inputs)


def prepare_asset(chain, chain_pin, actor, action, collection, *, asset=None, other=None, amount=None):
    """Prepare an unsigned native reference-collection operation."""
    _require_test(chain, chain_pin)
    if action not in ("deploy", "define", "mint", "transfer"):
        raise ledger.LedgerError("choose an allowed TEST collection operation")
    if action == "define" and (type(other) is not int or other not in (1, 2)):
        raise ledger.LedgerError("choose a fungible lot or a unique asset")
    return assets.prepare(chain, actor, action, collection, asset=asset, other=other, amount=amount)


def read_certified_receipt(chain, chain_pin, signed_intent, trusted_root):
    """Verify a retained receipt at an externally authenticated certified state root.

    The caller is responsible for authenticating chain finality and supplying that
    verified state. A local preview, relay acknowledgement or untrusted root is not finality.
    """
    _require_test(chain, chain_pin)
    if chain.height < 1 or trusted_root != chain.state_commitment():
        raise ledger.LedgerError("select an independently verified certified TEST state root")
    intent = signed_intent["body"]
    cache = chain.state["compute"]["receipts"]
    txid = submission.transaction_id(signed_intent)
    if intent.get("kind") != "compute" or txid not in cache:
        raise ledger.LedgerError("no retained certified receipt at the selected root")
    proof = native_sdk.record_proof(chain, "receipts", txid)
    receipt = native_sdk.verify_record_proof(proof, trusted_root, "receipts", txid)
    if receipt["action"] != intent["payload"]["action"]:
        raise ledger.LedgerError("receipt does not match the requested native action")
    return {"chain_id": chain_pin, "state_root": trusted_root, "transaction_id": txid,
            "receipt": receipt, "proof": proof}
