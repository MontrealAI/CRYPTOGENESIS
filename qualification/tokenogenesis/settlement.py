"""Replay funded research contracts for synthetic service attestations."""

import re

from cryptogenesis.codec import canonical, digest

from .model import FAMILIES, SEATS, exact_fields, identifier, market_offers


def settle(case, family, events):
    """Book transfers from a fictional payer. No signing or native-ledger interface."""
    if family not in FAMILIES[1:]:
        raise ValueError("settlement requires a proof or service contract")
    if len({case.payer, case.checker, case.reviewer, *case.controllers}) != len(SEATS) + 3:
        raise ValueError("contract requires distinct enrolled role controllers in the fixture")
    offers = market_offers(case, family)
    if offers is None:
        raise ValueError("an uninformative quoted checker cannot open this contract")
    operating_cost = case.conventional_cost if family == "conventional_service" else case.proof_cost
    reservation = sum(offer.retainer + offer.bonus for offer in offers) + operating_cost + len(SEATS) * case.review_cost
    if reservation > case.budget:
        raise ValueError("the simulation payer cannot reserve the maximum liability")

    decisions, processed, evidence = {}, {}, set()
    reviews = retries = 0
    for event in events:
        exact_fields(event, "id seat stage actor evidence decision", "settlement event")
        event_id = identifier(event["id"], "event identifier")
        mapped = canonical(event)
        if event_id in processed:
            if processed[event_id] != mapped:
                raise ValueError("conflicting retry of a settlement event")
            retries += 1
            continue
        seat, result, anchor = event["seat"], event["decision"], event["evidence"]
        if seat not in SEATS or not isinstance(anchor, str) or not re.fullmatch(r"[0-9a-f]{64}", anchor):
            raise ValueError("unbound evidence or unknown seat")
        if anchor in evidence:
            raise ValueError("an evidence item can settle only one event")
        if event["stage"] == "initial":
            if event["actor"] != case.checker or seat in decisions or result not in ("accept", "reject", "disputed"):
                raise ValueError("invalid initial decision")
        elif event["stage"] == "appeal":
            if event["actor"] != case.reviewer or decisions.get(seat) != "disputed" or result not in ("accept", "reject"):
                raise ValueError("invalid appeal decision")
            reviews += 1
        else:
            raise ValueError("unknown settlement stage")
        decisions[seat] = result
        evidence.add(anchor)
        processed[event_id] = mapped
    if any(decisions.get(seat) not in ("accept", "reject") for seat in SEATS):
        raise ValueError("all service outcomes must be resolved before settlement")
    earned = {offer.seat: offer.retainer + (offer.bonus if decisions[offer.seat] == "accept" else 0)
              for offer in offers}
    costs = {"checker": operating_cost, "reviewer": reviews * case.review_cost}
    booked = sum(earned.values()) + sum(costs.values())
    if booked > reservation:
        raise ValueError("actual payments exceed the committed contract liability")
    disposition = {"opening_payer_credits": case.budget, "committed_credits": reservation,
        "seats_paid": earned, "verification_paid": costs, "unused_reservation_returned": reservation - booked,
        "closing_payer_credits": case.budget - booked, "funds_created": 0}
    if disposition["closing_payer_credits"] + sum(earned.values()) + sum(costs.values()) != case.budget:
        raise ValueError("settlement credits did not conserve")
    return {"schema": "sovereign.tokenogenesis.simulation-settlement.v1", "scenario": case.name, "family": family,
            "disposition": disposition, "final_decisions": decisions, "events_applied": len(processed),
            "retries_ignored": retries, "terminal_digest": digest("tokenogenesis-settlement-v1", [
                case.name, family, disposition, decisions, [event.decode("utf-8") for event in processed.values()]
            ])}


def synthetic_events(case, decisions):
    """Construct clearly synthetic inputs for a repeatable qualification transcript."""
    events = []
    for seat, decision in zip(SEATS, decisions, strict=True):
        initial, appeal = ("disputed", decision.removeprefix("appeal-")) if decision.startswith("appeal-") else (decision, None)
        events.append({"id": seat + "-initial", "seat": seat, "stage": "initial", "actor": case.checker,
                       "decision": initial, "evidence": digest("tokenogenesis-synthetic-observation-v1", [case.name, seat, initial])[:64]})
        if appeal is not None:
            events.append({"id": seat + "-appeal", "seat": seat, "stage": "appeal", "actor": case.reviewer,
                           "decision": appeal, "evidence": digest("tokenogenesis-synthetic-review-v1", [case.name, seat, appeal])[:64]})
    return events
