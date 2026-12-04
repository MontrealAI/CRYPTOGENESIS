"""Exercise a worker's authorized cancellation on a newly generated, separate native control chain."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis import wallet, ledger
from qualification.civilization_native import (
    Campaign,
    campaign_lock,
    fund,
    publish,
    require,
    sha,
)
from qualification.civilization_native_verify import check
from sovereign_compute import frontier_capture as capture


def run(mission_path, public, custody, anchors):
    source = wallet.read_json(mission_path)
    adverse = next(
        item for item in source["terms"]["entitlements"] if item["stage"] == "FC-X"
    )
    charter = {
        **source,
        "opportunity": "voluntary-cancellation-control",
        "terms": {**source["terms"], "entitlements": [adverse]},
        "control": {
            "separate_genesis": True,
            "purpose": "The enrolled worker prospectively declines the unused order. No task is constructed, evaluated, purchased or rewarded on this control chain.",
            "main_mission_sha256": sha(mission_path.read_bytes()),
        },
    }
    study = public / "cancellation-mission.json"
    publish(study, charter)
    entry = anchors / "funded.json"
    terminal = anchors / "cancelled.json"
    opening = fund(public, custody, study, entry)
    with campaign_lock(public, custody):
        c = Campaign(public, custody)
        terms = wallet.read_json(public / "charter.json")["agreements"][
            adverse["label"]
        ]
        cancelled = c.performed("fc-x-cancel") or c.certify(
            "fc-x-cancel", capture.prepare(c.chain, terms, "cancel")
        )
        require(
            cancelled["account_deltas"][adverse["sponsor"]] == adverse["amount"]
            and cancelled["signer"] == adverse["worker"],
            "Canceled native principal did not return to sponsor",
        )
        refusals = {}
        for next_phase in ("settle", "refund", "cancel"):
            try:
                capture.prepare(c.chain, terms, next_phase)
            except ledger.LedgerError as failure:
                refusals[next_phase] = str(failure)
            else:
                raise ValueError(
                    "Already resolved worker cancellation permits another disposition"
                )
        publish(terminal, cancelled["head"])
        tip = c.chain.tip
    verification = check(public, entry, terminal)
    report = {
        "schema": "sovereign.civilization.voluntary-cancellation-control.v1",
        "separate_native_genesis": opening["head"]["chain_id"],
        "funded": opening["total_initial_escrow"],
        "cancelled_height": cancelled["height"],
        "cancelled_transaction": cancelled["transaction"],
        "worker_paid_fee": cancelled["fee"],
        "sponsor_recovered": adverse["amount"],
        "worker_award": 0,
        "native_refusals": refusals,
        "held_terminal_tip": tip,
        "public_verification": verification,
    }
    publish(public / "cancellation-result.json", report)
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("contract", "campaign", "custody", "anchors"):
        parser.add_argument("--" + name, type=Path, required=True)
    opts = parser.parse_args()
    result = run(opts.contract, opts.campaign, opts.custody, opts.anchors)
    print(result["cancelled_transaction"], result["sponsor_recovered"])


if __name__ == "__main__":
    main()
