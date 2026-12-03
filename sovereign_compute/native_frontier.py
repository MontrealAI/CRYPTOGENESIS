"""Turn scoped FRONTIER and AGI Jobs evidence into reviewable native proposals."""

from copy import deepcopy

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _object
from qualification.verification_lab.jobs import replay as verify_job_docket

from . import ordinary_job_archive
from .frontier import accept_opportunity
from .native_sdk import proposal, record_proof, verify_record_proof


def prepare_job(ledger, registry, registry_pin, envelope, artifact, *,
                now, sponsor, worker, reviewer, arbiter, job, amount, expires, docket_pins):
    brief = accept_opportunity(ledger, registry, registry_pin, envelope, artifact, at_unix=now)
    _object(docket_pins, {"anchor_sha", "policy_sha", "job_sha"}, "frozen docket pins")
    terms = {"schema": "sovereign.frontier-native-job-terms.v1", "opportunity": brief["commitment"],
             "source": brief["source"], "acceptance": brief["acceptance"],
             "objective": brief["objective"], "job": job, "docket": deepcopy(docket_pins)}
    spec = digest("sovereign-frontier-native-job-v1", terms)
    inputs = {"job": job, "spec": spec, "worker": worker, "reviewer": reviewer, "arbiter": arbiter,
              "amount": amount, "expires": expires}
    return {"terms": terms, "proposal": proposal(ledger, sponsor, "job_commission", inputs)}


def verify_docket(ledger, job, terms, docket, trust):
    """Require pinned verification material. The result has evidence authority only."""
    _object(trust, {"anchor_sha", "policy_sha", "job_sha"}, "verification docket pins")
    proof = record_proof(ledger, "jobs", job)
    record = verify_record_proof(proof, ledger.state_commitment(), "jobs", job)
    if (terms["job"] != job or terms["docket"] != trust
            or digest("sovereign-frontier-native-job-v1", terms) != record["spec"]):
        raise LedgerError("verification terms differ from the certified Job specification")
    observed = verify_job_docket(docket, **trust)
    if observed["authority"] != "none" or observed["cap_base_units"] != "0":
        raise LedgerError("the verification docket exceeds the valueless evidence scope")
    return {"job": job, "spec": record["spec"],
            "commitment": digest("sovereign-agi-job-evidence-v1", {"terms": terms, "result": observed}),
            "scope": "local-docket-replayed", "authority": "evidence-only", "verification": observed}


def prepare_submission(ledger, job, terms, docket, trust):
    checked = verify_docket(ledger, job, terms, docket, trust)
    worker = ordinary_job_archive.lookup(ledger.state["compute"], job)["worker"]
    unsigned = proposal(ledger, worker, "job_submit", {"job": job, "spec": checked["spec"],
                                                      "evidence": checked["commitment"]})
    return {"evidence": checked, "proposal": unsigned}


def retain(ledger, job, terms, docket, trust):
    evidence = verify_docket(ledger, job, terms, docket, trust)
    proof = record_proof(ledger, "jobs", job)
    state_root = ledger.state_commitment()
    record = verify_record_proof(proof, state_root, "jobs", job)
    if (record["status"] != "settled" or record["evidence"] != evidence["commitment"]
            or evidence["job"] != job or record["spec"] != evidence["spec"]):
        raise LedgerError("the verified evidence is not linked to this certified native settlement")
    node = {"schema": "sovereign.capability-reference.v1", "job": job, "evidence": record["evidence"],
            "acceptance": record["verdict"], "chain_id": ledger.chain_id, "tip": ledger.tip,
            "state_root": state_root, "scope": evidence["scope"], "authority": "evidence-only"}
    return {"node": node, "id": digest("sovereign-capability-reference-v1", node), "proof": proof}
