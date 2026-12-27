"""Compute minimum additional public history for a pinned TEST observation.

This is a diagnostic on already authenticated histories, never a ledger
transition or a substitute for native replay and reconciliation.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Support:
    tips: tuple
    # (receiving history, local height, required history, required height)
    requirements: tuple

    @classmethod
    def from_verified(cls, histories):
        """Index the exact peer receipts in complete, verified block prefixes."""
        if not histories or any(not blocks for blocks in histories):
            raise ValueError("expected complete domain histories")
        index = {}
        for slot, blocks in enumerate(histories):
            chain = blocks[0]["body"]["chain_id"]
            if chain in index:
                raise ValueError("duplicate domain")
            index[chain] = slot
            for height, block in enumerate(blocks, 1):
                body = block["body"]
                if (body["chain_id"] != chain or type(body["height"]) is not int
                        or body["height"] != height):
                    raise ValueError("noncontiguous or mixed domain")
        edges = set()
        for i, blocks in enumerate(histories):
            for h, block in enumerate(blocks, 1):
                for tx in block["body"]["transactions"]:
                    body = tx["body"]
                    if body["kind"] not in ("domain_claim", "domain_cancel", "domain_settle", "domain_refund"):
                        continue
                    proof = body["payload"]["receipt"]["block"]["body"]
                    j, k = index.get(proof["chain_id"]), proof["height"]
                    if (j is None or j == i or type(k) is not int or not 1 <= k <= len(histories[j])
                            or histories[j][k-1]["body"] != proof):
                        raise ValueError("peer receipt does not match retained history")
                    edges.add((i, h, j, k))
        return cls(tuple(map(len, histories)), tuple(sorted(edges)))

    def required(self, observed):
        """Smallest coordinatewise extension closed under recorded dependencies."""
        if (type(observed) not in (list, tuple) or len(observed) != len(self.tips)
                or any(type(h) is not int or not 0 <= h <= top for h, top in zip(observed, self.tips))):
            raise ValueError("heights outside verified prefixes")
        heights = list(observed)
        # Every update is required in every compatible extension. Each
        # increase reaches a recorded target, so the process terminates.
        while True:
            changed = False
            for i, h, j, k in self.requirements:
                if heights[i] >= h and heights[j] < k:
                    heights[j] = k
                    changed = True
            if not changed:
                return tuple(heights)
