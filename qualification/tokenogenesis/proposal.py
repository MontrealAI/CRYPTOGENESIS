"""Prepare an abstaining development proposal with exact high-scale fixtures."""

from cryptogenesis.codec import digest

from .model import SEATS, SOURCE
from .study import qualification, settlement_fixture


NATIVE_TRANSFER_FEE = 2
NATIVE_FEE_RESERVATION = (len(SEATS) + 4) * NATIVE_TRANSFER_FEE


def proposal(frozen):
    evidence = qualification(frozen)
    case, family, _, receipt = settlement_fixture(frozen)
    nominal = receipt["disposition"]["committed_credits"]
    maximum = nominal + NATIVE_FEE_RESERVATION
    manifest = {
        "schema": "sovereign.tokenogenesis.research-proposal.v1", "version": 1,
        "scope": "four-role valueless availability research", "previous_source": SOURCE,
        "reference_policy": "existing enrolled-seat fee distribution",
        "proposal": family, "funding_envelope": case.budget, "fully_costed_reservation": maximum,
        "funding_gap": max(0, maximum - case.budget), "final_verdict": "ABSTAIN",
        "simulation_digest": digest("tokenogenesis-qualification-v1", evidence),
        "financial_authority": False, "policy_change_authorized": False, "activation_checkpoint": None,
        "frozen_rights": ["native supply", "existing balances and obligations", "custody and approval", "certified history"],
        "evidence_still_required": ["observable attributable service evidence", "observed expense and buyer funding",
            "independent adjudication and qualified recovery", "authorized prospective transition"],
        "containment": "keep the issued policy and retain the refusal for successor design",
        "candidate_constitution": {"whole_sov": "1000000000", "decimals": 9, "atomic_supply": "1000000000000000000",
                                   "post_genesis_issuance": "0", "adopted": False},
        "illustrative_value_scenarios": [{"multiplier": multiple, "capitalized_agi_value_usd": str(multiple * 15 * 10**15),
                                          "annual_economic_output_usd": str(multiple * 128 * 10**18)}
                                         for multiple in (1, 10, 100, 1000)],
        "aggregate_capacity_scenarios": [{"synthetic_population": str(population),
            "stipulated_contracts_per_period": str(population // 1000),
            "aggregate_maximum_research_credits": str((population // 1000) * maximum)}
            for population in (10**3, 10**6, 10**9, 10**12, 10**14)],
        "aggregate_assumption": "one equivalent funded fixture per thousand participants per period; arithmetic load only",
    }
    return {"proposal_id": digest("tokenogenesis-research-proposal-v1", manifest), **manifest}
