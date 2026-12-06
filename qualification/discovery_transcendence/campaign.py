"""Reproduce the application-plane extension, succession and recovery campaign."""

from argparse import ArgumentParser
from importlib.resources import files
from pathlib import Path
from random import Random
import sqlite3
import subprocess
import sys
from time import perf_counter_ns

from wasmtime import wat2wasm

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.tokenogenesis import assurance
from qualification.validation_intelligence import engine as validation
from sovereign_compute import isolated_vm

from . import contract as api
from .cli import read
from .registry import Registry

REALM = "experiments.reserve-window"
RESERVE = "continuity.reserve-window"
READY = "continuity.deployment-readiness"


def module(name):
    return bytes(wat2wasm(files(__package__).joinpath(name + ".wat").read_bytes()))


def descriptor(name, artifact, *, version=1, previous=None, dependencies=(), words=128, arguments=1):
    return {"schema": api.SCHEMA, "id": name, "version": version, "authority": api.AUTHORITY,
            "purpose": "Estimate funded service continuity under varying enforceable costs.",
            "interface": {"abi": api.ABI, "operation": 1, "words": words, "arguments": arguments, "fuel": 10_000},
            "evidence": api.EVIDENCE, "module": artifact, "predecessor": previous, "dependencies": list(dependencies)}


def call(pin, words, args, children=()):
    return {"engine": pin, "words": words, "args": args, "children": list(children)}


def reference(words, cash):
    """Direct exact prefix calculation with the same signed-word range as the guest."""
    funded = 0
    for inflow, ceiling in zip(words[::2], words[1::2], strict=True):
        cash += inflow
        if cash > MAX_INT:
            raise ValueError("reserve exceeds the declared execution range")
        if cash < ceiling:
            return funded
        cash -= ceiling
        funded += 1
    return funded


def inherited_budget(words, opening):
    """Fit TOKENOGENESIS's existing budget helper to the varying-liability mission."""
    cash = opening
    funded = 0
    for inflow, maximum in zip(words[::2], words[1::2], strict=True):
        if cash + inflow > MAX_INT:
            raise ValueError("reserve exceeds the declared execution range")
        period = assurance.repeated_security_budget(cash, maximum, maximum, [inflow])
        if not period["schedule"][0]["may_enroll"]:
            return funded
        funded += 1
        cash = period["closing_cash"]
    return funded


def founder_inputs():
    mission = {"version": 1, "id": "reserve-window-demo", "purpose": "Reconcile the illustrative opening reserve.",
               "claim": {"kind": "escrow-reconciliation", "funded": str(10**18), "phase": "open"}}
    evidence = {"outstanding": str(9 * 10**17), "effects": [
        {"id": "prior-service-payment", "kind": "payment", "amount": str(10**17)}
    ]}
    escrow = validation.evaluate(mission, evidence)
    if escrow["status"] != "PASS":
        raise AssertionError("the founding escrow check did not pass")
    opening = int(escrow["observation"]["outstanding"])
    training = assurance.calibration()
    plan = assurance.compare(training)["constructed"]["selection"]
    rate = plan["maximum_liability"]
    words = [units * 10**15 for units in [0, rate, 0, rate + 24, 22, rate + 52, 0, 850, 900, rate]]
    return {"mission": mission, "evidence": evidence, "receipt": escrow, "opening": opening, "words": words,
            "assurance_mission": training.name, "assurance_selection": digest("discovery-tokenogenesis-selection-v1", {
                "reservation": plan["reservation"], "maximum_liability": rate, "family": plan["family"],
            }), "expected": inherited_budget(words, opening)}


def vectors():
    pairs = [(0, []), (5, [0, 5]), (5, [0, 5, 0, 1, 95, 1]),
             (1, [3, 2, 1, 3]), (10**18, [0, 10**18]), (MAX_INT, [0, MAX_INT])]
    return [{"words": words, "args": [cash], "expected": reference(words, cash)} for cash, words in pairs]


