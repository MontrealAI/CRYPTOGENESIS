"""Synthetic endpoint transcripts only, no protocol or measured credit."""
import json
import unittest
from unittest.mock import patch

from ethereum import RUNGS, audit, beacon_header_root, bitset, collect, sha


def word(value, length=32):
    return "0x" + value.to_bytes(length, "big").hex()


def fixture(n=7):
    # E=3 spans [96,128). Observe both checkpoint commitments and blocks
    # for the entire subsequent epoch to count delayed inclusions.
    pub = [word(i+1, 48) for i in range(n)]
    rows = [dict(index=str(i), status="active_ongoing", validator=dict(
        pubkey=k, effective_balance="32000000000", slashed=False)) for i, k in enumerate(pub)]
    deposit = "".join(k[2:] + ":01" + "00"*11 + "ab"*20 + ":32000000000\n" for k in pub)
    ident = dict(active=n, network=184184, peers=0,
                 pins={"files": {"validators.txt": sha(deposit.encode())}})
    committees, proposers, blocks = [], [], []
    for s in range(64, 161):
        b = dict(slot=s, proposer=s % n, parent=blocks[-1]["root"] if blocks else word(63),
                 beacon_state=word(s+10), body=word(s+1), execution=word(s), previous=word(s-1),
                 height=s, state=word(42), receipts=word(11), attestations=[], sync="0x"+"ff"*64)
        b["root"] = beacon_header_root(b)
        blocks.append(b)
        if 96 <= s < 128:
            indices = list(range((s-96)*n//32, (s-95)*n//32))
            committees.append(dict(slot=str(s), index="0", validators=list(map(str, indices))))
            proposers.append(dict(slot=str(s), validator_index=str(s % n), pubkey=pub[s % n]))
    for c in committees:
        size = len(c["validators"])
        if size:
            s = int(c["slot"])
            att = {"data": dict(slot=str(s), index="0", target={"epoch": "3"}),
                   "committee_bits": "0x0100000000000000",
                   "aggregation_bits": word((2 << size)-1, 1)}
            # Duplicate evidence for the same bit and alternate inclusion height.
            for delta in (1, 2):
                blocks[s+delta-64]["attestations"].append(att)

    def gate(b, head):
        cp = dict(epoch=b["slot"]//32, slot=b["slot"], root=b["root"], height=b["height"],
                  execution_hash=b["execution"], state_root=b["state"], receipts_root=b["receipts"],
                  head_slot=head)
        return dict(identity=ident, checkpoint=cp)
    return dict(n=n, epoch=3, pre=gate(blocks[0], 95), post=gate(blocks[-1], 224),
                roster=rows, committees=committees, proposers=proposers, sync=[j % n for j in range(512)],
                dependent_root=blocks[31]["root"], blocks=blocks[::-1])


class TestEthereum(unittest.TestCase):
    def test_whole_ladder(self):
        for n in RUNGS:
            with self.subTest(n=n):
                result = audit(fixture(n))
                self.assertEqual(result["empty_attester_slots"], max(0, 32-n))
                self.assertFalse(result["score_eligible"])
                for role, count in [("sync", 32*n), ("propose", 32), ("attest", n)]:
                    row = result["duties"][role]
                    self.assertEqual(row["assigned"], count)
                    self.assertEqual(row["performed"], count)
                    self.assertEqual(row["included"], count)
                    self.assertEqual(row["missed"], 0)

    def test_no_inclusion_is_unknown_performance(self):
        data = fixture()
        for block in data["blocks"]:
            block["attestations"] = []
        result = audit(data)["duties"]["attest"]
        self.assertIsNone(result["missed"])
        self.assertIsNone(result["performed"])
        self.assertEqual(result["missed_upper_bound"], 7)
        self.assertEqual(result["included"], 0)

    def test_invalid_evidence(self):
        for target, path, value in [
            ("pre", ("checkpoint", "head_slot"), 96),
            ("post", ("checkpoint", "epoch"), 4),
            ("post", ("checkpoint", "state_root"), word(58)),
            ("blocks", (41, "body"), word(57)),
            ("blocks", (0, "height"), 999),
            ("blocks", (10, "previous"), word(75)),
            ("committees", (-1, "validators"), ["1"]),
            ("sync", (), [0]*511),
            ("roster", (0, "validator", "slashed"), True),
            ("proposers", (0, "slot"), "111"),
            ("dependent_root", (), word(19)),
        ]:
            with self.subTest(field=target, path=path):
                data = fixture()
                parent = data
                full_path = (target, *path)
                for part in full_path[:-1]:
                    parent = parent[part]
                parent[full_path[-1]] = value
                with self.assertRaises(ValueError):
                    audit(data)

    def test_loopback_collector(self):
        data = fixture()
        data["pre"]["identity"]["genesis"] = {"genesis_time": "1234"}
        replies = {
            "v1/beacon/genesis": {"data": data["pre"]["identity"]["genesis"]},
            "v1/validator/duties/proposer/3": dict(data=data["proposers"],
                dependent_root=data["dependent_root"], execution_optimistic=False),
        }

        def finalized(item):
            return dict(data=item, finalized=True, execution_optimistic=False, version="fulu")

        base = "v1/beacon/states/96/"
        replies[base + "validators"] = finalized(data["roster"])
        replies[base + "committees"] = finalized(data["committees"])
        replies[base + "sync_committees"] = finalized({"validators": data["sync"]})
        for b in data["blocks"]:
            h = dict(slot=str(b["slot"]), proposer_index=str(b["proposer"]),
                     parent_root=b["parent"], state_root=b["beacon_state"])
            replies["v1/beacon/headers/" + b["root"]] = finalized(
                dict(canonical=True, root=b["root"], header={"message": dict(h, body_root=b["body"])}))
            msg = dict(h, body=dict(attestations=b["attestations"],
                sync_aggregate={"sync_committee_bits": b["sync"]},
                execution_payload=dict(block_hash=b["execution"], parent_hash=b["previous"],
                    state_root=b["state"], receipts_root=b["receipts"], block_number=str(b["height"]))))
            replies["v2/beacon/blocks/" + b["root"]] = finalized(dict(message=msg))

        class Client:
            status = 200

            def request(self, method, path, headers):
                self.item = replies[path.removeprefix("/eth/")]

            def getresponse(self):
                return self

            def read(self):
                return json.dumps(self.item).encode()

            def close(self):
                pass

        with patch("socket.if_nameindex", return_value=[(1, "lo")]), patch(
                "ethereum.http.client.HTTPConnection", return_value=Client()):
            actual = collect(7, 3, data["pre"], data["post"])
            self.assertEqual(actual, data)
            self.assertEqual(audit(actual), audit(data))
            replies[base + "validators"]["execution_optimistic"] = True
            with self.assertRaises(ValueError):
                collect(7, 3, data["pre"], data["post"])
        with patch("socket.if_nameindex", return_value=[(1, "lo"), (2, "eth0")]):
            with self.assertRaisesRegex(ValueError, "loopback only"):
                collect(7, 3, data["pre"], data["post"])

    def test_bitlist(self):
        self.assertEqual(bitset("0x0101", 8, True), [0])
        for value in ("0x01", "0x0001", "0x0a", "0x00"):
            with self.assertRaises(ValueError):
                bitset(value, 2, True)


if __name__ == "__main__":
    unittest.main()
