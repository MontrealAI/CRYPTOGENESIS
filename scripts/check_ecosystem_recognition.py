"""Reconcile a protected proposed recognition schedule without creating a payment."""

from argparse import ArgumentParser
from hmac import compare_digest
from pathlib import Path
import sys
from time import time

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis import codec, sov_constitution, wallet
from cryptogenesis.ledger import _identifier, _integer, _object
from scripts.check_genesis_ownership import require_commitment


POLICY = "sovereign.ecosystem-recognition-review-policy.v1"
SCHEDULE = "sovereign.ecosystem-recognition-schedule.v1"
REQUEST = "sovereign.ecosystem-recognition-claim-review.v1"
RECEIPT = "sovereign.ecosystem-recognition-readback.v1"
COHORTS = {"historical-customer", "secondary-holder", "member", "contributor", "partner"}
ECOSYSTEM_OPENING_ATOMS = sov_constitution.OPENING_ATOMS * dict(sov_constitution.ALLOCATION_BPS)["ecosystem"] // 10_000


def verify_pin(document, schema, fields, expected):
    _object(document, fields | {"schema"}, schema)
    require_commitment(expected, "independently retained review commitment")
    if document["schema"] != schema or not compare_digest(codec.digest(schema, document), expected):
        raise ValueError("the recognition record differs from its independently retained commitment")


def verify(policy, schedule, *, policy_pin, schedule_pin, now, request=None):
    policy_fields = {"program", "chain", "mandate", "reserve_role", "eligibility_review", "assessment", "principal_cap_atoms",
                     "gross_cap_atoms", "partner_cap_atoms", "issued_at", "valid_until"}
    verify_pin(policy, POLICY, policy_fields, policy_pin)
    if policy["reserve_role"] != "ecosystem":
        raise ValueError("the recognition review requires its Ecosystem reserve mandate")
    for field in ("program", "chain", "mandate", "eligibility_review", "assessment"):
        require_commitment(policy[field], field)
    start = _integer(policy["issued_at"], 1, label="review issuance")
    expiry = _integer(policy["valid_until"], start + 1, label="review expiry")
    _integer(now, start, expiry - 1, "recognition review outside its validity window")
    gross_cap = _integer(policy["gross_cap_atoms"], 1, ECOSYSTEM_OPENING_ATOMS, "gross Ecosystem cap including fees")
    principal_cap = _integer(policy["principal_cap_atoms"], 1, gross_cap, "approved recognition principal")
    partner_cap = policy["partner_cap_atoms"]
    if partner_cap is not None:
        _integer(partner_cap, 1, principal_cap, "separate approved partner limit")

    verify_pin(schedule, SCHEDULE, {"program", "chain", "mandate", "policy", "issued_at", "valid_until", "claims"},
               schedule_pin)
    if (schedule["program"], schedule["chain"], schedule["mandate"], schedule["policy"]) != (
            policy["program"], policy["chain"], policy["mandate"], policy_pin):
        raise ValueError("schedule differs from the reviewed program, native chain or Ecosystem mandate")
    seen_at = _integer(schedule["issued_at"], start, now, "schedule observation time")
    _integer(schedule["valid_until"], max(seen_at, now) + 1, expiry, "schedule expired or outside its policy")
    claims = _object(schedule["claims"], label="complete protected beneficiary schedule")
    recognized = set()
    receipts = set()
    debit = principal = partners = paid = 0
    fields = {"beneficiary", "cohorts", "basis", "recipient", "receiver_control", "amount_atoms", "fee_atoms", "settlement"}
    for entitlement, row in claims.items():
        require_commitment(entitlement, "stable entitlement reference")
        _object(row, fields, "beneficiary award")
        require_commitment(row["beneficiary"], "canonical private beneficiary")
        require_commitment(row["receiver_control"], "authenticated recipient control")
        if row["beneficiary"] in recognized:
            raise ValueError("one beneficiary may have only one reviewed entitlement across all cohorts")
        recognized.add(row["beneficiary"])
        cohorts = _object(row["cohorts"], label="reviewed qualifying relationships")
        if not cohorts or not set(cohorts) <= COHORTS or type(row["basis"]) is not str or row["basis"] not in cohorts:
            raise ValueError("the award basis must identify a reviewed qualifying relationship")
        for evidence in cohorts.values():
            require_commitment(evidence, "qualifying historical relationship")
        _identifier(row["recipient"], "reviewed native recipient")
        amount = _integer(row["amount_atoms"], 1, principal_cap, "recognition award amount")
        debit += amount + _integer(row["fee_atoms"], label="associated reserve-paid fee")
        principal += amount
        if row["basis"] == "partner":
            if partner_cap is None:
                raise ValueError("partner awards require a separately approved limit")
            partners += amount
        if row["settlement"] is not None:
            require_commitment(row["settlement"], "retained certified settlement")
            if row["settlement"] in receipts:
                raise ValueError("one settlement cannot close two entitlements")
            receipts.add(row["settlement"])
            paid += amount
    if principal > principal_cap or debit > gross_cap or (partner_cap is not None and partners > partner_cap):
        raise ValueError("recognition schedule exceeds its reviewed principal, fee-inclusive or partner limit")

    result = {"schema": RECEIPT, "program": policy["program"], "schedule": schedule_pin, "entitlements": len(claims),
              "reserved_principal_atoms": principal, "gross_debit_atoms": debit, "reconciled_atoms": paid,
              "settlement_authorized": False}
    if request is not None:
        _object(request, {"schema", "schedule", "entitlement", "beneficiary", "recipient", "receiver_control"},
                "protected claim review request")
        require_commitment(request["entitlement"], "requested entitlement")
        row = claims.get(request["entitlement"])
        if (request["schema"] != REQUEST or request["schedule"] != schedule_pin or row is None
                or any(request[field] != row[field] for field in ("beneficiary", "recipient", "receiver_control"))):
            raise ValueError("claim differs from its reviewed schedule, beneficiary or approved receiving account")
        if row["settlement"] is not None:
            raise ValueError("claim already has a retained certified settlement")
        result.update(reviewed_entitlement=request["entitlement"], reviewed_amount_atoms=row["amount_atoms"])
    return result


