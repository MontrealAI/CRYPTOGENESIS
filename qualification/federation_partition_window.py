"""Collect and replay a common link-isolation window for the fixed TEST pools."""

from .validator_certificate_duties import _duties
from .validation_transcendence import require


def measure(folders, cut, start_ns, end_ns):
    """Record host retention times before opening the cross-domain relay."""
    return {
        "start_ns": start_ns,
        "end_ns": end_ns,
        "retained_ns": [
            [(folder / "seals" / f"{height:08}" / "manifest.json").stat().st_mtime_ns
             for height in range(1, checkpoint["height"] + 1)]
            for folder, checkpoint in zip(folders, cut["checkpoints"], strict=True)
        ],
    }


class PartitionWindow:
    """Count only duties present in independently verified certificate phases."""

    def __init__(self, observation, cut, domain_count):
        start = observation["start_ns"]
        end = observation["end_ns"]
        require(type(start) is int and type(end) is int and 0 < start < end,
                "invalid common partition window")
        times = observation["retained_ns"]
        require(len(times) == len(cut["checkpoints"]) == domain_count,
                "partition window does not cover every domain")
        for row, checkpoint in zip(times, cut["checkpoints"], strict=True):
            require(len(row) == checkpoint["height"] and row
                    and all(type(stamp) is int and start <= stamp < end for stamp in row)
                    and all(left < right for left, right in zip(row, row[1:])),
                    "certified cuts do not fit the common partition window")
        balances = cut["conservation"]
        require(balances["in_transit"] > 0 and balances["application_escrow"] == 0
                and balances["entitlements"]["pending"] > 0
                and all(balances["entitlements"][status] == 0
                        for status in ("claimed", "cancelled", "settled", "refunded")),
                "isolation cut moved cross-domain value or left local application escrow")
        self.start_ns, self.end_ns = start, end
        self.times = times
        self.eligible = [set() for _ in times]
        self.performed = [set() for _ in times]
        self.included = [set() for _ in times]
        self.jobs = [0] * domain_count
        self.payments = [0] * domain_count

    def observe(self, slot, parent, seal, block_id):
        """Observe after the caller has verified the entire seal against its parent."""
        height = parent.height + 1
        if height > len(self.times[slot]):
            return
        self.eligible[slot].update(parent._state["validators"])
        block = seal["native_block"]
        for duty in _duties(parent, seal, block_id):
            self.performed[slot].add(duty["validator"])
            if "application_certificate" in duty["proof_sha256"]:
                self.included[slot].add(duty["validator"])
        for entry in block["body"]["transactions"]:
            intent = entry["body"]
            self.jobs[slot] += (intent["kind"] == "compute" and intent["payload"]["action"] == "job_settle")
            self.payments[slot] += intent["kind"] == "transfer"

    def report(self):
        domains = []
        for slot, times in enumerate(self.times):
            require(self.jobs[slot] > 0 and self.payments[slot] > 0,
                    "a domain did not finalize both local work and payment during isolation")
            boundaries = [self.start_ns, *times, self.end_ns]
            max_gap = max(right - left for left, right in zip(boundaries, boundaries[1:]))
            domains.append({
                "slot": slot,
                "eligible": sorted(self.eligible[slot]),
                "performed": sorted(self.performed[slot]),
                "application_certificate_included": sorted(self.included[slot]),
                "finalized_blocks": len(times),
                "funded_jobs_settled": self.jobs[slot],
                "local_payments": self.payments[slot],
                "worst_retention_gap_ms": round(max_gap / 1_000_000),
            })
        return {"scope": "one TEST host, application relay isolation and runner-retained timestamps",
                "start_ns": self.start_ns, "end_ns": self.end_ns, "domains": domains,
                "distinct_duty_performers": sum(map(len, self.performed)),
                "all_rostered_performed": all(a and a == b for a, b in
                                              zip(self.eligible, self.performed, strict=True))}
