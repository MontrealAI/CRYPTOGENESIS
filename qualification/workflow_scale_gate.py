"""Structural stage-journal workload. The generated records carry no native signatures or finality."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import wallet
from cryptogenesis.codec import digest
from cryptogenesis.ledger import _integer, block_id
from sovereign_compute import agent, economic_delegation as mandates, economic_workflow as workflow


def run(directory, count, per_session):
    count = _integer(count, 1)
    per_session = _integer(per_session, 1, agent.LIMIT)
    chain = digest("structural-history", "workflow-projection")
    identity = mandates.grant_id(chain, "holder", "structural-work")
    record = {"owner": "holder", "stage_size": 1, "max_uses": count}
    expected_tip, sessions = chain, 0
    started = perf_counter_ns()
    for start in range(0, count + 1, per_session):
        with agent.Journal(directory, chain) as journal:
            workflow._tables(journal.db)
            with journal.db:
                journal.db.execute("BEGIN IMMEDIATE")
                cursor = workflow._get(journal.db, identity, "mandate_progress") or workflow._initial(chain)
                if cursor["tip"] != expected_tip or cursor["height"] != start:
                    raise ValueError("reopened projection lost its predecessor")
                for step in range(start, min(count + 1, start + per_session)):
                    if step:
                        action, actor = mandates.ACT, "operator"
                        data = {"grant": identity, "kind": "operate", "next_use": step, "trail": cursor["trail"],
                                "request": {"sequence": step}, "parent": cursor["tip"]}
                    else:
                        action, actor = mandates.GRANT, "holder"
                        data = {"grant": identity, "scope": {"kind": "operate"}}
                    transaction = {"kind": "compute", "actor": actor,
                                   "payload": {"action": action, "input": data, "fee": 1}}
                    body = {"chain_id": chain, "height": step + 1, "parent_hash": cursor["tip"],
                            "transactions": [{"body": transaction}]}
                    expected_tip = block_id(body)
                    workflow._consume(journal.db, cursor, record, identity, chain, {"body": body}, expected_tip)
                workflow._save(journal.db, identity, cursor)
            sessions += 1
    next_stage, pages = 0, 0
    with agent.Journal(directory, chain) as journal:
        while next_stage < count:
            page = workflow.stage_page(journal, identity, next_stage)
            if not page or len(page) > agent.LIMIT:
                raise ValueError("lost or oversized structural receipt page")
            for row in page:
                next_stage += 1
                if (row["stage"], row["uses"], row["spent"], row["stage_spent"]) != (next_stage, next_stage, next_stage + 1, 1):
                    raise ValueError("missing, duplicated or misaccounted stage")
            pages += 1
        if workflow.stage_page(journal, identity, count):
            raise ValueError("unexpected additional receipts")
    return {"qualification": "structural journal workload; unsigned records, no native execution or finality",
            "stages": count, "bounded_sessions": sessions, "maximum_blocks_per_session": per_session,
            "receipt_pages": pages, "receipt_page_limit": agent.LIMIT, "expected_test_charges": count + 1,
            "projected_test_charges": cursor["spent"], "terminal_commitment": expected_tip,
            "elapsed_us": (perf_counter_ns()-started)//1000, "journal_bytes": (directory/"agent.sqlite3").stat().st_size}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--stages", type=int, default=1025)
    parser.add_argument("--per-session", type=int, default=16)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        wallet.write_json(args.output, run(Path(tmp), args.stages, args.per_session))
