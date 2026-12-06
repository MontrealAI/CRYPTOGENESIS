"""Check claims about active, qualified discovery methods by their exact dependency pins."""

from pathlib import Path
import sqlite3

from cryptogenesis.codec import MAX_INT, digest
from sovereign_compute.isolated_vm import WorkerUnavailable

from ..discovery_transcendence import contract
from ..discovery_transcendence.registry import Registry
from ..tokenogenesis.native_demo import KeylessCrypto
from .engine import ContractError, fields, mission_id, receipt


METHOD = "registered-discovery-query-v1"
KIND = "registered-discovery-query"
DEPENDENCIES = ("policy", "checkpoint", "engine", "qualification", "input")


def evaluate_registered(mission, journal, trust, query):
    identity = mission_id(mission)
    claim = mission["claim"]
    fields(claim, {"kind", *DEPENDENCIES, "result"})
    if claim["kind"] != KIND:
        raise ContractError("use a registered discovery query contract")
    for name in DEPENDENCIES:
        contract.commitment(claim[name])
    contract.number(claim["result"], 0, MAX_INT, "expected discovery result")
    fields(trust, {"policy", "head"})
    fields(query, {"engine", "words", "args", "children"})

    def result(status, reason, observed=None):
        return receipt(identity, METHOD, status, reason, observed, observed)

    if (claim["checkpoint"] != trust["head"] or claim["engine"] != query["engine"]
            or claim["input"] != digest("discovery-query-v1", query)):
        return result("FAIL", "DISCOVERY_DEPENDENCY_MISMATCH")
    try:
        journal = Path(journal)
        journal.stat()
        crypto = KeylessCrypto()
        if contract.policy_pin(trust["policy"], crypto) != claim["policy"]:
            return result("FAIL", "DISCOVERY_DEPENDENCY_MISMATCH")
        with Registry(journal, trust["policy"], readonly=True, trusted_head=trust["head"], crypto=crypto) as registry:
            selected = registry.describe(claim["engine"])
            if selected["status"] != "active" or selected["qualification"] != claim["qualification"]:
                return result("FAIL", "DISCOVERY_DEPENDENCY_MISMATCH")
            executed = registry.execute(query)
            observed = {key: executed[key] for key in (*DEPENDENCIES[1:], "result")}
            observed.update(policy=registry.policy, execution_receipt=executed["pin"])
    except WorkerUnavailable:
        return result("ABSTAIN", "DISCOVERY_RUNTIME_UNAVAILABLE")
    except OSError:
        return result("ABSTAIN", "DISCOVERY_EVIDENCE_UNAVAILABLE")
    except (ValueError, sqlite3.DatabaseError):
        return result("FAIL", "DISCOVERY_TRANSCRIPT_REJECTED")
    if any(claim[key] != observed[key] for key in DEPENDENCIES):
        return result("FAIL", "DISCOVERY_DEPENDENCY_MISMATCH", observed)
    if observed["result"] != claim["result"]:
        return result("FAIL", "DISCOVERY_RESULT_MISMATCH", observed)
    return result("PASS", "DISCOVERY_QUERY_VERIFIED", observed)
