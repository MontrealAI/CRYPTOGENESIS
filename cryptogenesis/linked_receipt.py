"""Recipient readback for routed TEST Jobs from replayed public federation history.

This is a derived view. Authenticate the genesis and replay the certified
history first. Supply the funding commitment from the original commission.
A destination decision alone does not close a source obligation.
"""
from copy import deepcopy

from . import linked_federation as linked
from . import native_federation as fed
from .codec import canonical
from .ledger import LedgerError, _integer
from .rotating_federation_history import RotatingFederationHistory


def _head(chain):
    return dict(chain_id=chain.chain_id, tip=chain.tip, height=chain.height, state_root=chain.state_commitment())


def read_many(history, requests):
    """Return one view per distinct (source slot, Job ID, funding hash) at one cut."""
    from sovereign_compute.native_jobs import job_identifier

    if not isinstance(history, RotatingFederationHistory):
        raise LedgerError("replay a rotating TEST history first")
    sources = history._sources
    fed.reconcile(sources.values(), history.registry)
    heads = {i: _head(chain) for i, chain in sources.items()}
    dispatches, decisions = {}, {}
    # Index receipts once per capture, even for the full open-loop workload.
    for reference, body in history._receipts.values():
        if linked.is_dispatch(body):
            token = fed.entitlement(body, 0)
            index = dispatches
        elif body["kind"] in ("domain_claim", "domain_cancel") and "job" in body["payload"]:
            token = body["payload"]["entitlement"]
            index = decisions
        else:
            continue
        if token in index:
            raise LedgerError("repeated certified linked Job action")
        index[token] = reference, body
    seen, result = set(), []
    for source, identity, funding in requests:
        _integer(source, 0, len(sources)-1, "source slot")
        job_identifier(identity)
        fed.commitment(funding, "original funding")
        origin = sources[source]
        job = origin._state.get("compute", {}).get("jobs", {}).get(identity)
        if not job or job.get("route", {}).get("funding") != funding:
            raise LedgerError("no linked Job for the original funding commitment")
        if funding in seen:
            raise LedgerError("funded obligation already counted")
        seen.add(funding)
        route = job["route"]
        target = route["to"]
        destination = sources[target]
        if linked.payee(destination._genesis, job["worker"]) != route["payee"]:
            raise LedgerError("destination policy differs from signed funding")
        token = route["entitlement"]
        dispatch, decision = None, None
        status = job["status"]
        remote = None
        if token is not None:
            if token not in dispatches:
                raise LedgerError("missing certified dispatch")
            dispatch, action = dispatches[token]
            if dispatch["source"] != source or canonical(action["payload"]["input"]) != canonical(linked.payout(identity, job)):
                raise LedgerError("dispatch differs from approved terms")
            incoming = destination._state[fed.FIELD]["incoming"].get(token)
            if (incoming is None) != (token not in decisions):
                raise LedgerError("decision and recipient history differ")
            if incoming is not None:
                decision, action = decisions[token]
                remote = incoming["status"]
                if (decision["source"] != target or action["payload"]["receipt"] != dispatch
                        or action["kind"] != {"claimed": "domain_claim", "cancelled": "domain_cancel"}[remote]):
                    raise LedgerError("decision refers to another certified history")
        state = {"settled": "final", "refunded": "refunded"}.get(status, "pending")
        result.append(dict(schema="linked-test-receipt-v1", asset="TEST", job=identity,
                           funding=funding, acceptance=route["acceptance"], payee=route["payee"],
                           sponsor=job["sponsor"], worker=job["worker"], amount=job["amount"],
                           source=source, destination=target, source_head=heads[source],
                           destination_head=heads[target], entitlement=token, dispatch=dispatch,
                           decision=decision, destination_status=remote, source_status=status, status=state,
                           payout_count=int(state == "final"), escrow=job["escrow"]))
    return deepcopy(result)


def read(history, source, job, funding):
    """Verify one original funding pin. Pending and refunded views carry zero payout credit."""
    return read_many(history, [(source, job, funding)])[0]
