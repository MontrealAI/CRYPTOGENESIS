"""Operate the released companion and prepare a funded native Job handoff without signing."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import sys

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from qualification.checkpoint_sync import state_head
from qualification.frontier_capture_campaign import campaign_history
from qualification.frontier_capture_workbench import BASE, verify
from qualification.native_history import NativeHistory
from sovereign_compute.frontier_capture import new_salt, prepare_handoff


def exercise(archive, directory, head):
    selected = campaign_history(directory, head)
    terms = read_json(directory / "charter.json")["agreements"]["FC-I"]
    history = NativeHistory(selected.ledger.genesis, head["chain_id"], selected.read_seal, retain_blocks=False)
    chain, _ = history.advance(4, selected.tip_at(4))
    retained = state_head(chain)
    with TemporaryDirectory(prefix="released-workbench-") as folder:
        snapshot = Path(folder) / "input.zip"
        with archive.open("rb") as supplied:
            contents = supplied.read(300_000_000)
        if not 1 <= len(contents) < 300_000_000:
            raise ValueError("workbench exceeds its bounded package size")
        snapshot.write_bytes(contents)
        build = verify(snapshot)
        with ZipFile(snapshot) as bundle:
            bundle.extractall(folder)
        product = Path(folder) / BASE
        original = list(sys.path)
        sys.path[:0] = [str(product), str(product / "tests")]
        try:
            from bridge import frontier_capture as companion
            from test_frontier_capture import FrontierCaptureTests

            fixture = FrontierCaptureTests()
            try:
                fixture.setUp()
                request = fixture.request | {"agreement_json": json.dumps(terms), "salt": new_salt()}
                private = companion.prepare(fixture.service, request)
                proposal = prepare_handoff(chain, private)
            finally:
                fixture.doCleanups()
        finally:
            sys.path[:] = original
    body = proposal["payload"]
    if (proposal["actor"] != terms["worker"] or body["action"] != "job_submit"
            or body["input"]["job"] != private["native_job_id"] or body["input"]["evidence"] != private["evidence_commitment"]
            or set(proposal) != {"schema", "chain_id", "actor", "payload"} or state_head(chain) != retained):
        raise ValueError("released companion did not prepare the exact unsigned funded submission")
    return {"source": build["source"], "funded_native_head": retained, "native_job": private["native_job_id"],
            "handoff_action": body["action"], "signed": False, "submitted": False,
            "verification": "source-matched, separately funded native Job; authored local workshop fixture"}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("history", type=Path)
    parser.add_argument("--head", type=Path, required=True)
    args = parser.parse_args()
    print(canonical(exercise(args.archive, args.history, read_json(args.head))).decode())
