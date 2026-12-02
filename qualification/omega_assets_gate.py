"""Create and replay an exact cross-platform Ω Asset contract control."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis import ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import omega_assets, omega_campaign, proof_bundle
from sovereign_compute.batch_campaign import material


def certify(path):
    path.mkdir(mode=0o700)
    (path / "seals").mkdir()
    crypto, validators, keys, genesis = material()
    chain = StandardNativeLedger(omega_campaign.policies(genesis), crypto)
    fixture = SealingFixture(chain, validators, keys)
    wallet.write_json(path / "genesis.json", genesis)
    origin = "sponsor-0"
    worker = "worker-0"
    acquirer = "sponsor-1"
    document = {"schema": omega_assets.SCHEMA, "type": "test-instrument", "version": "v1",
                "implementation": digest("omega-control-v1", "template control"),
                "rights": digest("omega-control-v1", "revocable usage scope")}

    def include(who, action, **fields):
        proposal = omega_assets.prepare(fixture.ledger, who, action, 1, fields)["proposal"]
        body = fixture.ledger.transaction("compute", who, proposal["payload"], valid_for=1)
        fixture.include(ledger.envelope(body, wallet.sign_message(crypto, keys[who], ledger.tx_message(body))))
        wallet.write_json(path / "seals" / f"{fixture.ledger.height:08d}.json", fixture.seals[-1])

    include(origin, "register", description=document)
    include(origin, "offer-licence", recipient=worker, rights=["operate"], until=20, exclusive=False, revocable=True)
    view = omega_assets.inspect(fixture.ledger, 1, document, account=worker)
    include(worker, "accept-licence", exact_terms=view["principal"]["offer_terms"])
    include(worker, "operate", capability=1)
    include(origin, "offer-transfer", recipient=acquirer)
    include(acquirer, "acquire")
    assert omega_assets.inspect(fixture.ledger, 1, document, account=worker)["principal"]["can_operate"]
    include(acquirer, "revoke-licence", recipient=worker)
    pins = {"chain_id": fixture.ledger.chain_id, "height": fixture.ledger.height,
            "tip": fixture.ledger.tip, "root": fixture.ledger.state_commitment()}
    wallet.write_json(path / "pins.json", pins)
    wallet.write_json(path / "proof.json", omega_assets.prove(fixture.ledger, 1, document))
    manifest = state_pages.index(fixture.ledger.state)
    wallet.write_json(path / "manifest.json", manifest)
    for commitment, page in zip(manifest["pages"], state_pages.contents(fixture.ledger.state), strict=True):
        target = path / "pages" / (commitment.replace(":", "-") + ".json")
        if not target.exists():
            wallet.write_json(target, page)
    return verify(path, pins)


def verify(directory, pins):
    ledger = proof_bundle.load_history(directory, pins)
    proof = omega_assets.verify(wallet.read_json(directory / "proof.json"), genesis=ledger.genesis, pins=pins,
                                principal=ledger.state["accounts"]["worker-0"]["compute_id"])
    if (proof["owner_id"] != ledger.state["accounts"]["sponsor-1"]["compute_id"]
            or proof["principal"]["can_operate"] or proof["principal"]["operation_sequence"] != 1):
        raise ValueError("transfer or revocation differs from its certified record")
    manifest = wallet.read_json(directory / "manifest.json")
    if state_pages.root(manifest) != pins["root"]:
        raise ValueError("checkpoint manifest differs from the exact certified state")
    state = state_pages.restore(manifest, lambda key: wallet.read_json(directory / "pages" / (key.replace(":", "-") + ".json")))
    if state != ledger.state:
        raise ValueError("checkpoint restoration differs from independent block replay")
    return {"height": ledger.height, "root": ledger.state_commitment(), "ownership_revision": proof["ownership_revision"],
            "restored_checkpoint": True, "status": "transferred-and-licence-revoked"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pins", type=Path)
    args = parser.parse_args()
    result = certify(args.directory) if args.action == "certify" else verify(args.directory, wallet.read_json(args.pins))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
