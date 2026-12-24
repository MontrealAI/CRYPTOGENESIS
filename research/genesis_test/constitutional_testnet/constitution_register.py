"""Strict, read-only reference/coverage register for the final valueless TESTnet.

The register identifies every clause and assurance schedule of the unsigned
candidate. A listed historical fixture is a source for renewed qualification,
never a finding that the clause is implemented or that adoption occurred.
"""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
REFERENCE = "6d88912193eb95ca9deca0f038273f8e8ad5cf74"
STOCK = "f7cd5edd2b927041df41a9d539f809f12424e3ea"
PREFIX = "docs/constitution/v3.3.3/"
PDF = "Constitution-Omega-v3.3.3-THE-LAST-GENESIS.pdf"
PINS = {
    "01-Constitution.md": "e32f1393503108cca4198624c5553b074c24468b58b481ee36288c3ee9546d05",
    "02-Dynasty-Charter.md": "28aef255ee34602f088e04db85ffe1ea7907009b3fdd8dfa24cbdf600f68094f",
    "03-Adoption-and-Assurance.md": "879b3853298abe0f4ef10278a54cb7d173904c2a27cf03f37aeef6f19f473ff4",
    "04-Constitution-et-Charte-FR.md": "7fc6029c026e5816e695a06d82f987734682ae395ec8b4a276d7724a8e85d171",
    PDF: "160af8233e9215ce7c51c57c2efd01f94812634fe90ed59825ba72e03f4f405d",
}
# Each article has an explicit scope of evidence to renew on the intended
# separate TEST profile. Existing filenames are review leads, not PASS claims.
GROUPS = {
 "1": ("mixed", "Bind exact instruments and origin, distinguish adopted authority from proposal, preserve founding record; obtain independent lawful-scope review.", ["test_genesis_ceremony.py"]),
 "2": ("mixed", "Require exact role, network, generation, instrument, validity and effect; refuse incompatible or unapproved decisions and preserve unaffected activity.", ["test_founder_authority.py","test_opening_continuity.py"]),
 "3": ("mixed", "Preserve origin, supply, independent rights, finality and obligations across recovery and authorized forward correction; decline attempts to evade entrenchment.", ["test_sov_constitution.py","test_chartered_obligations.py","test_chartered_finality.py"]),
 "4": ("native-and-custody", "Certify exact five allocations and precision, no further issuance, distinct verified custody/payees, fee conservation and separately mandated grants.", ["test_sov_constitution.py","test_genesis_ceremony.py"]),
 "5": ("mixed", "Prove owner-only authorization, recovery and receipts; review disclosure, privacy, consent and separate external rights.", ["test_wallet_enrollment.py","test_wallet_final.py","test_chartered_wallet.py"]),
 "6": ("mixed", "Qualify funded Jobs, unique obligations, acceptance, cancellation/refund, interruption, escrow/transit and independent settlement/reconciliation; audit actual external evidence.", ["test_chartered_jobs.py","test_chartered_obligations.py","test_native_compute.py"]),
 "7": ("mixed", "Exercise authorized Founder decisions, veto persistence, suspension, fresh permits and independent payments; confirm lawful tenure and scope independently.", ["test_founder_authority.py","test_chartered_recovery.py"]),
 "8": ("mixed", "Distinguish roles, ownership and ratification; verify full roster, qualification, proof of possession and real administrative independence, not just different keys.", ["test_genesis_ceremony.py","test_founder_authority.py","test_native_deployment.py"]),
 "9": ("mixed", "Exercise full-roster thresholds, recusals, changes, original plans, narrowly limited quorum restoration, separate panels, notice, appeal, consent and simultaneous-loss coverage with real evidence.", ["test_chartered_panels.py","test_chartered_coverage.py","test_chartered_finality.py","test_opening_continuity.py"]),
 "10": ("mixed", "Provide confidential and public challenge intake, disinterested hearing/appeal, clocked protective holds and escalation, narrow remedies and continued safe ordinary activity.", ["test_chartered_hearings.py","test_event_cases.py"]),
 "11": ("external-and-accounting", "Reconcile independently verified legal title, personal/office/corporate estates, retained rights, contracts and obligations; no implied ownership or consent.", ["test_chartered_obligations.py","test_founder_authority.py"]),
 "12": ("mixed", "Exercise reserve purpose, zero excess issuance, fee-inclusive caps, priority, economic coverage and finite funded security support; verify lawful budgets and external cash evidence.", ["test_founder_authority.py","test_sov_constitution.py","test_genesis_funding_coverage.py"]),
 "13": ("mixed", "Require complete event-specific contingency book and indivisible accession, persistent coverage, scoped safe holds and unchanged independent ownership.", ["test_chartered_coverage.py","test_chartered_recovery.py","test_opening_continuity.py"]),
 "14": ("external-and-accounting", "Test successor reproducibility; verify annual/transition accounting, lawful resources, rights and measured net contribution, prudent preservation or contraction.", ["test_chartered_obligations.py"]),
 "15": ("mixed", "Require accountable delegated scope, independent baseline and regression evidence, revocation and safe stop; no self-approval or authority enlargement; protect nondelegable consent.", ["test_native_deployment.py","test_native_authority_recovery.py"]),
 "16": ("mixed", "Distinguish research from externally realized net value, bind criteria before work and enforce fresh authorized funding/settlement; audit gains, costs, rights and compensation.", ["test_frontier_capture.py","test_frontier_capture_productive.py","test_frontier_reserve_capture.py"]),
 "17": ("mixed", "Classify ordinary, compatible, consequential, constitutional and prohibited changes with stricter overlapping requirements; refuse circumvention and review uncertain classification.", ["test_founder_authority.py","test_chartered_procedure.py","test_opening_continuity.py"]),
 "18": ("mixed", "Exercise full predecessor approval, initial notice and stricter terms, distinct ratification/activation, competing proposals, exact effects, two real successive rule changes and a third proposal, interruption and keyless recovery.", ["test_opening_continuity.py","test_chartered_machine.py","test_chartered_procedure.py","test_chartered_span.py","test_certified_time_governance.py"]),
 "19": ("mixed", "Retain same certified history, balances, obligations and exclusive seats across changes; test interrupted/certified transitions, conflicting history refusal, durable recovery and documented safe-hold envelope.", ["test_chartered_finality.py","test_chartered_obligations.py","test_native_authority_recovery.py","test_native_observer_replay.py"]),
 "20": ("external-and-operational", "Publish safe evidence, exact installed artifacts, failures, observation conditions, independent acceptance, corrections and verified closeout without harming rights.", ["test_native_deployment.py","test_native_trust_watch.py"]),
 "21": ("separate-protected-authority", "Obtain exact instrument and language review and distinct authorized decisions; prove actual intended installation without financial activation. Preserve restart idempotence and never infer approval.", ["test_genesis_ceremony.py","test_sov_constitution.py","test_opening_continuity.py"]),
 "22": ("external-purpose", "Verify actual opening scope, independent feasibility/safety and lawful resource rights; do not treat distant goals, valuation or scientific ambition as a launch claim.", []),
 "D1": ("mixed", "Preserve original Founder identity, continuing lawful office and one active holder; require externally established eligibility and valid accession.", ["test_founder_authority.py","test_chartered_recovery.py"]),
 "D2": ("mixed", "Require complete initial and replacement books with exact consent, event terms, coverage and timely acceptance; bind successor's next book atomically.", ["test_chartered_coverage.py","test_chartered_recovery.py","test_opening_continuity.py"]),
 "D3": ("mixed", "Exercise separate retirement/death/incapacity events, priority, proof and atomic effect; reject disputed or insufficient event evidence.", ["test_event_cases.py","test_opening_continuity.py"]),
 "D4": ("mixed", "Exercise bounded temporary stewardship, listed payments, limits, expire-to-hold and independently approved restoration; prevent scope expansion.", ["test_founder_authority.py","test_chartered_recovery.py","test_opening_continuity.py"]),
 "D5": ("mixed", "Restore same-holder keys only under enrolled proof, retire old credentials, preserve obligations and renew consumed protection; no accession by lost key.", ["test_chartered_recovery.py","test_opening_continuity.py"]),
 "D6": ("mixed", "Exercise disjoint events and time windows, independent hearing/appeal, renewed proofs, protected pause and concurrent loss with no clock reset or backdating.", ["test_chartered_hearings.py","test_chartered_panels.py","test_event_cases.py","test_opening_continuity.py"]),
 "D7": ("external-and-accounting", "Reconcile true title, custody, separate estates, conflicts, claim priority and actual settlement; independent legal and economic review.", ["test_chartered_obligations.py","test_founder_authority.py"]),
 "D8": ("external-purpose", "Verify lawful inheritance and operating rights, measurements, complete costs and tested reinvestment/retirement; do not automate external judgment.", []),
 "D9": ("mixed", "Certify exact event, generation and predecessor, preserve obligations, recover and maintain coverage, stop unsafe powers on exhaustion without claiming substitute authority.", ["test_chartered_coverage.py","test_chartered_recovery.py","test_opening_continuity.py"]),
 "D10": ("separate-protected-authority", "Authenticate separate preparatory/adoption authority and predecessor amendments; preserve all prior texts, roles and evidence.", ["test_genesis_ceremony.py","test_opening_continuity.py"]),
}
CLAUSE = re.compile(r"^### (D?\d+\.\d+)\s+(.+)$", re.MULTILINE)
SCHEDULE = re.compile(r"^## (A\d+) · (.+)$", re.MULTILINE)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def extract(text, pattern, name):
    matches = list(pattern.finditer(text))
    result = []
    for i, entry in enumerate(matches):
        section = text[entry.end():matches[i+1].start() if i+1 < len(matches) else len(text)]
        if pattern is CLAUSE:
            section = re.split(r"^## ", section, maxsplit=1, flags=re.MULTILINE)[0]
        result.append({"id": entry[1], "title": entry[2].strip(),
                       "source": name, "section_sha256": digest(section.strip().encode("utf-8"))})
    return result


