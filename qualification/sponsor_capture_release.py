"""Certify and independently replay the sponsor-bound Frontier Capture release evidence."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from cryptogenesis.frontier_adapter import PINS
from cryptogenesis.wallet import read_json
from qualification import frontier_capture_campaign as campaign
from qualification import frontier_checkout
from qualification.published_rc_download import PREDECESSOR, predecessor_pins
from qualification.published_rc_replay import anchored, check, checksum, extract, verify_installed_certificates
from sovereign_compute import frontier_capture, native_jobs


RC5_SOURCE = "2804e9019a705b4ba2ef26cc6242256f7c985040"
RC5_ARCHIVE = "11950ba58dcc230bab2d20d1b5a4524ebf806cbb7eed7050442f5fbd0abb814f"
# Frontier Capture head from main-push run 47042889102, immutable producer artifact 15689963891.
RC5_HEAD = "5cfe31f5db90fe9f44a711fef590290b7dab6c1f7ce30bda74b55fd195cf9ddb"
RC5_PIN = Path(__file__).with_name("populated-capture-head.json")
ASSET = "sponsor-bound-frontier-capture.zip"
EXPECTED_REWARDS = {"FC-D": "settled", "FC-I": "settled", "FC-C": "settled", "FC-S": "refunded"}
EXPECTED_ACCOUNTING = {"principal": 36, "paid": 31, "refunded": 5, "reserved": 0,
                       "native_fees_outside_principal": 3724, "conserved_native_supply": "260000"}


def write(path, value):
    with path.open("x", encoding="utf-8") as dest:
        json.dump(value, dest, indent=2, sort_keys=True)
        dest.write("\n")


def check_capture(directory, head, report, expected_source, *, bound):
    check(report["source"] == expected_source and report["head"] == head and head["height"] == 25
          and report["financial_authority"] is False and report["rewards"] == EXPECTED_REWARDS
          and report["accounting"] == EXPECTED_ACCOUNTING, "capture source, outcomes or custody differ")
    licence = report["licence"]
    check((licence["owner"], licence["operator"], licence["paid_test_units"], licence["qualification"]) ==
          ("worker-0", "sponsor-2", 7, "exact-settled-job"), "capture operating licence differs")
    profile = read_json(directory / "genesis.json")["native_compute"].get(native_jobs.BOUND_FIELD)
    route = frontier_capture.BOUND_ROUTE if bound else frontier_capture.ROUTE
    check(profile == (native_jobs.BOUND_PROFILE if bound else None), "wrong capture genesis Job profile")
    agreements = read_json(directory / "charter.json")["agreements"]
    check(set(agreements) == set(EXPECTED_REWARDS) and all(a["route"] == route and a["source"] == expected_source
          and a["reward_class"] == reward for reward, a in agreements.items()), "capture charter funding route differs")
    return {reward: frontier_capture.job_id(agreement) for reward, agreement in agreements.items()}


def certify(directory, harness, retained, source):
    frontier_checkout.verify(harness)
    report = campaign.certify(directory, harness, sponsor_bound=True)
    check_capture(directory, read_json(directory / "head.json"), report, source, bound=True)
    for name in PINS:
        target = directory / "harness" / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(harness / name, target)
    for name in ("LICENSE", "NOTICE"):
        if subprocess.check_output(["git", "-C", str(harness), "ls-tree", "--name-only", "HEAD", name]):
            (directory / "harness" / name).write_bytes(
                subprocess.check_output(["git", "-C", str(harness), "show", "HEAD:" + name]))
    retained.parent.mkdir(exist_ok=True, parents=True)
    with retained.open("xb") as target:
        target.write((directory / "head.json").read_bytes())
    (directory / "source.txt").write_text(source + "\n", encoding="ascii")
    write(directory / "verification.json", report)


def check_job_receipts(receipts, ids):
    check({reward: receipt["job"] for reward, receipt in receipts["receipts"].items()} == ids,
          "installed wallet receipt Job IDs differ from the independently derived charter slots")


def verify_rc6_receipts(archive, retained, wheel, work, pins):
    check(checksum(archive) == pins["archive_sha256"] and checksum(retained) == pins["checkpoint_sha256"],
          "RC.6 history or checkpoint differs from the frozen original producer")
    work.mkdir()
    capture = extract(archive, work / "history", pins["source"])
    head = anchored(retained, capture / "head.json")
    report = read_json(capture / "verification.json")
    jobs = check_capture(capture, head, report, pins["source"], bound=False)
    verified = verify_installed_certificates(wheel, capture, retained, report, work / "rc6-wallet")
    check_job_receipts(verified, jobs)
    return verified


def verify_predecessor(inputs, wheel, work, source):
    pins = predecessor_pins(source)
    acquisition = read_json(inputs / "acquisition.json")
    check((acquisition["tag"], acquisition["source"], acquisition["archive_sha256"], acquisition["checkpoint_sha256"])
          == (PREDECESSOR, pins["source"], pins["archive_sha256"], pins["checkpoint_sha256"])
          and acquisition["immutable"] is True and acquisition["attestation_verified"] is True,
          "RC.6 inputs differ from the authenticated predecessor release")
    verified = verify_rc6_receipts(inputs / "frontier-capture.zip", inputs / "frontier-capture-head.json", wheel, work, pins)
    return {"acquisition": acquisition, "installed_wallet": verified}


def verify(directory, retained, wheel, rc5_archive, work, source):
    """Authenticate both histories, their terminal states, and all eight individual wallet receipts offline."""
    work.mkdir()
    check((directory / "source.txt").read_text("ascii").strip() == source, "wrong sponsor evidence source")
    head = anchored(retained, directory / "head.json")
    current = campaign.verify(directory, directory / "harness", head)
    check(current == read_json(directory / "verification.json"), "sponsor capture differs from cold replay")
    current_ids = check_capture(directory, head, current, source, bound=True)
    restored = campaign.recover(directory, head, work / "restored-observer")
    check(restored == head, "sponsor capture recovery differs from the retained checkpoint")
    current_receipts = verify_installed_certificates(wheel, directory, retained, current, work / "current-wallet")
    check_job_receipts(current_receipts, current_ids)

    check(checksum(rc5_archive) == RC5_ARCHIVE and checksum(RC5_PIN) == RC5_HEAD,
          "historical RC.5 release or independently retained producer head differs")
    legacy = extract(rc5_archive, work / "rc5", RC5_SOURCE)
    old_head = anchored(RC5_PIN, legacy / "head.json")
    history = read_json(legacy / "verification.json")
    old_ids = check_capture(legacy, old_head, history, RC5_SOURCE, bound=False)
    original = verify_installed_certificates(wheel, legacy, RC5_PIN, history, work / "rc5-wallet", reconstruct_rc5=True)
    check_job_receipts(original, old_ids)
    return {"schema": "sovereign.rc.sponsor-bound-capture-replay.v1", "source": source, "financial_authority": False,
            "capture": {"report": current, "checkpoint_sha256": checksum(retained), "restored_head": restored,
                        "installed_wallet": current_receipts},
            "rc5": {"source": RC5_SOURCE, "archive_sha256": RC5_ARCHIVE, "checkpoint_sha256": RC5_HEAD,
                    "producer_run": 47042889102, "producer_head_artifact": 15689963891,
                    "refund_basis": "signed RC.5 commission and refund transactions", "installed_wallet": original}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("certify", "verify"):
        cmd = subs.add_parser(action)
        cmd.add_argument("directory", type=Path)
        cmd.add_argument("--head", type=Path, required=True)
        cmd.add_argument("--source", required=True)
        if action == "certify":
            cmd.add_argument("--harness", type=Path, required=True)
        else:
            for name in ("wheel", "rc5-archive", "work", "receipt"):
                cmd.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    if args.action == "certify":
        certify(args.directory.resolve(), args.harness.resolve(), args.head.resolve(), args.source)
    else:
        result = verify(args.directory.resolve(), args.head.resolve(), args.wheel.resolve(),
                        args.rc5_archive.resolve(), args.work.resolve(), args.source)
        write(args.receipt, result)


if __name__ == "__main__":
    main()
