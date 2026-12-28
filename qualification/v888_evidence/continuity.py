"""Supplement #351 with reviewed, continuous interval records. Never authorize release."""
import json
from pathlib import Path
import sys
import time

from cryptography.exceptions import InvalidSignature
from inventory import pin, require
from verify_reviews import digest_file, progress, read_json, verify

WINDOW = 72 * 3600  # Historical #354 exercise only
LEGACY = "sovereign.test.observed-window.v1"
OBSERVED = "sovereign.test.observed-window.v2"
GATE = "operations.renewal"
LINKS = ("operations.custody", "operations.replacement", "operations.shutdown",
         "settlement.continuity", "settlement.independent", "node.finality")


def read_window(folder, inventory_sha, policy_file, policy_sha, now):
    # Require all 29 paired signatures. Re-bind every subsequently used input
    # to the signed bytes, including the relative order of the observations.
    result = verify(folder, inventory_sha, policy_file, policy_sha, now)
    return _intervals(folder, inventory_sha, policy_file, policy_sha, now, result)


def review_progress(folder, inventory_sha, policy_file, policy_sha, now):
    """Early diagnostics only. The full review above always requires 29 records."""
    result = progress(folder, inventory_sha, policy_file, policy_sha, now)
    require({GATE, *LINKS}.issubset(result["reviewed_records"]))
    return _intervals(folder, inventory_sha, policy_file, policy_sha, now, result)


def _intervals(folder, inventory_sha, policy_file, policy_sha, now, result):
    records = read_json(folder / "inventory.json", inventory_sha)["records"]
    def row(gate):
        return read_json(folder / (gate + ".json"), records[gate])
    renewal = row(GATE)
    review = read_json(folder / (GATE + ".review.json"), renewal["review"])
    policy = read_json(policy_file, policy_sha)
    window = read_json(folder / (GATE + ".artifact"), renewal["artifact"])
    require(set(window) == {"schema", "genesis", "build", "links", "intervals"})
    require(window["schema"] in (LEGACY, OBSERVED))
    require(all(window[k] == policy[k] for k in ("genesis", "build")))
    require(window["links"] == {k: row(k)["artifact"] for k in LINKS})
    spans = window["intervals"]
    require(type(spans) is list and spans)
    last = first = None
    seen = set()
    tip_heights = {}
    renewals = 0
    for segment in spans:
        require(type(segment) is dict and set(segment) == {
            "begin", "end", "from_height", "to_height", "from_tip", "to_tip",
            "renewals", "mac_offline", "ubuntu_offline", "exclusive_signer",
            "outage_seconds", "incremental_cents", "observation"})
        require(all(type(segment[k]) is int and segment[k] >= 0 for k in (
            "begin", "end", "from_height", "to_height", "renewals", "outage_seconds", "incremental_cents")))
        require(segment["outage_seconds"] == segment["incremental_cents"] == 0)
        require(all(segment[k] is True for k in ("mac_offline", "ubuntu_offline", "exclusive_signer")))
        require(policy["start"] <= segment["begin"] < segment["end"] <= review["issued"] <= now)
        require(segment["from_height"] <= segment["to_height"])
        for side in ("from", "to"):
            value = segment[side + "_tip"]
            require(type(value) is str and len(value.split(":")) == 2
                    and all(len(part) == 96 and set(part) <= set("0123456789abcdef")
                            and part != "0"*96 for part in value.split(":")))
            # The same block can span multiple intervals only at its own height.
            height = segment[side + "_height"]
            require(tip_heights.setdefault(value, height) == height)
        require((segment["from_height"] == segment["to_height"]) ==
                (segment["from_tip"] == segment["to_tip"]))
        if last is None:
            first = segment
        else:
            require(last["end"] == segment["begin"] and last["to_tip"] == segment["from_tip"]
                    and last["to_height"] == segment["from_height"])
        evidence = segment["observation"]
        require(pin(evidence) and evidence not in seen)
        digest_file(folder / (evidence + ".observation"), evidence)
        seen.add(evidence)
        renewals += segment["renewals"]
        last = segment
    # All seven signed trial cases cover the complete observation period.
    # Do not apply this to unrelated early records such as preregistration.
    for gate in LINKS:
        linked = read_json(folder / (gate + ".review.json"), row(gate)["review"])
        require(last["end"] <= linked["issued"])
    duration = last["end"] - first["begin"]
    if window["schema"] == LEGACY:
        require(duration >= WINDOW)
    require(renewals >= 2 and last["to_height"] > first["from_height"])
    result.update(window_schema=window["schema"], declared_seconds=duration, declared_renewals=renewals, observation_files=len(seen),
                  scope="review signatures, hashes and declared interval consistency only",
                  independent_custody="REQUIRES_EXTERNAL_CONFIRMATION", live_qualification="HOLD")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: continuity.py DIRECTORY INVENTORY_SHA256 POLICY POLICY_SHA256")
    try:
        print(json.dumps(read_window(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]),
                                     sys.argv[4], int(time.time()))))
    except (ValueError, OSError, RecursionError, InvalidSignature, TypeError, KeyError):
        sys.exit("HOLD | incomplete or inconsistent reviewed window")