def build(repo):
    if git(repo, "rev-parse", REFERENCE + "^{commit}").decode().strip() != REFERENCE:
        raise ValueError("Reference commit mismatch")
    if git(repo, "rev-parse", STOCK + "^{commit}").decode().strip() != STOCK:
        raise ValueError("Native source mismatch")
    sources = {}
    for name, expected in PINS.items():
        value = git(repo, "show", REFERENCE + ":" + PREFIX + name)
        if digest(value) != expected:
            raise ValueError("Candidate source mismatch: " + name)
        sources[name] = value
    rows = []
    for name in ("01-Constitution.md", "02-Dynasty-Charter.md"):
        rows.extend(extract(sources[name].decode("utf-8"), CLAUSE, name))
    ids = [r["id"] for r in rows]
    if len(ids) != 158 or len(set(ids)) != 158 or sum(i.startswith("D") for i in ids) != 48:
        raise ValueError("Numbered clause coverage incomplete or duplicated")
    for r in rows:
        article = r["id"].split(".")[0]
        scope, required, tests = GROUPS[article]
        r.update(group=article, evidence_scope=scope, acceptance="OPEN",
                 note="Intended TEST profile not yet qualified")
        if r["id"] in ("4.1", "4.2", "9.2", "19.1", "19.3"):
            r.update(acceptance="PARTIAL_ISOLATED", note="Narrow #341 monetary or finality fixture; no complete clause acceptance")
    maps = {}
    for a, (scope, requirement, tests) in GROUPS.items():
        paths = ["tests/" + t for t in tests]
        for p in paths:
            git(repo, "cat-file", "-e", STOCK + ":" + p)
        maps[a] = {"evidence_scope": scope, "required_rehearsal_or_review": requirement,
                   "historical_stock_test_sources_not_current_pass": paths}
    schedules = extract(sources["03-Adoption-and-Assurance.md"].decode("utf-8"), SCHEDULE, "03-Adoption-and-Assurance.md")
    if [s["id"] for s in schedules] != ["A" + str(n) for n in range(1, 11)]:
        raise ValueError("Schedule coverage incomplete")
    for row in schedules:
        row["acceptance"] = "SUPPORTING_REFERENCE_NOT_AUTHORITY"
    return {"schema": "sovereign.constitutional-testnet.parity-register.v1",
            "candidate_status": "UNSIGNED_NO_OPERATIVE_EFFECT",
            "reference_revision": REFERENCE, "reference_sha256": PINS,
            "native_source_revision": STOCK, "scope": "final separate valueless TESTnet acceptance",
            "financial_activation": False, "public_opening": False,
            "clause_count": len(rows), "constitution_clause_count": 110, "dynasty_clause_count": 48,
            "schedule_count": len(schedules), "accepted_full_clauses": 0,
            "clauses": rows, "article_acceptance_groups": maps, "schedules": schedules}


