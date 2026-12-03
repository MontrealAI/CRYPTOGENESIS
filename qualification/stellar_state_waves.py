"""Measure three authentic funded-account waves, their governed admission and their retained Job."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from cryptogenesis import evolution_registry, ledger, native_accounts, sdk, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from qualification.checkpoint_sync import state_head
from qualification import native_account_expansion as campaign
from qualification.unified_network import StandardCrypto
from sovereign_compute import batch_campaign as jobs


PLAN = Path(__file__).with_name("stellar-state-waves-plan.json")
FROZEN = "06ab29de0bce269bad7b092d5c7c278ee8a0d9ab"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def cohort(chain, opening, count, certified_bytes):
    started = perf_counter_ns()
    head = state_head(chain)
    manifest = state_pages.index(chain._state)
    require(state_pages.root(manifest) == head["state_root"], "cohort manifest differs from certified state")
    logical_bytes, objects = 0, 0
    for _, page in state_pages.snapshot_objects(chain._state, manifest):
        logical_bytes += len(canonical(page))
        objects += 1
    job = chain._state["compute"]["jobs"]["verification-0"]
    require(
        job["status"] == "open"
        and job["escrow"] == job["amount"] == jobs.REWARD
        and job["sponsor"] == "sponsor-0"
        and job["worker"] == "worker-0",
        "the opening authentic Job lost backing",
    )
    participants = {}
    for owner in ("member-0000001", f"member-{count - opening:07d}"):
        proof = sdk.balance_proof(chain, owner)
        balance = sdk.verify_balance_proof(
            proof,
            chain_id=head["chain_id"],
            height=head["height"],
            tip=head["block_id"],
            state_root=head["state_root"],
            account=owner,
        )
        require(balance == "5", "a cohort participant did not retain the authentic funded amount")
        participants[owner] = {
            "balance": balance,
            "canonical_proof_bytes": len(canonical(proof)),
            "proof_commitment": digest("stellar-state-wave-proof", proof),
        }
    require(
        chain.account_capacity == count == len(chain._state["accounts"]),
        "native reservation or actual count differs",
    )
    summary = {
        "head": head,
        "certified_accounts": count,
        "new_owners": count - opening,
        "governed_reservation": chain.account_capacity,
        "native_prefix_canonical_bytes": certified_bytes,
        "snapshot_objects": objects,
        "snapshot_canonical_content_bytes": logical_bytes,
        "manifest_canonical_bytes": len(canonical(manifest)),
        "entry_proofs": participants,
        "funded_job": dict(job),
        "native_supply": sdk.native_supply(chain),
    }
    return summary, perf_counter_ns() - started


class Waves:
    reviewed = ("qualification/stellar_state_waves.py", "qualification/stellar-state-waves-plan.json")

    def __init__(self, output, targets, *, record=True):
        self.output = output
        self.targets = targets
        self.record = record
        self.checked = []
        self.refusals = []
        self.measurements = []
        self.total_bytes = 0
        self.started = perf_counter_ns()
        self.last = self.started

    def observe(self, chain, encoded_bytes):
        self.total_bytes += encoded_bytes
        count = len(chain._state["accounts"])
        index = len(self.checked)
        if index >= len(self.targets) or count != self.targets[index]:
            return
        now = perf_counter_ns()
        summary, measurement_ns = cohort(chain, len(chain.genesis["accounts"]), count, self.total_bytes)
        self.checked.append(summary)
        self.measurements.append(
            {
                "accounts": count,
                "prefix_wall_ns": now - self.started,
                "wave_wall_ns": now - self.last,
                "cohort_measurement_ns": measurement_ns,
            }
        )
        self.last = perf_counter_ns()
        if self.record:
            wallet.write_json(
                self.output / "waves" / f"{index + 1}.json",
                {"cohort": summary, "timing": self.measurements[-1]},
            )
            print(
                f"funded cohort {count}, native height {chain.height}, checksummed state recorded", flush=True
            )

    def refused(self, chain, label, tx, reason):
        record = {
            "ordinal": len(self.refusals) + 1,
            "case": label,
            "before": state_head(chain),
            "reason": reason,
            "input": tx,
        }
        name = f"{record['ordinal']:02d}.json"
        wallet.write_json(self.output / "refusals" / name, record)
        self.refusals.append(name)


def inventory(directory):
    groups = {}
    for name, paths in (
        ("seals", (directory / "seals").glob("*.gz")),
        ("snapshot", (directory / "snapshot").rglob("*.json")),
        ("wave_receipts", (directory / "waves").glob("*.json")),
        ("refusal_inputs", (directory / "refusals").glob("*.json")),
    ):
        sizes = [p.stat().st_size for p in paths if p.is_file()]
        groups[name] = {"files": len(sizes), "bytes": sum(sizes)}
    return groups


def producer(directory, targets, backend):
    waves = Waves(directory, targets)
    result = campaign.certify(
        directory, initial=targets[0], next_capacity=targets[1], backend=backend, state_waves=waves
    )
    require(
        len(waves.checked) == len(targets) == 3,
        "producer did not certify all three distinct reserved cohorts",
    )
    report = {
        "schema": "stellar.native-state-wave-production.v1",
        "source": result["source"],
        "prospective_commit": FROZEN,
        "governed_reservations": result["governed_reservations"],
        "refusals": waves.refusals,
        "head": result["head"],
        "targets": list(targets),
        "cohort_heads": [x["head"] for x in waves.checked],
        "terminal_native_canonical_bytes": waves.total_bytes,
        "physical_disk_inventory": inventory(directory),
        "capture_elapsed_ms": result["elapsed_ms"],
    }
    wallet.write_json(directory / "state-waves.json", report)
    return report


def verify(directory, head, source, targets, backend):
    supplied = wallet.read_json(directory / "state-waves.json")
    certification = wallet.read_json(directory / "certification.json")
    plan = wallet.read_json(PLAN)
    require(
        supplied["schema"] == "stellar.native-state-wave-production.v1"
        and supplied["source"] == source == certification["source"]
        and supplied["prospective_commit"] == FROZEN
        and supplied["head"] == head
        and supplied["targets"] == list(targets)
        and tuple(targets) in (tuple(plan["cohorts"]), tuple(plan["small_rehearsal"])),
        "wrong source, wave parameters or trusted head",
    )
    sources = {**certification["source_files"]}
    from hashlib import sha256

    root = Path(__file__).resolve().parents[1]
    require(
        set(sources) == set(campaign.REVIEWED + Waves.reviewed)
        and all(
            sha256((root / name).read_bytes()).hexdigest() == expected for name, expected in sources.items()
        ),
        "installed writer source differs",
    )
    waves = Waves(directory, targets, record=False)
    controls = [wallet.read_json(directory / "refusals" / name) for name in supplied["refusals"]]
    require(
        [r["ordinal"] for r in controls] == list(range(1, len(controls) + 1))
        and Counter(r["case"] for r in controls)
        == {
            "wrong storage-review key": 1,
            "minority governors": 1,
            "stale migration": 1,
            "same reservation": 1,
            "missing individual owner proof": 1,
            "above signed reservation": 3,
        },
        "wrong public refusal set",
    )
    require(
        {p.name for p in (directory / "refusals").iterdir()} == set(supplied["refusals"]),
        "public refusal inventory differs",
    )
    governance = []
    replayed = []
    openings = []
    final_status = []

    def inspect(chain, seal):
        waves.observe(chain, len(canonical(seal)))
        for item in controls:
            if chain.height != item["before"]["height"]:
                continue
            require(
                state_head(chain) == item["before"], "rejected transaction attached to a different prefix"
            )
            try:
                chain.prepare_block([item["input"]])
            except ledger.LedgerError as error:
                require(
                    str(error) == item["reason"] and state_head(chain) == item["before"],
                    "rejection mutated certified history or reason differed",
                )
                replayed.append(
                    {
                        "ordinal": item["ordinal"],
                        "height": chain.height,
                        "case": item["case"],
                        "reason": str(error),
                    }
                )
            else:
                raise ValueError("a preserved refused input was admitted")
        (tx,) = seal["native_block"]["body"]["transactions"]
        body = tx["body"]
        if (
            body["kind"] == evolution_registry.KIND
            and body["payload"].get("component") == native_accounts.COMPONENT
        ):
            governance.append(
                {
                    "head": state_head(chain),
                    "capacity": chain.account_capacity,
                    "approvals": sorted(tx["approvals"]),
                }
            )
        if body["kind"] == "compute" and body["payload"].get("action") == "job_commission":
            openings.append(
                {"head": state_head(chain), "job": dict(chain._state["compute"]["jobs"]["verification-0"])}
            )
        if chain.height == head["height"]:
            final_status.append(dict(chain._state["compute"]["jobs"]["verification-0"]))

    result = campaign.verify(directory, head, backend=backend, observe=inspect)
    require(
        len(waves.checked) == 3
        and len(replayed) == len(controls)
        and [motion["capacity"] for motion in governance] == list(targets)
        and all(len(motion["approvals"]) == 3 for motion in governance)
        and len(openings) == len(final_status) == 1
        and final_status[0]["status"] == "settled"
        and final_status[0]["escrow"] == 0
        and final_status[0]["amount"] == jobs.REWARD,
        "incomplete waves, adverse controls or native funded Job lifetime",
    )
    for index, cohort_data in enumerate(waves.checked, 1):
        issued = wallet.read_json(directory / "waves" / f"{index}.json")
        require(issued["cohort"] == cohort_data, "cold account state, Job custody, proof or bytes disagree")
    require(
        supplied["cohort_heads"] == [r["head"] for r in waves.checked]
        and supplied["physical_disk_inventory"] == inventory(directory)
        and supplied["terminal_native_canonical_bytes"] == waves.total_bytes,
        "producer report differs from cold writer replay",
    )
    return {
        "schema": "stellar.native-state-wave-cold.v1",
        "source": source,
        "prospective_commit": FROZEN,
        "head": head,
        "producer_timings": [
            wallet.read_json(directory / "waves" / f"{n}.json")["timing"] for n in (1, 2, 3)
        ],
        "cohorts": waves.checked,
        "cold_timings": waves.measurements,
        "cold_native_result": result,
        "compared_refusals": replayed,
        "funded_job_opening": openings[0],
        "terminal_job": final_status[0],
        "physical_disk_inventory": inventory(directory),
        "terminal_native_canonical_bytes": waves.total_bytes,
        "governance": governance,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--libcrypto", required=True, type=Path)
    parser.add_argument("--head", type=Path)
    parser.add_argument("--source")
    parser.add_argument("--small", action="store_true")
    args = parser.parse_args()
    plan = wallet.read_json(PLAN)
    targets = tuple(plan["small_rehearsal" if args.small else "cohorts"])
    backend = StandardCrypto(memory_library=str(args.libcrypto))
    if args.action == "certify":
        result = producer(args.directory, targets, backend)
    else:
        if not args.head or not args.source:
            parser.error("verification requires an independently retained --head and selected --source")
        result = verify(args.directory, wallet.read_json(args.head), args.source, targets, backend)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
