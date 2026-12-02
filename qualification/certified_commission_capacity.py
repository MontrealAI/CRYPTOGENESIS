"""Exercise commissioned identities on one signed valueless native history, then cold replay it."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
from time import perf_counter

from cryptogenesis import commission_archive as archive, commission_index as durable, frontier_institution, wallet
from qualification import institution_fixture as fixture, versioned_seals
from qualification.native_history import seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture


def identity(value):
    return sha256(value.encode("ascii")).hexdigest()


def run(folder, total):
    if total < 2:
        raise ValueError("choose at least two distinct commissions")
    folder.mkdir()
    seals = folder / "seals"
    crypto, seats, keys, genesis = fixture.material()
    # This campaign enrolls the original sparse endowment protocol and its spending controls.
    # Escrowed institutional milestones and sponsored commissions have separate qualification.
    del genesis[frontier_institution.FIELD]
    chain = StandardNativeLedger(genesis, crypto)
    committee = SealingFixture(chain, seats, keys)
    wallet.write_json(folder / "genesis.json", genesis)
    maximum_active = 0
    samples = []
    start = perf_counter()
    with durable.open_index(folder / "build-index.sqlite") as index:
        def commit(packet):
            committee.include(packet)
            chain = committee.ledger
            seal = committee.seals.pop()
            versioned_seals.write(seals, chain.height, {"source": "local-quorum", "seal": seal})
            book = chain.state["omega_reserve"]["archive"]
            index.extend({"height": chain.height, "chain_id": chain.chain_id, "block_id": chain.tip,
                          "state_root": chain.state_commitment(), "archive_root": book["root"]},
                         lambda _: seal["native_block"])
            return chain
        for i in range(total):
            job = f"capacity-commission-{i}"
            terms = {"job": job, "payee": "worker-0", "beneficiary": "worker-1", "category": "verification",
                     "amount": 1, "deadline": chain.height + 3, "work_id": identity(job),
                     "criteria": identity("bounded public qualification dataset")}
            packet = fixture.govern(chain, keys, "commission_contribution", index.commission_payload(terms))
            chain = commit(packet)
            if i in (0, total - 1):
                chain = commit(fixture.award(chain, keys, index, job, identity("artifact" + job), identity("evidence" + job)))
            active = len(chain.state["omega_reserve"]["commissions"])
            maximum_active = max(maximum_active, active)
            if i + 1 in (1, 128, 1024, 4096, total):
                samples.append({"issued": i + 1, "height": chain.height, "resident_commissions": active,
                                "elapsed_seconds": perf_counter() - start})
                print(json.dumps(samples[-1]), flush=True)
        book = chain.state["omega_reserve"]
        if book["archive"]["issued"] != total or book["archive"]["settled"] != 2 or book["paid"] != 2:
            raise ValueError("certified issuance, acceptance or total disbursement differs")
        duplicate_rejected = False
        try:
            index.commission_payload({**terms, "job": "capacity-commission-0"})
        except ValueError:
            duplicate_rejected = True
        if not duplicate_rejected:
            raise ValueError("duplicate historical identity admitted")
        supply = sum(row["balance"] for row in chain.state["accounts"].values())
        if supply != sum(row["balance"] for row in genesis["accounts"].values()):
            raise ValueError("native supply changed")
        terminal = {"chain_id": chain.chain_id, "height": chain.height, "block_id": chain.tip,
                    "state_root": chain.state_commitment()}
        wallet.write_json(folder / "witness.json", terminal)
    replay_start = perf_counter()
    durable.checkpoints(folder, terminal, folder / "checkpoints")
    read = seal_reader(seals)
    with durable.open_index(folder / "restored-index.sqlite") as restored:
        for checkpoint in sorted((folder / "checkpoints").iterdir()):
            trusted = wallet.read_json(checkpoint)
            restored.extend(trusted, lambda height: read(height)["native_block"])
        first = restored.prove("receipt", "capacity-commission-0", trusted["archive_root"])
        last = restored.prove("receipt", job, trusted["archive_root"])
        absent = restored.prove("job", "uncommissioned", trusted["archive_root"])
        if not first["exists"] or not last["exists"] or absent["exists"]:
            raise ValueError("replayed receipts or absence differ")
    report = {"profile": "single-operator valueless native archive and expiring work orders",
              "issued": total, "settled": 2, "other_orders": total - 2, "external_revenue": 0,
              "max_resident_commissions": maximum_active, "supply_conserved": supply,
              "native_blocks": chain.height, "terminal": terminal, "archive_root": trusted["archive_root"],
              "duplicate_refused": duplicate_rejected, "first_last_and_absence_verified": True,
              "certified_seal_bytes": sum(f.stat().st_size for f in seals.iterdir()),
              "restored_index_bytes": (folder / "restored-index.sqlite").stat().st_size,
              "cold_replay_and_reindex_seconds": perf_counter() - replay_start, "samples": samples}
    (folder / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("new_directory", type=Path)
    parser.add_argument("--commissions", type=int, default=4097)
    args = parser.parse_args()
    run(args.new_directory, args.commissions)