def checked_equal(actual, expected):
    # JSON serialization avoids treating boolean True as integer 1.
    if json.dumps(actual, sort_keys=True, ensure_ascii=False) != json.dumps(expected, sort_keys=True, ensure_ascii=False):
        raise ValueError("Register differs from exact reference or reviewed coverage; no silent edits")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--pdf", type=Path, help="optional exact owner-supplied reference PDF")
    parser.add_argument("--emit", action="store_true", help="emit review register rather than check retained register")
    args = parser.parse_args()
    if args.pdf and digest(args.pdf.read_bytes()) != PINS[PDF]:
        raise ValueError("Supplied PDF differs from the exact candidate")
    generated = build(args.repo.resolve())
    if args.emit:
        print(json.dumps(generated, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        retained = json.loads((HERE / "constitution-parity-register.json").read_text(encoding="utf-8"))
        checked_equal(retained, generated)
        print(json.dumps({"reference_bytes_match": True, "supplied_pdf_match": bool(args.pdf),
            "clauses_mapped": 158, "constitution_clauses": 110, "dynasty_clauses": 48,
            "schedules_mapped": 10, "fully_accepted_clauses": 0, "scope": "reference/coverage only",
            "public_opening": False, "financial_activation": False}, sort_keys=True))


if __name__ == "__main__":
    main()
