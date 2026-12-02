"""Certify and independently replay atomic Ω Asset sale and rollback evidence."""

from argparse import ArgumentParser
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native_sdk, omega_assets, omega_campaign, omega_commerce, proof_bundle
from sovereign_compute.batch_campaign import material

SELLER, BUYER = "sponsor-0", "worker-0"
PRICE = 37
PLAN = {"scope": "valueless reference, locally administered validators",
        "acceptance": ["same certified purchase commits the reviewed licence and exact payment",
                       "changed price is refused", "an active-licence conflict transfers no price",
                       "checkpoint and portable receipts reproduce from signed blocks"]}


@contextmanager
def committee(crypto, seats, keys, genesis, live):
    initial = StandardNativeLedger(genesis, crypto)
    if not live:
        fixture = SealingFixture(initial, seats, keys)
        def include(packet):
            fixture.include(packet)
            return fixture.seals[-1]
        yield lambda: fixture.ledger, include
        return
    with TemporaryDirectory() as scratch:
        with LiveNetwork(Path(scratch) / "nodes", initial, {seat: keys[seat] for seat in seats}, tls=True) as network:
            network.start(seats)

            def include(packet):
                response = submit(network.root / seats[0], packet, standard=True)
                if not response["accepted"]:
                    raise ValueError(response)
                return network.collect(network.ledger.height + 1, seats)
            yield lambda: network.ledger, include


def certify(path, *, live=False):
    (path / "seals").mkdir(mode=0o700, parents=True)
    wallet.write_json(path / "plan.json", PLAN)
    crypto, seats, keys, genesis = material()
    omega_campaign.policies(genesis)["native_compute"]["omega_commerce"] = omega_commerce.PROFILE
    wallet.write_json(path / "genesis.json", genesis)
    implementation = Path(omega_commerce.__file__)
    doc = {"schema": omega_assets.SCHEMA, "type": "software-instrument", "version": "commerce-v1",
           "rights": digest("omega-commerce-demo", "operate the explicitly reviewed verifier"),
           "implementation": omega_assets.artifact_commitment(implementation),
           "capabilities": ["verify-licence-settlement"]}
    wallet.write_json(path / "description.json", doc)
    wallet.write_json(path / "scope.json", {"transport": "four-mTLS-processes" if live else "local certified archive",
                                             "real_base_units": 0})
    with committee(crypto, seats, keys, genesis, live) as (chain, include):

        def certify_proposal(proposal):
            actor = proposal["actor"]
            body = chain().transaction("compute", actor, proposal["payload"], valid_for=1)
            packet = ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))
            height = chain().height + 1
            seal = include(packet)
            wallet.write_json(path / "seals" / f"{height:08d}.json", seal)
            return packet

        def prepare(actor, action, **values):
            return omega_assets.prepare(chain(), actor, action, 1, values)["proposal"]

        certify_proposal(prepare(SELLER, "register", description=doc))
        options = {"recipient": BUYER, "rights": ["operate"], "until": 30, "exclusive": False, "revocable": True,
                   "price": PRICE, "deadline": 20}
        certify_proposal(prepare(SELLER, "quote-licence", **options))
        exact = omega_assets.inspect(chain(), 1, doc, account=BUYER)["principal"]["paid_quote"]
        try:
            prepare(BUYER, "buy-licence", quote={**exact, "amount": PRICE - 1})
        except ValueError as error:
            if "signed price" not in str(error):
                raise
        else:
            raise AssertionError("a different price passed preflight")
        paid = certify_proposal(prepare(BUYER, "buy-licence", quote=exact))
        certify_proposal(prepare(BUYER, "operate", capability=1))
        certify_proposal(prepare(SELLER, "quote-licence", **options))
        newer = omega_assets.inspect(chain(), 1, doc, account=BUYER)["principal"]["paid_quote"]
        record = chain().state["compute"]["contracts"]["1"]
        trap = native_sdk.proposal(chain(), BUYER, omega_commerce.BUY,
            {"contract": 1, "code": record["code"], "epoch": 1,
             "buyer": chain().state["accounts"][BUYER]["compute_id"], **newer})
        reverted = certify_proposal(trap)
        pins = {"chain_id": chain().chain_id, "height": chain().height, "tip": chain().tip,
                "root": chain().state_commitment()}
        wallet.write_json(path / "pins.json", pins)
        wallet.write_json(path / "asset-proof.json", omega_assets.prove(chain(), 1, doc))
        for name, packet in (("paid", paid), ("reverted", reverted)):
            receipt = omega_commerce.purchase_receipt(chain(), packet)
            wallet.write_json(path / f"{name}-proof.json", receipt["proof"])
        manifest = state_pages.index(chain().state)
        wallet.write_json(path / "manifest.json", manifest)
        for commitment, page in zip(manifest["pages"], state_pages.contents(chain().state), strict=True):
            wallet.write_json(path / "pages" / (commitment.replace(":", "-") + ".json"), page)
    return verify(path, pins)


def verify(path, pins):
    history = proof_bundle.verified_history(path, pins)
    chain = history.ledger
    root = chain.state_commitment()
    paid = omega_commerce.verify_purchase(wallet.read_json(path / "paid-proof.json"), root)
    reverted = omega_commerce.verify_purchase(wallet.read_json(path / "reverted-proof.json"), root)
    view = omega_assets.verify(wallet.read_json(path / "asset-proof.json"), genesis=chain.genesis, pins=pins,
                               principal=chain.state["accounts"][BUYER]["compute_id"])
    if (paid["paid_test_units"], reverted["paid_test_units"], reverted["status"]) != (PRICE, 0, "reverted"):
        raise ValueError("signed receipt does not match exact settlement and rollback")
    if not view["principal"]["can_operate"] or view["principal"]["operation_sequence"] != 1:
        raise ValueError("certified purchase did not authorize the recorded operation")
    manifest = wallet.read_json(path / "manifest.json")
    restored = state_pages.restore(manifest, lambda key: wallet.read_json(path / "pages" / (key.replace(":", "-") + ".json")))
    if state_pages.root(manifest) != root or restored != chain.state:
        raise ValueError("authenticated checkpoint and historical replay disagree")
    return {"height": chain.height, "root": root, "paid_test_units": paid["paid_test_units"],
            "reverted_test_units": reverted["paid_test_units"], "restored_checkpoint": True,
            "reverted_fee": reverted["fee"], "real_base_units": 0}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "live", "verify"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = (verify(args.directory, wallet.read_json(args.directory / "pins.json")) if args.action == "verify"
              else certify(args.directory, live=args.action == "live"))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
