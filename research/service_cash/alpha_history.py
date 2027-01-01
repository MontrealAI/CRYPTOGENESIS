"""Read ALPHA #656 post-merge fixture 16067980889 through the local native TEST reader."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from cryptogenesis import codec, ledger, sdk
from cryptogenesis.research_storage import read_bounded
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory
from qualification.tokenogenesis.native_demo import KeylessCrypto
from sovereign_compute import frontier_capture
from .receipt import inspect_job, read_checkpoint


# GitHub Actions run 47835525732. Do not derive trust anchors from the proposed archive.
ARCHIVE = "ee35e60ae33db97c2d13b4f667a07bcb017357a8ccccb17c370070d5025ce1be"
CHECKPOINT = "e0d7250ebafbc3d47a68a3cd19a409341a9f2a071a54ed2d767dc9db68f4504c"
FLYWHEEL = "e76ee7013281a051c0eca069284edcd4d36782ee"
FOUNDATION = "8aa36391db8cadd0fc80e74527261f6de66e31f9"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(raw):
    require(sha256(raw).hexdigest() == ARCHIVE, "expected exact ALPHA #656 published TEST archive")
    with ZipFile(BytesIO(raw)) as package:
        def read(name):
            return codec.loads(package.read(name))

        def seal(height):
            return read(f"rc13/history/seals/{height:08d}.json")

        pin = read_checkpoint(package.read("selected-head.json"), CHECKPOINT)
        report = read("rc13/replay-report.json")
        require(read("sources.json")["flywheel"] == FLYWHEEL and report["foundation"]["source"] == FOUNDATION,
                "wrong fixture or foundation")
        certificate = package.read("rc13/harness-certificate.json")
        require(sha256(certificate).hexdigest() == report["harness_certificate_sha256"], "wrong certificate")
        origin = codec.loads(certificate)
        with closing(NativeHistory(read("rc13/history/genesis.json"), pin["chain_id"], seal,
                                   backend=KeylessCrypto())) as history:
            for height in range(1, pin["height"] + 1):
                chain, _ = history.advance(height, ledger.block_id(seal(height)["native_block"]["body"]))
                require(sdk.native_supply(chain)["total"] == "260544", "changed supply")
            head = state_head(chain)
            require(head == report["head"] == read("selected-head.json") and chain.height == 22, "wrong head")
            parent = frontier_capture.verify(history, head, FOUNDATION, origin)
            require(parent["job"] == report["harness_job"] and parent["accounting"]["paid"] == 11,
                    "wrong origin")
            orders = [inspect_job(chain, pin, parent["job"], origin["agreement"]["sponsor"], parent["agreement"])]
            require(orders[0]["paid_atoms"] == "11", "wrong initial payment")
            for row in report["successors"]:
                agreement = row["agreement"]
                require(agreement["source"] == FOUNDATION and agreement["chain_id"] == pin["chain_id"],
                        "wrong successor agreement")
                order = inspect_job(chain, pin, row["job"], agreement["sponsor"],
                                    frontier_capture.agreement_id(agreement))
                require(order["purchase"] == row["purchase"]["transaction"] and order["buyer"] == row["buyer"]
                        and order["sale_atoms"] == "12000" and order["evidence"] == row["opening"]
                        and order["reinvested_atoms"] == order["paid_atoms"] == "3200",
                        "wrong purchase or successor")
                deductions = ("reinvested_atoms", "unallocated_atoms", "seller_fee_atoms",
                              "other_expenses_atoms", "buyer_refund_atoms", "refund_reserve_atoms")
                require(sum(int(order[k]) for k in deductions) == int(order["sale_atoms"]), "sale imbalance")
                orders.append(order)
            require(len(orders) == 3 and len({row["purchase"] for row in orders[1:]}) == 2
                    and all(row["status"] == "settled" and row["escrow_atoms"] == "0"
                            and not row["phase_options_at_next_height"] and not row["retry"] for row in orders),
                    "expected three resolved Jobs and two distinct purchases")
            supply = sdk.native_supply(chain)
            require(supply == report["native_supply"] and supply["job_escrow"] == "0", "residual escrow")
            return dict(fixture=FLYWHEEL, foundation=FOUNDATION, archive_sha256=ARCHIVE,
                        scope="historical TEST only", receipts=orders, supply=supply, authority="NONE")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    print(codec.canonical(verify(read_bounded(parser.parse_args().artifact, 5_109_420))).decode())
