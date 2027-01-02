"""Versioned TEST capacity renewal atop byte-identical v6 message execution.

Only new v7 descriptors enable renewal. Historical v6 descriptors and receipts
remain unchanged. Signed outgoing state and domain review authorize each edge.
The working history contains only retired policies referenced by the existing
bounded native receipt journal. Full chain replay authenticates discarded
transitions via the existing governance archive; snapshot validation depends
on its certified state root, not on a self-asserted benchmark or policy copy.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _integer, _object
from . import capacity_v6_intent as v6, capacity_policy_v6 as policy, prague

PROFILE="eels-prague-authenticated-capacity-renewal-v7-test"
HISTORY="capacity_history"
PROFILES=(v6.PROFILE,PROFILE)

def core(reservation):
    _object(reservation,{"policy","measurement","overhead","first_activation"},"capacity renewal reservation")
    first=_integer(reservation["first_activation"],1,label="first capacity activation")
    p=_object(reservation["policy"],label="renewal policy")
    current=_integer(p.get("activation_height"),2,label="renewal activation")
    _integer(first,1,current-1,"first capacity activation")
    return {k:reservation[k] for k in ("policy","measurement","overhead")}

def specification(reservation):
    exact=core(reservation)
    return digest("native-capacity-renewal-v7-test",{
        "runtime_v6":v6.specification(exact),"reservation":reservation,
        "renewal":sha256(Path(__file__).read_bytes()).hexdigest()})

def descriptor_matches(value):
    return bool(value and value.get("implementation")==PROFILE
        and value.get("dependencies")==prague.dependencies()
        and value.get("specification")==specification(value["reservation"])
        and value.get("source")==value["reservation"]["policy"]["source_commit"]
        and value.get("evidence")==digest("capacity-v6-measurement",value["reservation"]["measurement"]))

def matched(value):
    if value.get("implementation")==v6.PROFILE:
        return v6.descriptor_matches(value)
    return descriptor_matches(value)

def execution_reservation(descriptor):
    if not matched(descriptor):
        raise LedgerError("invalid authenticated capacity descriptor")
    return core(descriptor["reservation"]) if descriptor["implementation"]==PROFILE else descriptor["reservation"]

def active(state):
    d=state.get("evolution_registry",{}).get("active",{}).get("evm",{})
    if d.get("implementation")==PROFILE:
        if not descriptor_matches(d):
            raise LedgerError("invalid capacity renewal descriptor")
        return True
    return False

def first_activation(d):
    return (d["reservation"]["first_activation"] if d["implementation"]==PROFILE
            else d["reservation"]["policy"]["activation_height"])

def activation(d):
    return d["reservation"]["policy"]["activation_height"]

def identity(d):
    return policy.commitment(d["reservation"]["policy"])

def validate_edge(previous,successor):
    if not matched(previous) or not descriptor_matches(successor):
        raise LedgerError("capacity renewal needs exact active v6/v7 predecessor")
    p=successor["reservation"]["policy"]
    if (p["predecessor"]!=policy.commitment(previous)
            or activation(successor)<=activation(previous)
            or first_activation(successor)!=first_activation(previous)
            or p["mode"]!=previous["reservation"]["policy"]["mode"]):
        raise LedgerError("capacity renewal must preserve origin and bind prospective predecessor")

def receipt_ids(state,first):
    refs={}
    for receipt in state["compute"]["receipts"].values():
        _object(receipt,label="historical receipt")
        h=_integer(receipt.get("height"),1,label="historical receipt height")
        if receipt.get("action") in v6.ACTIONS and h>first:
            if receipt.get("evm_profile")!=v6.PROFILE:
                raise LedgerError("capacity receipt lacks exact v6 message runtime")
            meter=_object(receipt.get("capacity_meter"),{"actual","settlement"},"capacity receipt meter")
            settlement=_object(meter["settlement"],label="capacity receipt settlement")
            key=settlement.get("policy")
            try: policy.digest(key)
            except policy.CapacityError as exc: raise LedgerError("invalid historical capacity identity") from exc
            refs.setdefault(key,[]).append(h)
    return refs

def remember(state,previous,successor,height):
    record=state["evolution_registry"]
    history=record.setdefault(HISTORY,{})
    refs=receipt_ids(state,first_activation(successor))
    key=identity(previous)
    if key in refs:
        if key in history:
            raise LedgerError("retired capacity identity reused")
        history[key]={"descriptor":deepcopy(previous),"until":height}
    # The prior active policy is outgoing; its identity cannot equal successor.
    prune(state,successor)

def prune(state,descriptor=None):
    record=state.get("evolution_registry",{})
    if HISTORY not in record: return
    descriptor=descriptor or record["active"]["evm"]
    refs=receipt_ids(state,first_activation(descriptor))
    for key in tuple(record[HISTORY]):
        if key not in refs: del record[HISTORY][key]

def historical_reservation(state,receipt):
    d=state["evolution_registry"]["active"]["evm"]
    key=receipt["capacity_meter"]["settlement"]["policy"]
    h=receipt["height"]
    if key==identity(d):
        if h<=activation(d): raise LedgerError("capacity receipt predates its policy")
        return execution_reservation(d)
    history=state["evolution_registry"].get(HISTORY,{})
    entry=history.get(key)
    if entry is None:
        raise LedgerError("capacity receipt lacks its exact historical policy")
    prior=entry["descriptor"]
    if not activation(prior)<h<entry["until"]:
        raise LedgerError("capacity receipt outside historical activation interval")
    return execution_reservation(prior)

def validate_history(state,height):
    record=state["evolution_registry"]
    active_descriptor=record["active"]["evm"]
    if not descriptor_matches(active_descriptor):
        raise LedgerError("invalid active capacity renewal")
    first=first_activation(active_descriptor)
    current=activation(active_descriptor)
    if not first<current<=height:
        raise LedgerError("invalid active capacity activation interval")
    history=_object(record.get(HISTORY),label="retained capacity history")
    refs=receipt_ids(state,first)
    active_id=identity(active_descriptor)
    if set(history)!=set(refs)-{active_id}:
        raise LedgerError("capacity policy history is missing or retains unreferenced descriptors")
    # Bound is derived from the existing native receipt journal count, not
    # another arbitrary limit. At most one retained policy per retained receipt.
    if len(history)>len(state["compute"]["receipts"]):
        raise LedgerError("invalid retained capacity history size")
    from cryptogenesis import evolution_registry as registry
    # Exact transitions still present in the hot journal allow direct interval
    # reconciliation; archive checkpoint active is also a retained exact point.
    known={}
    archived=record.get("archive",{}).get("active",{}).get("evm",{})
    if archived.get("implementation") in PROFILES:
        known[identity(archived)]=(archived,None)
    for row in record["transitions"]:
        if row["component"]!="evm" or row["successor"]["implementation"] not in PROFILES: continue
        for k,(old,until) in tuple(known.items()):
            if until is None: known[k]=(old,row["height"])
        d=row["successor"]
        known[identity(d)]=(d,None)
    spans=[]
    for key,item in history.items():
        _object(item,{"descriptor","until"},"historical capacity entry")
        d=registry.validate_descriptor(item["descriptor"])
        if not matched(d) or identity(d)!=key or first_activation(d)!=first:
            raise LedgerError("historical capacity policy has inconsistent identity")
        end=_integer(item["until"],activation(d)+1,current,"historical capacity cutover")
        start=activation(d)
        if key in known:
            exact,until=known[key]
            if d!=exact or (until is not None and end!=until):
                raise LedgerError("historical capacity differs from authenticated hot transition")
        if any(not start<h<end for h in refs[key]):
            raise LedgerError("historical receipt outside exact policy interval")
        spans.append((start,end))
    spans.sort()
    if any(a[1]>b[0] for a,b in zip(spans,spans[1:])):
        raise LedgerError("overlapping historical capacity intervals")
    if any(h<=current for h in refs.get(active_id,())):
        raise LedgerError("active capacity receipt predates its activation")
