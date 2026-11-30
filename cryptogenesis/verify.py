"""Verify recorded GENESIS certificates offline against their pinned genesis."""

import argparse
from pathlib import Path

from . import codec, crypto, testnet
from .consensus import Protocol


def replay(genesis, certificates):
    protocol = Protocol(genesis)
    head = protocol.chain
    state = protocol.initial
    for height, certificate in enumerate(certificates, start=1):
        state = protocol.validate_certificate(height, head, state, certificate)
        head = codec.digest(certificate["block"])
    return head, state


def verify_report(report):
    scenarios = report["scenarios"]
    if len(scenarios) != len(crypto.ALGORITHMS) or {x["family"] for x in scenarios} != set(crypto.ALGORITHMS):
        raise ValueError("expected one public chain for each GENESIS family")
    for item in scenarios:
        public = item["public_evidence"]
        head, state = replay(public["genesis"], public["certificates"])
        if head != public["final_head"] or state != public["final_state"]:
            raise ValueError("recorded final state or block commitment does not match authenticated replay")
        initial = Protocol(public["genesis"]).initial
        operations = [entry["block"]["transaction"]["body"]["kind"] for entry in public["certificates"]]
        if (state["retired"] != [item["family"]] or state["epoch"] != 1
                or operations != ["transfer", "set_recovery", "retire", "recover", "transfer"]):
            raise ValueError("unexpected retirement history")
        if sum(a["balance"] for a in state["accounts"].values()) != initial["issued"]:
            raise ValueError("asset conservation failed")
    return len(scenarios)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", nargs="?", type=Path, default=Path(".genesis/survival.json"))
    args = parser.parse_args()
    count = verify_report(testnet.read(args.report))
    print(f"Authenticated all certificates and state transitions for {count} isolated chains.")
    print("Re-run the experiment to reproduce live rejections and follower catch-up.")


if __name__ == "__main__":
    main()
