"""Settle a complete batch of separately verifiable services under one fixed-price native Job."""

from hashlib import sha256
import re

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from . import ordinary_job_archive
from . import native, native_sdk, omega_assets

HASH = re.compile(r"[0-9a-f]{64}\Z")
PHASES = ("job_commission", "job_submit", "job_review", "job_accept", "job_settle")


def _hashes(values, *, unique):
    if type(values) is not list or not 1 <= len(values) <= 256 or any(
            type(key) is not str or not HASH.fullmatch(key) for key in values):
        raise LedgerError("service batch needs one to 256 ordered SHA-256 commitments")
    if unique and len(set(values)) != len(values):
        raise LedgerError("a service request cannot be billed twice within the batch")


def _right(chain, terms):
    if "financial_authority" in chain.genesis:
        raise LedgerError("this service qualification uses valueless units")
    asset = omega_assets.inspect(chain, terms["contract"], terms["asset"], account=terms["provider"])
    if (not asset["principal"]["can_operate"] or asset["qualification"] == "invalidated"
            or terms["capability"] not in asset["description"].get("capabilities", [])):
        raise LedgerError("provider needs a current operating right and the exact service capability")
    return asset["id"]


def _offer(chain, terms):
    fields = {"reference", "buyer", "provider", "reviewer", "arbiter", "expires", "unit_price",
                    "fee_budget", "contract", "asset", "capability", "requests"}
    if "max_fee_basis_points" in terms:
        fields.add("max_fee_basis_points")
    _object(terms, fields, "fixed-price service order")
    for key in ("reference", "buyer", "provider", "reviewer", "arbiter", "capability"):
        _identifier(terms[key], key)
    _hashes(terms["requests"], unique=True)
    _right(chain, terms)
    total = _integer(_integer(terms["unit_price"], 1) * len(terms["requests"]), 1, MAX_INT, "gross settlement")
    fee = sum(native.required_fee(chain.compute_config(), {"action": phase, "input": {}}) for phase in PHASES)
    if fee > _integer(terms["fee_budget"], label="network fee budget across all participants"):
        raise LedgerError("the full successful escrow path exceeds the agreed network fee budget")
    if "max_fee_basis_points" in terms and fee * 10_000 > total * _integer(terms["max_fee_basis_points"], label="maximum fee share"):
        raise LedgerError("the native network fee exceeds the chosen share of service consideration")
    # A buyer's purchase-order reference can be funded only once on this chain, including after a refund.
    reference = sha256(canonical([chain.chain_id, terms["buyer"], terms["reference"]])).hexdigest()
    spec = digest("sovereign-fixed-service-batch-v1", {"chain": chain.chain_id, "terms": terms})
    proposal = native_sdk.proposal(chain, terms["buyer"], "job_commission", {"job": reference, "spec": spec,
            "worker": terms["provider"], "reviewer": terms["reviewer"], "arbiter": terms["arbiter"],
            "amount": total, "expires": terms["expires"]})
    return {"job": reference, "spec": spec, "count": len(terms["requests"]), "total_units": str(total),
            "successful_path_fees_units": str(fee), "proposal": proposal}


def open_order(chain, terms):
    order = _offer(chain, terms)
    if ordinary_job_archive.lookup(chain.state["compute"], order["job"]) is not None:
        raise LedgerError("the buyer's purchase-order reference is already in use")
    native_sdk.simulate(chain, chain.transaction("compute", terms["buyer"], order["proposal"]["payload"]))
    return order


def delivery(chain, terms, observed):
    """Construct a receipt at the current licensed head before the worker signs its native evidence submission."""
    _right(chain, terms)
    _hashes(observed, unique=False)
    order = _offer(chain, terms)
    job = ordinary_job_archive.lookup(chain.state["compute"], order["job"])
    if (job is None or job["spec"] != order["spec"] or job["status"] != "open"
            or job["sponsor"] != terms["buyer"] or job["worker"] != terms["provider"]
            or job["amount"] != int(order["total_units"]) or len(observed) != order["count"]):
        raise LedgerError("delivery must match the complete independently funded order")
    receipt = {"schema": "sov.licensed-service-delivery.v1", "chain": chain.chain_id,
               "job": order["job"], "spec": order["spec"], "height": chain.height, "tip": chain.tip,
               "root": chain.state_commitment(), "outputs": observed}
    return receipt


def approval(licensed_head, terms, receipt, independently_observed):
    """Recompute the expected receipt against the independently pinned operating head and accepted outputs."""
    if receipt != delivery(licensed_head, terms, independently_observed):
        raise LedgerError("service outputs, operating rights or settlement terms failed independent comparison")
    evidence = digest("sov-licensed-batch-delivery-v1", receipt)
    return {"job": receipt["job"], "spec": receipt["spec"], "evidence": evidence,
            "verdict": digest("sov-licensed-batch-comparison-v1", {"evidence": evidence, "outputs": independently_observed})}