def lab_policy(crypto):
    keys = {role: crypto.generate("ml-dsa-65") for role in sorted(set(api.ROLES.values()))}
    policy = {"schema": api.SCHEMA, "realm": REALM,
              "keys": {role: {"algorithm": key.algorithm, "public_key": key.public_key} for role, key in keys.items()}}
    return keys, policy


def signed(journal, keys, action, detail, *, role=None):
    return api.sign(journal.crypto, keys[role or api.ROLES[action]], journal.policy, journal.head, action, detail)


def install(journal, keys, candidate, cases):
    pin = api.descriptor_pin(candidate)
    journal.append(signed(journal, keys, "register", {"descriptors": [candidate]}))
    qualify_admit(journal, keys, pin, cases)
    journal.append(signed(journal, keys, "activate", {"engine": pin}))
    return pin


def qualify_admit(journal, keys, pin, cases):
    qualification = journal.append(signed(journal, keys, "qualify", {"engine": pin, "vectors": cases}))
    journal.append(signed(journal, keys, "admit", {"engine": pin, "qualification": qualification}))


def require_refusal(check, reason):
    try:
        check()
    except api.DiscoveryError as error:
        if reason not in str(error):
            raise AssertionError(f"expected {reason!r}, observed {error!s}") from error
        return str(error)
    raise AssertionError(f"expected refusal: {reason}")


def interrupt(path, journal, event):
    """Exit a separate process after its SQLite insert and before commit."""
    script = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1], isolation_level=None)
