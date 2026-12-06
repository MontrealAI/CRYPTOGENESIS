"""Prospective, consented, TEST-only migration from equal fees to funded service Jobs."""

from .codec import canonical, digest
from .ledger import LedgerError, _object


COMPONENT = "validator-compensation"
BASELINE = "equal-seat-fees-v1"
SUCCESSOR = "funded-validator-service-v1"
CONSENTS = "payee_consents"
JOB_PREFIX = "validator-service."
# Each consenting payee adds a full dual-PQ signature bundle to the governed intent.
MAX_ADMISSION_BYTES = 512 * 1024


def specification(implementation):
    rules = {
        BASELINE: ["genesis fee fraction", "equal enrolled seats", "rotating rounding", "no dedicated service Jobs"],
        SUCCESSOR: ["collector receives prospective fees", "prefunded native Job escrow", "payee consent at zero fee carry",
                    "existing obligations retain their recorded terms", "funded commissions require enrolled workers"],
    }
    return digest("sovereign-validator-compensation-v1", [implementation, rules[implementation]])


def dependencies():
    return digest("sovereign-validator-compensation-dependencies-v1", [
        "native fee conservation", "sustained dual-PQ rounds", "independent capability admission",
        "strict native Job review and escrow", "distinct payee authorization",
    ])


def validate_descriptor(descriptor, implementation):
    if (descriptor["implementation"] != implementation or descriptor["specification"] != specification(implementation)
            or descriptor["dependencies"] != dependencies()):
        raise LedgerError("economic descriptor differs from the compiled compensation rules")


def validate_genesis(genesis):
    from sovereign_compute.native import STRICT_PROFILE

    if (genesis.get("native_asset", {}).get("symbol") != "TEST" or "financial_authority" in genesis
            or "validator_economics" not in genesis or genesis.get("native_compute", {}).get("profile") != STRICT_PROFILE):
        raise LedgerError("compensation evolution requires enrolled strict Compute and valueless TEST fees")


def implementation(state):
    return state.get("evolution_registry", {}).get("active", {}).get(COMPONENT, {}).get("implementation")


def consent_message(chain_id, payload):
    intent = {key: value for key, value in payload.items() if key != CONSENTS}
    return b"CRYPTOGENESIS/validator-compensation-consent/v1\x00" + canonical([chain_id, intent])


def require_activation(state, payload):
    if state["fee_fraction"]:
        raise LedgerError("economic cutover requires a settled legacy fee fraction")
    _object(payload[CONSENTS], set(state["validator_payees"].values()), "consent of every existing validator payee")


def authorize_activation(ledger, state, payload):
    message = consent_message(ledger.chain_id, payload)
    for payee, signatures in payload[CONSENTS].items():
        ledger._authorize(state["accounts"][payee]["policy"], signatures, message, state["retired_families"])


def service_terms(state, sponsor, data):
    policy = state["evolution_registry"]["active"][COMPONENT]
    terms = {key: value for key, value in data.items() if key != "spec"}
    return digest("sovereign-validator-service-terms-v1", [policy, sponsor, terms])


def check_commission(state, sponsor, identity, data):
    active = implementation(state)
    if active is None or not identity.startswith(JOB_PREFIX):
        return
    if active != SUCCESSOR:
        raise LedgerError("validator service Jobs require the certified successor compensation policy")
    if data.get("worker") not in state["validator_payees"].values():
        raise LedgerError("validator service Jobs require an enrolled validator payee as worker")
    if data.get("spec") != service_terms(state, sponsor, data):
        raise LedgerError("validator service commitment differs from the funded terms")