def verify_continuity(policy, previous, schedule, *, policy_pin, previous_pin, schedule_pin, now, request=None):
    """Check a same-policy schedule extension without certifying settlement or changing rights."""
    result = verify(policy, schedule, policy_pin=policy_pin, schedule_pin=schedule_pin,
                    now=now, request=request)
    _object(previous, label="independently retained predecessor schedule")
    # Historical validity is checked at the predecessor's recorded issuance,
    # not treated as evidence that it is still current or was actually approved.
    verify(policy, previous, policy_pin=policy_pin, schedule_pin=previous_pin,
           now=previous.get("issued_at"))
    if previous["issued_at"] >= schedule["issued_at"]:
        raise ValueError("the successor schedule must follow its retained predecessor")
    claims = schedule["claims"]
    prior = previous["claims"]
    newly_reconciled = 0
    for entitlement, old in prior.items():
        new = claims.get(entitlement)
        if new is None:
            raise ValueError("the successor schedule omits a retained entitlement")
        if any(new[field] != old[field] for field in old if field != "settlement"):
            raise ValueError("the successor schedule changes a retained entitlement")
        if old["settlement"] is not None and new["settlement"] != old["settlement"]:
            raise ValueError("the successor schedule changes a retained settlement")
        if old["settlement"] is None and new["settlement"] is not None:
            newly_reconciled += 1
    result.update(previous_schedule=previous_pin, retained_entitlements=len(prior),
                  added_entitlements=len(claims) - len(prior),
                  newly_reconciled_entitlements=newly_reconciled,
                  continuity_scope="same-policy-schedule-extension",
                  certified_settlement_verified=False)
    return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    parser.add_argument("schedule", type=Path)
    parser.add_argument("--policy-pin", required=True)
    parser.add_argument("--schedule-pin", required=True)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--previous-schedule", type=Path)
    parser.add_argument("--previous-schedule-pin")
    args = parser.parse_args(argv)
    if (args.previous_schedule is None) != (args.previous_schedule_pin is None):
        parser.error("provide both the previous schedule and its independently retained commitment")
    try:
        policy, schedule = wallet.read_json(args.policy), wallet.read_json(args.schedule)
        options = {"policy_pin": args.policy_pin, "schedule_pin": args.schedule_pin, "now": int(time()),
                   "request": wallet.read_json(args.request) if args.request else None}
        if args.previous_schedule is not None:
            result = verify_continuity(policy, wallet.read_json(args.previous_schedule), schedule,
                                       previous_pin=args.previous_schedule_pin, **options)
        else:
            result = verify(policy, schedule, **options)
    except (OSError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
        parser.exit(2, "Recognition review did not verify. Inspect the protected records locally.\n")
    print(codec.canonical(result).decode())


if __name__ == "__main__":
    main()
