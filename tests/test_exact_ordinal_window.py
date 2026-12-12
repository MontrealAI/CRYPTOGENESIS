"""Check the registered window against installed ordinal selection. No keys,
genesis, signing, validator dispatch, live draw or qualification authority.
"""
from hashlib import sha256
from unittest import TestCase

from cryptogenesis import codec, native_committee_handoff as election
from cryptogenesis.validator_registry import committee_ordinals
from qualification.committee_rotation_campaign import draw_size
from scripts.scale_test.local_scale_evidence import record_bytes


class WindowGeometry(TestCase):
    def test_outgoing_ordinal_coverage_and_forecast_encoding(self):
        for n, epochs, expected, terminal in ((256, 160, 1578, 831), (512, 160, 1578, 1343),
                                              (1024, 207, 2048, 2461), (2048, 412, 4098, 4919),
                                              (4096, 822, 8198, 9835)):
            with self.subTest(n=n):
                roles = sorted(f"seat-{i}" for i in range(n))
                chain = codec.digest("fixture-chain", n)
                registry = {"count": n, "root": codec.digest("fixture-root", n)}
                outgoing = (0, 1, 2, 3)
                priority = ()
                rotations = []
                seen = set()
                duties = 0
                for epoch in range(1, epochs+1):
                    # The incoming committee does no work until the following
                    # epoch. Never count any members of the final draw here.
                    if epoch >= 3:
                        seen.update(outgoing)
                        duties += 2*len(outgoing)
                    if epoch == epochs-1 and n >= 1024:
                        self.assertLess(len(seen), n)
                    ranks = committee_ordinals(
                        registry, draw_size(epoch, 5), chain_id=chain,
                        parent=codec.digest("fixture-parent", [n, epoch]),
                        policy=election.SINGLE_POOL_COVERAGE, epoch=epoch,
                        seed=sha256(f"offline-ordinal-control/{n}/{epoch}".encode()).hexdigest(),
                        excluded=outgoing if epoch == 2 else (), priority=priority)
                    if epoch == 2:
                        self.assertTrue(set(outgoing).isdisjoint(ranks))
                        priority = tuple(range(n))
                    if priority:
                        remaining = tuple(i for i in priority if i not in ranks)
                        self.assertEqual(len(remaining), max(0, len(priority)-len(ranks)))
                        priority = remaining
                    rotations.append(dict(epoch=epoch, outgoing=[roles[i] for i in outgoing],
                                          incoming=[roles[i] for i in ranks],
                                          height=2*n + ({1: -6, 2: -3}.get(epoch, 2*(epoch-2))),
                                          tip=codec.digest("fixture-tip", [n, epoch])))
                    outgoing = ranks
                self.assertEqual(seen, set(range(n)))
                self.assertEqual(duties, expected)
                self.assertEqual(rotations[-1]["height"] + 3, terminal)
                doc = dict(scope="unsigned ordinal encoding test only", eligible=roles, missing=[],
                           rotations=rotations)
                raw = record_bytes("rotation-preflight.json", doc, n, epochs, terminal)
                if n <= 2048:
                    self.assertEqual(raw, codec.canonical(doc) + b"\n")
                else:
                    with self.assertRaises(codec.CodecError):
                        codec.canonical(doc)
