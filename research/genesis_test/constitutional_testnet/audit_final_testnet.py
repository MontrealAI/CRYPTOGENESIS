"""Read-only audit of the exact retained constitutional TEST fixture snapshot.

This is a deliberately non-authorizing evidence aggregator, not a signature
verifier, a live-network probe, a release signer, or an admission controller.
It never executes input code or changes the ledger.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

CANDIDATE = "17a2f3541cf662ba2479e67834bd1d70ee7a6f60"
NATIVE = "f7cd5edd2b927041df41a9d539f809f12424e3ea"
CONSTITUTION = "6d88912193eb95ca9deca0f038273f8e8ad5cf74"
ARCHIVE = "ae27198282303346de8bc21d186046f700063f1ed7df349403425d482e65855d"
SUPPLY = "1000000000000000000"
BPS = {"frontier-reserve": 5000, "network-security": 2000,
       "ecosystem": 1500, "treasury": 978, "founder": 522}
PINS = {
    "browser-fixture-receipt.json": "abea4ea9f661ea54a5033a2f03205774b1dfe467425d1d1876afaf0c61f0bead",
    "constitution-parity-register.json": "def740e24e9a6b931e27adee577171ef89b075af8cf63b48bf9889b5e370fe81",
    "ipfs-fixture-receipt.json": "a5684793f20c4d59f8c2e5f891caed7d8de6f71341106899abb5a0f0d8f4a5f3",
    "productive-fixture-receipt.json": "aec3d8e57c9f143fc96e6c60c0c36741346369c8b1db969c2a462ecd422aeeb4",
    "profile.json": "2dea8bd19479f04f380c997e64df2b5ac8588b97f26e3d10e5e130dc87bc353e",
    "qualification-receipt.json": "3bc2257c48937e3b8b568eda7fc0990276e3ccc75a26e657a88338b3f97a7482",
    "stack-fixture-receipt.json": "2947f3041f5af5583affc96bab02aae59c0a68aaa5fe2a63bb774ed0ab387e57",
    "stock-governance-fixture-receipt.json": "09fddd2089a1694734906df7bed3b6e42af03360a52ce84556e8ef0858f639aa",
}

# These requirements remain independently open even when every fixture passes.
# The audit has no mechanism to turn a report or a caller-provided claim into GO.
GATES = {
    "A01": ("CONSTITUTION", "exact authenticated instruments and independent clause-by-clause acceptance", []),
    "A02": ("TEST AUTHORITY", "reviewed native valueless constitutional authority; prove unchanged financial exclusion", ["A01"]),
    "A03": ("MONETARY ORIGIN", "distinct authorized TEST origin; exact signed opening allocation and no further issuance", ["A02"]),
    "A04": ("CUSTODY", "independent authorized roles, encrypted backup restoration, quorum turnover, no key export", ["A02"]),
    "A05": ("NODE ∞", "exact installed builds, independent hosts, cold discovery and IPFS proof recovery after origin withdrawal", ["A03","A04"]),
    "A06": ("WALLET ∞", "physical EN/FR cellular Safari and desktop create/recover/get/send/verify on intended network", ["A03","A05"]),
    "A07": ("INFINITE EVOLUTION", "two authorized procedure changes and third use; old receipts and outstanding obligations survive; genuine verifier succession", ["A02","A03","A04"]),
    "A08": ("FRONTIER Ω", "native productive obligations, independent acceptance and measured net value against alternatives; valueless TEST only", ["A02","A03"]),
    "A09": ("RELEASE AND OPERATIONS", "exact-source reproducibility, independent artifact authentication, authorized C$0 operation, scoped STOP/cleanup and measured uptime", ["A05","A06"]),
    "A10": ("FINAL TESTNET ACCEPTANCE", "independent integrated acceptance on one intended TEST history, including adverse recovery; separate Founder release decision", ["A01","A02","A03","A04","A05","A06","A07","A08","A09"]),
}

class AuditError(ValueError):
    pass

def require(condition: bool, label: str) -> None:
    if not condition:
        raise AuditError(label)

def same(obj: dict, key: str, value: object) -> None:
    actual = obj.get(key)
    require(type(actual) is type(value) and actual == value, f"unexpected {key}")

def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise AuditError("duplicate JSON member")
        obj[key] = value
    return obj

def _constant(value):
    raise AuditError("non-finite JSON number")

def read_pinned(directory: Path, name: str) -> dict:
    path = directory / name
    require(path.is_file() and not path.is_symlink(), f"missing or unsafe receipt: {name}")
    with path.open("rb") as fd:
        raw = fd.read(2_000_001)
    require(len(raw) <= 2_000_000, f"oversize receipt: {name}")
    require(hashlib.sha256(raw).hexdigest() == PINS[name], f"snapshot digest mismatch: {name}")
    data = json.loads(raw, object_pairs_hook=_unique, parse_constant=_constant)
    require(type(data) is dict, f"receipt is not an object: {name}")
    return data

def common(r):
    same(r, "source_revision", NATIVE)
    same(r, "financial_activation", False)
    same(r, "stock_archive_sha256", ARCHIVE)
    same(r, "native_finality", "3-of-4")

def check_receipts(r):
    p = r["profile.json"]
    for key, val in {
        "schema": "sovereign.constitutional-testnet.intent.v1",
        "source_revision": NATIVE, "native_asset": {"symbol":"TEST","decimals":9},
        "supply_whole_units":"1000000000","supply_atoms":SUPPLY,
        "post_opening_issuance_atoms":"0","allocation_basis_points":BPS,
        "validator_seats":4,"finality_quorum":3,
        "separate_from_community_test_00001":True,"financial_activation":False,
        "deployment_authorized":False,"status":"isolated-qualification-only",
    }.items(): same(p,key,val)
    require(sum(BPS.values()) == 10000, "allocation total")
    m = r["qualification-receipt.json"]
    common(m)
    for key, val in {
        "asset":"TEST","decimals":9,"supply_atoms":SUPPLY,
        "allocation_atoms":{k:str(int(SUPPLY)*v//10000) for k,v in BPS.items()},
        "cross_chain_transaction":"REFUSED","duplicate_transaction":"REFUSED",
        "keyless_replay":"PASS","native_supply_conservation":"PASS",
        "private_keys_exported":False,"public_launch":False,
        "test_founder_with_disposable_pin":"REFUSED",
        "test_founder_without_financial_authority":"REFUSED",
        "full_constitutional_test_profile":"HOLD: stock founder authority requires financial SOV denomination",
    }.items(): same(m,key,val)
    for file in ("stack-fixture-receipt.json","browser-fixture-receipt.json","ipfs-fixture-receipt.json"):
        x = r[file]; common(x)
        for key,val in {"constitutional_authority":"HOLD",
            "cross_network_handoff_payment_store_pin_proof_receipt":"12/12 REFUSED",
            "duplicate_payment":"2/2 REFUSED","keyless_cold_node_restore":"2/2 PASS",
            "native_test_payments":2,"operational_keys_exported":False,"public_launch":False,
            "receipt_verification":"2/2 PASS","public_network_or_browser":"NOT TESTED",
            "supply_atoms":{"community_comparison":"10000","constitutional_fixture":SUPPLY},
            "wallet_encrypted_restore":"2/2 PASS"}.items(): same(x,key,val)
    b = r["browser-fixture-receipt.json"]["browser_module_qualification"]
    for key,val in {"native_profiles":2,"witnessed_balance_checks":4,"verified_receipts":2,
        "invalid_or_cross_network_inputs_refused":18,"precise_asset_display":"2/2 PASS",
        "browser_ui":"NOT TESTED","financial_activation":False,"public_deployment":False}.items(): same(b,key,val)
    i = r["ipfs-fixture-receipt.json"]["ipfs_peer_qualification"]
    for key,val in {"cold_replica_restart":"PASS","exact_car_cid_rebuild":"PASS",
        "fresh_reader_after_origin_loss":"PASS","native_replays":2,
        "public_deployment":False,"public_ipfs_or_internet_availability":"NOT TESTED"}.items(): same(i,key,val)
    w = r["productive-fixture-receipt.json"]; common(w)
    for key,val in {"actual_meter_inputs":2,"conserved_supply_atoms":SUPPLY,"native_height":16,
        "constitutional_authority":"HOLD","independent_sql_comparisons":2,
        "negative_or_invalid_attempts_refused":6,"verified_native_job_settlements":2,
        "first_award_atoms":25,"successor_award_atoms":10,
        "successor_funded_from_prior_test_award":True,"independent_custodians":False,
        "external_revenue":0,"external_customers":0,"realized_profit":None,
        "public_deployment":False}.items(): same(w,key,val)
    g = r["stock-governance-fixture-receipt.json"]
    for key,val in {"source_revision":NATIVE,"passed":5,"financial_activation":False,
        "fully_accepted_clauses":0,"public_opening":False}.items(): same(g,key,val)
    require(len(g["tests"]) == len(set(g["tests"])) == 5, "stock governance test IDs")
    c = r["constitution-parity-register.json"]
    for key,val in {"native_source_revision":NATIVE,"reference_revision":CONSTITUTION,
        "constitution_clause_count":110,"dynasty_clause_count":48,"clause_count":158,
        "schedule_count":10,"accepted_full_clauses":0,"financial_activation":False,
        "public_opening":False}.items(): same(c,key,val)
    require(len(c["clauses"])==len({(x["source"],x["id"]) for x in c["clauses"]})==158, "unique clause IDs")
    require(all(x["acceptance"] in ("OPEN","PARTIAL_ISOLATED") for x in c["clauses"]), "clause accepted without evidence")
    require(len(c["schedules"])==len({x["id"] for x in c["schedules"]})==10, "unique schedule IDs")
    require(all(x["acceptance"]=="SUPPORTING_REFERENCE_NOT_AUTHORITY" for x in c["schedules"]), "schedule authority")
    return {"native_fixture": "PASS_RETAINED", "node_wallet_fixture": "PASS_RETAINED",
        "browser_module_fixture":"PASS_RETAINED","ipfs_private_fixture":"PASS_RETAINED",
        "productive_fixture":"PASS_RETAINED","stock_governance_fixture":"PASS_RETAINED",
        "clause_coverage":158,"fully_accepted_clauses":0,"assurance_schedules":10}

def audit(directory: Path) -> dict:
    r={name:read_pinned(directory,name) for name in PINS}
    evidence=check_receipts(r)
    return {
        "schema":"sovereign.constitutional-testnet.final-audit.v1",
        "snapshot_candidate":CANDIDATE,"native_source":NATIVE,
        "constitutional_reference":CONSTITUTION,"snapshot_integrity":"PASS",
        "fixture_evidence":evidence,
        "limitations":["Retained reference receipts checked, not re-executed by this audit.",
          "No native signing, live ledger probing, independent custody or external value verified.",
          "The hosted run is separate evidence; this offline audit cannot verify remote current status."],
        "release_gates":[{"id":k,"component":v[0],"required_evidence":v[1],
           "depends_on":v[2],"status":"OPEN"} for k,v in GATES.items()],
        "public_testnet":"HOLD","financial_deployment":"HOLD",
        "deployment_authorized":False,"financial_activation":False
    }

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts",type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument("--require-ready",action="store_true",
                        help="Return nonzero unless final independent acceptance exists (always HOLD for this snapshot).")
    args=parser.parse_args()
    try:
        result=audit(args.receipts)
    except (AuditError, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"snapshot_integrity":"FAIL","public_testnet":"HOLD",
            "deployment_authorized":False,"error":str(exc)},sort_keys=True))
        return 2
    print(json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False))
    return 3 if args.require_ready else 0

if __name__=="__main__":
    sys.exit(main())
