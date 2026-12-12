"""Keyless, offline, reordered proof delivery on the signed linked 2 x 49 TEST cut.

The original 415 to 420 physical rehearsal remains separate. This verifier has
no outage clock, site admission or witness signing authority.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from time import monotonic_ns, process_time_ns
from zipfile import ZipFile

from cryptogenesis import codec, ledger, native_federation as fed
from cryptogenesis.linked_receipt import read_many
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification import committee_rotation_campaign as c
from qualification.validation_transcendence import require

sys.path.insert(0, str(Path(__file__).resolve().parent))
import linked_federation as pilot
from linked_cost import save

ORIGINAL_SHA256 = "fb076f33d5bdb6395752a725ac0381e65e97a7777ec15bca0eda164d6d71ea4f"


def offline(archive, receipt):
    path, output = archive, receipt
    start, cpu = monotonic_ns(), process_time_ns()
    require(pilot.file_digest(path) == ORIGINAL_SHA256, "wrong pinned 2 x 49 cut")
    rejected, pending = [], []
    with ZipFile(path) as source:
        geneses = [codec.loads(source.read(f"genesis-{i}.json")) for i in (0,1)]
        index = RotatingFederationHistory(c.StandardNativeLedger(geneses[0]), receipt_budget=4)
        for genesis in geneses:
            index.add_source(genesis)
        blocks = {}
        for n, entry in enumerate(source.infolist()[2:]):
            require(entry.filename in (f"{n:05}-0.json", f"{n:05}-1.json"), "wrong causal order")
            i = int(entry.filename[6])
            block = codec.loads(source.read(entry))
            h = block["body"]["height"]
            if h <= 118:
                index.append(i, block)
            else:
                require((i,h) not in blocks, "duplicate object")
                blocks[i,h] = block
    chains = index._sources

    def view():
        return [c.checkpoint(chains[i]) for i in range(2)]

    def refuse(i, h, reason):
        before = view()
        try:
            index.append(i, blocks[i,h])
        except ledger.LedgerError as e:
            require(reason in str(e) and view() == before, "different refusal or changed head")
            rejected.append(dict(slot=i, height=h, refusal=str(e), heads=[x["height"] for x in before]))
        else:
            raise ValueError("unexpected acceptance")

    def observe():
        jobs = chains[0]._state["compute"]["jobs"]
        return read_many(index, [(0, name, job["route"]["funding"]) for name,job in jobs.items()])

    def locked():
        receipts = observe()
        require(len(receipts) == 2 and all(x["status"] == "pending" and x["payout_count"] == 0
                                          for x in receipts), "premature payout")
        pending.append(dict(heads=[x["height"] for x in view()], payouts=0,
                            ownership=fed.reconcile(chains.values(), index.registry)))

    require([x["height"] for x in view()] == [118,118] and len(blocks) == 16, "incomplete prefix")
    # Withhold the first source dispatch. The healthy pool must still be
    # able to commit the original local transfer while missing that proof.
    for h in range(119,123):
        index.append(0, blocks[0,h])
    parent = view()[0]
    index.append(1, blocks[1,119])
    require(view()[0] == parent and view()[1]["height"] == 119, "wrong local progression")
    refuse(1,120,"awaits its verified source checkpoint")
    for h in range(123,129):
        index.append(0,blocks[0,h])
    locked()
    require(pending[-1]["ownership"]["in_transit"] == 24, "wrong isolated transit")
    index.append(0,blocks[0,129])
    refuse(0,130,"awaits its verified source checkpoint")
    for h in (120,121):
        index.append(1,blocks[1,h])
        locked()
        refuse(1,h,"block does not extend the current head")
    for h in (130,131):
        index.append(0,blocks[0,h])
        refuse(0,h,"block does not extend the current head")
    outcome = pilot.verify([chains[0],chains[1]], index.registry)
    receipts = observe()
    require({x["job"]:(x["status"],x["payout_count"],x["amount"]) for x in receipts} ==
            {"paid-sort":("final",1,17), "declined-sort":("refunded",0,7)}, "changed entitlement")
    row = dict(archive_sha256=ORIGINAL_SHA256, live_credit=0, independent_witness=False,
               fault_clock_started=False, missing_source_parent=parent, refused=rejected,
               pending=pending, payout_receipts=receipts, **outcome)
    encoded = json.dumps(row, sort_keys=True, indent=2).encode()
    save(output,encoded)
    require(output.read_bytes() == encoded, "receipt readback mismatch")
    return dict(offline_wall_ns=monotonic_ns()-start, cpu_ns=process_time_ns()-cpu,
                receipt_sha256=pilot.file_digest(output), live_credit=0)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("receipt", type=Path)
    print(json.dumps(offline(**vars(parser.parse_args())), indent=2))
