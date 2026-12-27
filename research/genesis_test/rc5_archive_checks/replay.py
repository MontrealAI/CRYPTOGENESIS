"""Read-only RC5 TEST replay across independent archive formats.

Run in the reviewed, installed observer. The only inputs are the original
public ZIPs, each named a<artifact-id>.zip in the selected directory.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import sys

from cryptogenesis.codec import loads
from cryptogenesis.ledger import LedgerError, block_id
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory

SOURCE = "d37e36e4130af21227073d7869d2114cdccaa4ed"
PINS = {
    17951399869: "142f097b73e69fcf9d5fcf025a6a6d764d8cd907010f79cd4716079558ef6d99",
    17952376028: "dbbe3b28b36bf8497ef269a1af795a2dfd05199cbd23d068146f7e53057cce1f",
    17950971963: "45c3474db60534d9838c8e592b904eb123d8be0ac5240395a6b0f68130d055b1",
    17951328721: "a9b2ce0ee4217fa1e42fd8053fcc61d252e922e36ac6fe2c5c4a164261161d1b",
    17950647544: "dbd41f42ff931dfe43105ee0e48325956b37ced27556ca0f34462b9bd2b49f28",
    17951340888: "0bd1c4848f9d6ef51bd1bc5532b8180fed4393e198f430da5aaa655d5d761476",
    17951052384: "c113e00a344ad4f74a34e7e2567bfb0751b5d2853e4603008c581efc39feabfe",
}


def check(ok, label):
    if not ok:
        raise ValueError(label)


@dataclass
class History:
    label: str
    chain: str
    genesis: dict
    seals: list
    tip: str
    expected: dict

    def block(self, height):
        return self.seals[height-1]["native_block"]

    def at(self, height):
        return self.chain if height == 0 else block_id(self.block(height)["body"])


def histories(root):
    for number, pin in PINS.items():
        with (root / f"a{number}.zip").open("rb") as stream:
            check(sha256(stream.read()).hexdigest() == pin, f"wrong delivery {number}")
            stream.seek(0)
            with ZipFile(stream) as z:
                check(len(z.namelist()) == len(set(z.namelist())), "duplicate archive entry")
                if "commit.txt" in z.namelist():
                    check(z.read("commit.txt").decode().strip() == SOURCE, "source mismatch")

                def read(name):
                    return loads(z.read(name))

                def rounds(prefix, n):
                    return [read(f"{prefix}/{h:08d}.json") for h in range(1, n+1)]

                if number in (17951399869, 17952376028):
                    for lane in ["", "sustained/"]:
                        mark = read(lane+"report.json")
                        check(mark["height"] == 14, "native height")
                        yield History(f"{mark['validators']} {lane or 'standard'}", mark["chain_id"],
                                      read(lane+"genesis/genesis.json"), rounds(lane+"seals", 14), mark["tip"], {})
                elif number == 17951340888:
                    for mode in ("bound", "portable"):
                        profile = read(mode+"/profile.json")
                        anchor = read(mode+"/checkpoint-15.json")["statement"]
                        row = read(mode+"/receipt.json")
                        check(anchor["height"] == 15 and anchor["chain_id"] == profile["chain_id"], "browser pin")
                        yield History(mode, profile["chain_id"], profile["genesis"], rounds(mode+"/rounds", 15),
                                      anchor["block_id"], {row["id"]: row["included_height"]})
                elif number == 17951052384:
                    # The outer transport contains 16 separately bounded JSON documents.
                    handoff = json.loads(z.read("actor-public.json"))
                    payload, wanted = handoff["payload"], handoff["expected"]
                    hints = wanted["pins"]
                    seals = [loads(raw.encode()) for raw in payload["seals"]]
                    check(hints["height"] == len(seals) == len(set(wanted["txids"])) == 16, "handoff count")
                    yield History("LIGHT", hints["chain"], loads(payload["profile"].encode())["genesis"],
                                  seals, hints["tip"], dict.fromkeys(wanted["txids"]))
                else:
                    report = read("journey/wallet-journey.json")
                    keys = ("funded", "transferred", "rotated", "recovery_prepared", "recovered")
                    check(report["height"] == 6, "desktop height")
                    yield History(str(number), report["source_chain"], read("journey/public/genesis.json"),
                                  rounds("journey/public/seals", 6), report["checkpoint"],
                                  {report[k]: i for i, k in enumerate(keys, 2)})


def exercise(rows):
    check(len(rows) == len({r.chain for r in rows}) == 10, "separate fixture chains")
    leaks, seen = [], set()
    for item in rows:
        # Keep H1 in a compact observer, then simulate invalid continuations.
        substitute = {}

        def fetch(h):
            value = substitute.get(h, item.seals[h-1])
            if value is None:
                raise FileNotFoundError("interrupted at the last block")
            return value

        history = NativeHistory(item.genesis, item.chain, fetch, retain_blocks=False)
        end = len(item.seals)
        try:
            delivered = []
            history.advance(1, item.at(1), apply=delivered.append)
            saved = history.ledger.state_commitment()

            def refuse(target, tip, error):
                try:
                    history.advance(target, tip, apply=leaks.append)
                except error:
                    pass
                else:
                    raise AssertionError("unexpected observer acceptance")
                check(not leaks and history.ledger.height == len(history.blocks) == 1
                      and history.tip_at(1) == history.ledger.tip == item.at(1)
                      and history.ledger.state_commitment() == saved, "partial state or callback leak")

            for peer in rows:
                if peer is not item:
                    substitute[3] = peer.seals[2]
                    refuse(3, item.at(3), LedgerError)
            substitute.clear()
            substitute[end] = None
            refuse(end, item.tip, FileNotFoundError)
            substitute.clear()
            refuse(end, item.at(end-1), LedgerError)
            ledger, _ = history.advance(end, item.tip, apply=delivered.append)
            check(delivered == [item.block(h) for h in range(1, end+1)], "ordered recovery")
            check(ledger.tip == item.tip and ledger.height == end, "final tip")
            found = {}
            for block in delivered:
                for tx in block["body"]["transactions"]:
                    identity = transaction_id(tx)
                    check(identity not in seen, "repeated transaction")
                    seen.add(identity)
                    found[identity] = block["body"]["height"]
            for identity, height in item.expected.items():
                check(identity in found and (height is None or found[identity] == height), "wrong receipt")
            history.advance(end, item.tip, apply=leaks.append)
            check(not leaks, "duplicate callback after replay")
            print(f"PASS {item.label} through H{end} with {len(found)} unique operations")
        finally:
            history.close()
    print(json.dumps(dict(source=SOURCE, histories=len(rows), blocks=sum(len(r.seals) for r in rows),
                          operations=len(seen), mixed_refused=len(rows)*(len(rows)-1),
                          interruptions=len(rows), incorrect_tips=len(rows), partial_or_repeated=len(leaks),
                          authority="NONE", live=False), sort_keys=True))


if __name__ == "__main__":
    exercise(list(histories(Path(sys.argv[1]))))
