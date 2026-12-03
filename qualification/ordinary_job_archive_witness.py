"""Independently exercise the witness, time and byte-meter boundaries of a terminal Job checkpoint."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path

from cryptogenesis import state_pages, wallet
from cryptogenesis.codec import canonical, digest
from qualification.checkpoint_sync import page_name, restore_ledger, state_head
from qualification.ordinary_job_archive import negative, require
from qualification.unified_network import StandardCrypto
from sovereign_compute import ordinary_job_archive as archive


def verify(directory, pins, backend):
    folder = directory / "terminal"
    genesis = wallet.read_json(folder / "genesis.json")
    manifest = wallet.read_json(folder / "checkpoint/manifest.json")
    bundle = wallet.read_json(folder / "witness-checkpoint.json")
    policy = wallet.read_json(folder / "witness-policy.json")
    clock = pins["witness"]
    head = pins["profiles"]["terminal"][str(clock["height"])]
    def page(key):
        return wallet.read_json(folder / "checkpoint/pages" / page_name(key))
    def recover(evidence=bundle, *, at=clock["at_unix"], floor=head["height"], pin=clock["policy"]):
        recovered, _ = restore_ledger(genesis, head["chain_id"], policy, pin, evidence, manifest, page,
                                      at_unix=at, minimum_height=floor, backend=backend)
        return state_head(recovered)
    require(recover() == head, "expected complete unmodified witness checkpoint")
    signed = sorted(bundle["approvals"])
    absent = sorted(set(policy["witnesses"]) - set(signed))
    require(len(signed) == policy["witness_threshold"] == 2 and len(absent) == 1, "unexpected witness topology")
    withheld, relabelled = deepcopy(bundle), deepcopy(bundle)
    del withheld["approvals"][signed[0]]
    relabelled["approvals"][absent[0]] = relabelled["approvals"].pop(signed[0])
    understated = deepcopy(manifest["index"])
    understated[archive.BYTES] -= 1
    reasons = {
        "one_valid_share_withheld": negative(lambda: recover(withheld)),
        "valid_share_relabelled_to_absent_witness": negative(lambda: recover(relabelled)),
        "expired_witness_statement": negative(lambda: recover(at=bundle["statement"]["valid_until"] + 1)),
        "stale_relative_to_retained_floor": negative(lambda: recover(floor=head["height"] + 1)),
        "substituted_policy_pin": negative(lambda: recover(pin=digest("substituted-terminal-policy", 1))),
        "underreported_bytes_with_all_authentic_pages": negative(lambda: state_pages.restore(understated, page)),
    }
    require("bytes" in reasons["underreported_bytes_with_all_authentic_pages"], "wrong cause for the byte count refusal")
    return {"schema": "sovereign.ordinary-job-archive-witness-controls.v1", "head": head,
            "policy": clock["policy"], "observed_at": clock["at_unix"], "witnesses": sorted(policy["witnesses"]),
            "signed": signed, "threshold": 2, "negatives": reasons, "positive": "exact pinned checkpoint restored"}


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--pins", type=Path, required=True)
    ap.add_argument("--libcrypto", required=True)
    args = ap.parse_args()
    print(canonical(verify(args.directory, wallet.read_json(args.pins),
                           StandardCrypto(memory_library=args.libcrypto))).decode())


if __name__ == "__main__":
    main()
