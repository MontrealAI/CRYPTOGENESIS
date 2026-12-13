"""Verify a sealed SOV genesis and its review inputs without a wallet or node."""

from argparse import ArgumentParser
from hmac import compare_digest
from pathlib import Path
import re

from cryptogenesis import codec, genesis_ceremony, ledger, pre_genesis_continuity, sdk, wallet
from cryptogenesis.peer_tls import read_topology
from qualification import repository_financial_admission
from qualification.founding_monetary_rehearsal import PROFILE, ROLES, VerifyOnlyCrypto, exact_allocations
from qualification.unified_rules import StandardNativeLedger


REVIEW = "sovereign.founding-genesis-review.v1"
REPOSITORY_REVIEW = "sovereign.founding-genesis-review.v2"
REVIEW_FIELDS = {"schema", "chain_id", "source", "topology_sha256", "proposal", "allocation_accounts"}


def verify(genesis, consents, proposal, review, expected_review, topology_path, *, test_genesis=None,
           repository_release=None):
    """Read back an independently pinned constitution, roster and sealed consents."""
    chain, receipt = review_candidate(genesis, proposal, review, expected_review, topology_path,
                                      test_genesis=test_genesis, repository_release=repository_release)
    genesis_ceremony.verify_native_consents(chain, consents)
    return receipt | {
        "scope": "Read-only verification of genesis, reviewed allocations, topology pins and sealed consents.",
    }


def review_candidate(genesis, proposal, review, expected_review, topology_path, *, test_genesis=None,
                     repository_release=None):
    """Check the public Genesis inputs before collecting its remaining role consents."""
    fields = REVIEW_FIELDS | ({"test_chain_id"} if test_genesis is not None else set())
    schema = REVIEW
    if repository_release is not None:
        repository_financial_admission.verify_release_scope(repository_release)
        fields = fields | {"repository_release"}
        schema = REPOSITORY_REVIEW
    ledger._object(review, fields, "founding review")
    review_id = codec.digest(schema, review)
    if (review["schema"] != schema or type(expected_review) is not str
            or not re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", expected_review)
            or not compare_digest(review_id, expected_review)):
        raise ValueError("founding review differs from the independently retained commitment")
    source = review["source"]
    if type(source) is not str or not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("founding review must identify an exact source commit")
    if repository_release is not None and (source != repository_release["source"]
                                           or review["repository_release"] != repository_release):
        raise ValueError("founding review differs from the independently retained immutable release")
    proposal_id = codec.digest(PROFILE, proposal)
    if review["proposal"] != proposal_id:
        raise ValueError("monetary proposal differs from the independently retained review")
    ceiling, allocations = exact_allocations(proposal)

    chain = StandardNativeLedger(genesis, VerifyOnlyCrypto())
    if "financial_authority" not in genesis:
        raise ValueError("candidate genesis must declare a separate financial authority")
    if genesis["native_asset"] != {"symbol": "SOV", "decimals": proposal["decimals"]}:
        raise ValueError("candidate genesis denomination differs from the SOV proposal")
    if chain.chain_id != review["chain_id"]:
        raise ValueError("candidate genesis differs from the independently retained chain")

    if test_genesis is not None:
        test_chain = StandardNativeLedger(test_genesis, VerifyOnlyCrypto())
        if test_genesis.get("native_asset", {}).get("symbol") != "TEST" or "financial_authority" in test_genesis:
            raise ValueError("the comparison genesis must declare a valueless TEST native asset")
        if test_chain.chain_id == chain.chain_id or test_chain.chain_id != review["test_chain_id"]:
            raise ValueError("TEST genesis differs from the separately retained chain")

    state = chain.state
    accounts = state["accounts"]
    beneficiaries = ledger._object(review["allocation_accounts"], ROLES, "founding allocation accounts")
    names = {ledger._identifier(account, "allocation account") for account in beneficiaries.values()}
    if (len(names) != len(allocations) or not names <= accounts.keys()
            or names != {account for account, record in accounts.items() if record["balance"] > 0}
            or any(accounts[account]["balance"] != allocations[role] for role, account in beneficiaries.items())
            or sdk.native_supply(chain)["total"] != str(ceiling)):
        raise ValueError("opening balances differ from the exact reviewed allocations")

    topology = read_topology(topology_path, review["topology_sha256"], chain.chain_id)
    if (len(topology.endpoints) != 4 or topology.endpoints.keys() != state["validators"].keys()
            or not topology.observer_pins):
        raise ValueError("founding topology must name the four validators and an observer leaf")
    receipt = {
        "schema": "sovereign.founding-genesis-readback.v1",
        "scope": "Read-only verification of proposed genesis, reviewed allocations and topology pins.",
        "reviewed_source": source,
        "review": review_id,
        "proposal": proposal_id,
        "chain_id": chain.chain_id,
        "genesis_state": chain.state_commitment(),
        "financial_authority": genesis["financial_authority"],
        "topology_sha256": review["topology_sha256"],
        "validators": len(topology.endpoints),
        "observer_leaves": len(topology.observer_pins),
        "opening_supply_atoms": str(ceiling),
        "allocations_atoms": {role: str(amount) for role, amount in allocations.items()},
        "activation_checked": False,
    }
    if "founder_authority" in genesis:
        authority = genesis["founder_authority"]
        if authority["allocation_accounts"] != beneficiaries:
            raise ValueError("reviewed allocations differ from the native Founder Authority")
        receipt["founder_authority"] = {
            "identity": authority["identity"], "policy_commitment": codec.digest("founder-signing-policy", authority["policy"]),
            "profile": authority["schema"], "allocation_accounts": authority["allocation_accounts"],
        }
        if pre_genesis_continuity.CHARTER in authority:
            receipt["founder_authority"][pre_genesis_continuity.CHARTER] = authority[pre_genesis_continuity.CHARTER]
        if "continuity_book" in authority:
            receipt["founder_authority"]["designation"] = codec.digest(
                "sovereign.initial-continuity-book.v1", authority["continuity_book"])
        mandates = state["founder_authority"].get("reserve_mandates")
        if mandates is not None:
            receipt["reserve_mandates"] = {
                mandate["role"]: {key: mandate[key] for key in ("account", "id", "terms")}
                for mandate in mandates.values()
            }
    if test_genesis is not None:
        receipt["test_chain_id"] = test_chain.chain_id
    if repository_release is not None:
        receipt.update(schema="sovereign.founding-genesis-readback.v2", repository_release=repository_release)
    return chain, receipt


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("genesis", "consents", "proposal", "review", "topology"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--expected-review", required=True, help="review digest retained independently of these files")
    parser.add_argument("--test-genesis", type=Path, help="valueless genesis named by the pinned review's test_chain_id")
    parser.add_argument("--repository-release", type=Path, help="independently retained immutable successor release scope")
    args = parser.parse_args(argv)
    try:
        test_genesis = wallet.read_json(args.test_genesis) if args.test_genesis is not None else None
        if args.test_genesis is not None and type(test_genesis) is not dict:
            raise ValueError("TEST genesis must be an object")
        repository_release = wallet.read_json(args.repository_release) if args.repository_release is not None else None
        if args.repository_release is not None and repository_release is None:
            raise ValueError("the independently retained repository release must be an object")
        result = verify(wallet.read_json(args.genesis), wallet.read_json(args.consents), wallet.read_json(args.proposal),
                        wallet.read_json(args.review), args.expected_review, args.topology, test_genesis=test_genesis,
                        repository_release=repository_release)
    except (OSError, TypeError, ValueError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(codec.canonical(result).decode())


if __name__ == "__main__":
    main()