db.execute("BEGIN IMMEDIATE")
db.execute("INSERT INTO events VALUES (?, ?, ?)", (int(sys.argv[2]), sys.argv[3], sys.stdin.buffer.read()))
os._exit(73)
"""
    pin = digest("discovery-journal-entry-v1", event)
    stopped = subprocess.run([sys.executable, "-I", "-c", script, str(path), str(journal.height + 1), pin],
                             input=canonical(event), check=False, timeout=15)
    if stopped.returncode != 73:
        raise AssertionError("interruption did not reach the uncommitted event")


def exercise(root, keys, policy, crypto):
    path = root / "working.sqlite"
    observations, refusals = {}, {}
    context = founder_inputs()
    tests = vectors()
    with Registry(path, policy, crypto=crypto) as journal:
        first_code, second_code, ready_code = [module(name) for name in ("reserve_v1", "reserve_v2", "readiness")]
        first_descriptor = descriptor(RESERVE, journal.store(first_code))
        old = install(journal, keys, first_descriptor, tests)
        classify = {"words": [], "args": [3, 3], "expected": 1}, {"words": [], "args": [2, 3], "expected": 0}
        readiness = descriptor(READY, journal.store(ready_code), words=0, arguments=2, dependencies=[old])
        gate = install(journal, keys, readiness, list(classify))
        old_call = call(old, context["words"], [context["opening"]])
        old_gate = call(gate, [], [3], [old_call])
        observed_old = journal.execute(old_call)
        assert observed_old["result"] == context["expected"] == 3
        observations["first"] = journal.execute(old_gate)
        assert observations["first"]["result"] == 1
        assert observations["first"]["dependencies"] == [observed_old["pin"]]
        historical = journal.head

        successor = descriptor(RESERVE, journal.store(second_code), version=2, previous=old)
        new = api.descriptor_pin(successor)
        journal.append(signed(journal, keys, "register", {"descriptors": [successor]}))
        new_call = call(new, context["words"], [context["opening"]])
        refusals["premature_query"] = require_refusal(lambda: journal.execute(new_call), "active engine")
        qualify_admit(journal, keys, new, tests)
        activation = signed(journal, keys, "activate", {"engine": new})
        refusals["wrong_signing_role"] = require_refusal(
            lambda: journal.append(signed(journal, keys, "activate", {"engine": new}, role="registrar")),
            "role signature")
        pending = journal.head
        interrupt(path, journal, activation)
        with Registry(path, policy, trusted_head=pending, readonly=True, crypto=crypto) as recovered:
            assert recovered.describe(new)["status"] == "admitted"
            assert recovered.execute(old_gate)["result"] == 1
        journal.append(activation)
        assert journal.describe(old)["status"] == journal.describe(new)["status"] == "active"
        observed_new = journal.execute(new_call)
        assert observed_new["result"] == observed_old["result"]
        refusals["stale_signature"] = require_refusal(lambda: journal.append(activation), "exact policy and checkpoint")
        refusals["live_dependency"] = require_refusal(
            lambda: journal.append(signed(journal, keys, "retire", {"engine": old})), "active engine depends")
        refusals["unpinned_dependency"] = require_refusal(
            lambda: journal.execute(call(gate, [], [3], [new_call])), "unpinned dependency")
        for action, pin in (("suspend", gate), ("suspend", old), ("retire", gate), ("retire", old)):
            journal.append(signed(journal, keys, action, {"engine": pin}))
        refusals["retired_query"] = require_refusal(lambda: journal.execute(old_call), "active engine")
        gate_v2 = descriptor(READY, readiness["module"], version=2, previous=gate,
                             words=0, arguments=2, dependencies=[new])
        new_gate = install(journal, keys, gate_v2, list(classify))
        current_call = call(new_gate, [], [3], [new_call])
        observations["successor"] = journal.execute(current_call)
        assert observations["successor"]["result"] == observations["first"]["result"]
        refusals["overflow"] = require_refusal(
            lambda: journal.execute(call(new, [1, 0], [MAX_INT])), "reverted")
        output = root / "discovery.sqlite"
        journal.backup(output)
        trust = {"policy": policy, "head": journal.head}
        event_count = journal.height
        for name, value in (("public-trust.json", trust), ("historical-query.json", old_gate),
                            ("successor-query.json", current_call)):
            (root / name).write_bytes(canonical(value))

    result = {"observations": observations, "refusals": refusals, "founding_evidence": context,
              "historical_head": historical, "event_count": event_count, "archive_head": trust["head"],
              "interruption": "Uncommitted signed activation rolled back. Old composition remained available.",
              "code_bytes": {"first": len(first_code), "successor": len(second_code)},
              "reserve_fuel": {"first": observed_old["fuel"], "successor": observed_new["fuel"]}}
    return result, successor, new


def differences(journal, candidate, pin):
    randomness = Random(3497)
    cases = []
    for index in range(48):
        words = [randomness.randint(0, 150) * 10**15 for _ in range(2 * (index + 1))]
        cash = randomness.randint(3, 18) * 10**16
        cases.append((words, cash))
    start = perf_counter_ns()
    expected = [reference(words, cash) for words, cash in cases]
    direct_ns = perf_counter_ns() - start
    start = perf_counter_ns()
    conventional = [inherited_budget(words, cash) for words, cash in cases]
    conventional_ns = perf_counter_ns() - start
    start = perf_counter_ns()
    receipts = [journal.execute(call(pin, words, [cash])) for words, cash in cases]
    isolated_ns = perf_counter_ns() - start
    start = perf_counter_ns()
    repeated = [journal.execute(call(pin, words, [cash])) for words, cash in cases]
    repeated_ns = perf_counter_ns() - start
    assert expected == conventional == [row["result"] for row in receipts] and receipts == repeated
    assert journal.describe(pin)["descriptor"] == candidate
    return {"case_count": len(cases), "outputs": expected, "direct_python_ns": direct_ns,
            "existing_budget_adapter_ns": conventional_ns, "isolated_registered_queries_ns": isolated_ns,
            "repeated_registered_queries_ns": repeated_ns, "qualification_and_scale_costs_measured_separately": True}


def population(path, keys, policy, crypto, sizes):
    results = []
    with Registry(path, policy, crypto=crypto) as journal:
        artifact = journal.store(module("readiness"))
        total = 0
        registered_ns = 0
        for size in sizes:
            batch_started = perf_counter_ns()
            for offset in range(total, size, api.MAX_BATCH):
                batch = [descriptor(f"cohort.engine-{index}", artifact, words=0, arguments=2)
                         for index in range(offset, min(size, offset + api.MAX_BATCH))]
                journal.append(signed(journal, keys, "register", {"descriptors": batch}))
            registered_ns += perf_counter_ns() - batch_started
            last = api.descriptor_pin(batch[-1])
            before = perf_counter_ns()
            with Registry(path, policy, trusted_head=journal.head, readonly=True, crypto=crypto) as replay:
                replay_ns = perf_counter_ns() - before
                before = perf_counter_ns()
                assert replay.describe(last)["status"] == "registered"
                readback_ns = perf_counter_ns() - before
            results.append({"registered_descriptors": size, "distinct_modules": 1, "activated_engines": 0,
                            "signed_events": journal.height, "cumulative_registration_ns": registered_ns,
                            "replay_ns": replay_ns, "readback_ns": readback_ns, "bytes": path.stat().st_size,
                            "head": journal.head})
            total = size
    return results


def verify(root):
    report = read(root / "campaign.json")
    trust = read(root / "public-trust.json")
    path = root / "discovery.sqlite"
    current = read(root / "successor-query.json")
    historical = read(root / "historical-query.json")
    context = founder_inputs()
    if context != report["founding_evidence"]:
        raise ValueError("founding engine evidence changed on reproduction")
    for query in (current, historical):
        source, = query["children"]
        if source["words"] != context["words"] or source["args"] != [context["opening"]]:
            raise ValueError("composition differs from the founding escrow and budget evidence")
    with Registry(path, trust["policy"], readonly=True, trusted_head=trust["head"]) as journal:
        if journal.height != report["event_count"] or journal.head != report["archive_head"]:
            raise ValueError("archive and signed report refer to different histories")
        if (journal.execute(current) != report["observations"]["successor"]
                or journal.describe(historical["engine"])["status"] != "retired"
                or journal.describe(historical["children"][0]["engine"])["status"] != "retired"):
            raise ValueError("successor or retirement differs on replay")
    with Registry(path, trust["policy"], at=report["historical_head"], readonly=True) as past:
        if past.execute(historical) != report["observations"]["first"]:
            raise ValueError("historical composition differs on replay")
    with Registry(root / "population.sqlite", trust["policy"], trusted_head=report["scale"][-1]["head"],
                  readonly=True) as cohort:
        registrations = [entry["event"]["body"] for entry in cohort.events()]
        if (len(registrations) != 159 or any(event["action"] != "register" for event in registrations)
                or sum(len(event["detail"]["descriptors"]) for event in registrations) != 10_000):
            raise ValueError("the signed population archive differs")
    return {"status": "VERIFIED", "head": trust["head"], "events": report["event_count"],
            "historical": report["observations"]["first"], "current": report["observations"]["successor"]}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    options = parser.parse_args(argv)
    root = options.output
    if options.verify:
        print(canonical(verify(root)).decode("ascii"))
        return
    root.mkdir(parents=True)
    crypto = OpenSSLCrypto()
    keys, policy = lab_policy(crypto)
    start = perf_counter_ns()
    result, candidate, pin = exercise(root, keys, policy, crypto)
    result["application_lifecycle_ns"] = perf_counter_ns() - start
    with Registry(root / "discovery.sqlite", policy, readonly=True, trusted_head=result["archive_head"]) as journal:
        result["comparison"] = differences(journal, candidate, pin)
    result["scale"] = population(root / "population.sqlite", keys, policy, crypto, (10, 100, 1000, 10000))
    result["scope"] = "synthetic valueless application-plane experiment with three laboratory role keys"
    result["isolation_probe"] = isolated_vm.probe()
    result["schema"] = "sovereign.discovery-campaign.v1"
    (root / "campaign.json").write_bytes(canonical(result))
    (root / "working.sqlite").unlink()
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
