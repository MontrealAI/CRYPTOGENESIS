"""Export one site's public rotating TEST proofs or verify independently delivered exports.

Each site uses its own public domain directory and a fresh export destination.
Send the export through the existing operator channel. Retain the cuts digest and
each export digest independently. Supply --domain in allocation slot order.

  python -m qualification.rotating_site_handoff export PUBLIC_DOMAIN OUT --slot 0
    --cuts CUTS --cuts-sha256 PIN
  python -m qualification.rotating_site_handoff receive NEW_DIRECTORY
    --domain EXPORT_0 SHA256_0 --domain EXPORT_1 SHA256_1 --cuts CUTS --cuts-sha256 PIN

Both commands require currently witnessed terminals for normal operation.
Use --archive-at-unix only for historical replay. The archived one-host control
uses the cuts and observation time documented in qualification.rotating_site_replay.
"""

from argparse import ArgumentParser, RawDescriptionHelpFormatter
from hashlib import sha256
from pathlib import Path
from time import time

from cryptogenesis import codec, native_federation as federation, wallet
from cryptogenesis.genesis_ceremony import verify_native_consents
from cryptogenesis.ledger import _integer, block_id
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import private_lock

from . import proof_components as proofs, rotating_site_replay as replay
from .production_preparation import assemble_directory
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require
from .validator_certificate_duties import WitnessFiles


def _seal(domain, height, chain_id):
    directory = domain / "seals" / f"{height:08d}"
    anchor = wallet.read_json(directory / "manifest.json")["anchor"]
    require(anchor["chain_id"] == chain_id and anchor["height"] == height,
            "site proof has a different chain or height")
    seal = proofs.load(directory, "seal", anchor)["seal"]
    body = seal["native_block"]["body"]
    require(body["height"] == height and body["chain_id"] == chain_id,
            "certified block differs from its site proof")
    return anchor, seal


def _copy_public(source, target, slot, row, at_unix):
    """Rebuild only the public proof records, excluding unrelated operator files."""
    genesis = wallet.read_json(source / "genesis.json")
    chain = StandardNativeLedger(genesis)
    require(federation.rotating(genesis) and federation.slot(chain) == slot
            and chain.chain_id == row["terminal"]["chain_id"], "wrong rotating TEST domain")
    consents = wallet.read_json(source / "genesis-possession.json")
    verify_native_consents(chain, consents)
    wallet.write_json(target / "genesis.json", genesis)
    wallet.write_json(target / "genesis-possession.json", consents)
    if row["witness_policy_sha256"] is not None:
        policy = target / "recovery-witness-policy.json"
        bundle = target / "recovery-witness-checkpoint.json"
        policy.write_bytes(read_bounded(source / policy.name, codec.MAX_BYTES))
        wallet.write_json(bundle, wallet.read_json(source / bundle.name))
        witness = WitnessFiles(policy, bundle, row["witness_policy_sha256"], at_unix)
        witness.authenticate(row["terminal"], chain.crypto)
    parent = chain.tip
    for height in range(1, row["terminal"]["height"] + 1):
        anchor, seal = _seal(source, height, chain.chain_id)
        body = seal["native_block"]["body"]
        require(anchor["parent"] == parent and body["parent_hash"] == parent,
                "non-contiguous site history")
        parent = block_id(body)
        for phase in replay.CUTS:
            pin = row[phase]
            if pin["height"] == height:
                require(pin["block_id"] == parent and pin["state_root"] == body["state_root"],
                        "site history differs from a retained checkpoint")
        prepared = proofs.prepare({"source": "peer-sync", "seal": seal}, "seal", anchor)
        proofs.publish(target / "seals" / f"{height:08d}", prepared)

    digest = sha256(b"sovereign.rotating-site-export.v1\x00")
    size = 0
    for path in sorted(target.rglob("*")):
        if path.is_file():
            raw = read_bounded(path, codec.MAX_BYTES + 1)
            digest.update(codec.canonical([path.relative_to(target).as_posix(), len(raw), sha256(raw).hexdigest()]))
            size += len(raw)
    return {"slot": slot, "bytes": size, "public_sha256": digest.hexdigest(),
            "terminal_height": row["terminal"]["height"],
            "witness_signature_checked": row["witness_policy_sha256"] is not None}


def _ready(block, heights):
    for transaction in block["body"]["transactions"]:
        intent = transaction["body"]
        if intent["kind"] in ("domain_claim", "domain_cancel", "domain_refund", "domain_settle"):
            reference = intent["payload"]["receipt"]
            peer = _integer(reference["source"], 0, len(heights) - 1, "receipt domain")
            if heights[peer] < _integer(reference["height"], 1, label="receipt height"):
                return False
    return True


def _assemble_feed(root, cuts):
    """Derive a causal order from receipt references, then require full seal replay."""
    feed = root / "causal-history"
    heights = [0] * len(cuts)
    waiting = {}
    for slot in range(len(cuts)):
        genesis = wallet.read_json(root / f"domain-{slot}" / "genesis.json")
        wallet.write_json(feed / f"genesis-{slot}.json", genesis)
    position = 0
    for phase in replay.CUTS:
        end = sum(row[phase]["height"] for row in cuts)
        while position < end:
            previous = position
            for slot, row in enumerate(cuts):
                if heights[slot] == row[phase]["height"]:
                    continue
                if slot not in waiting:
                    _, seal = _seal(root / f"domain-{slot}", heights[slot] + 1, row[phase]["chain_id"])
                    waiting[slot] = seal["native_block"]
                if _ready(waiting[slot], heights):
                    position += 1
                    heights[slot] += 1
                    wallet.write_json(feed / f"{position:012d}.json",
                                      {"slot": slot, "block": waiting.pop(slot)})
            require(position > previous, "unavailable or circular cross-domain proof at retained cut")


def receive(exports, root, cuts, at_unix):
    require(len(exports) == len(cuts), "one pinned export is required for every domain")
    inventory = []
    for slot, (directory, expected) in enumerate(exports):
        item = _copy_public(Path(directory), root / f"domain-{slot}", slot, cuts[slot], at_unix)
        require(item["public_sha256"] == expected, f"domain {slot} public export digest differs")
        inventory.append(item)
    _assemble_feed(root, cuts)
    result = replay.verify(root, cuts, at_unix=at_unix)
    return {**result, "exports": inventory}


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    export, receive_command = (commands.add_parser(key) for key in ("export", "receive"))
    export.add_argument("source", type=Path)
    export.add_argument("--slot", type=int, required=True)
    receive_command.add_argument("--domain", nargs=2, action="append", required=True, metavar=("DIRECTORY", "PIN"))
    for command in (export, receive_command):
        command.add_argument("destination", type=Path)
        command.add_argument("--cuts", type=Path, required=True)
        command.add_argument("--cuts-sha256", required=True)
        command.add_argument("--archive-at-unix", type=int, help="historical archive verification only")
    args = parser.parse_args()
    try:
        current = args.archive_at_unix is None
        cuts = replay.read_cuts(args.cuts, args.cuts_sha256, require_witnesses=current)
        instant = int(time()) if current else args.archive_at_unix
        destination = args.destination
        with private_lock(destination.parent / f".{destination.name}.handoff.lock"):
            require(not destination.exists() and not destination.is_symlink(), "choose a fresh TEST destination")
            with assemble_directory(destination) as staged:
                if args.action == "export":
                    slot = _integer(args.slot, 0, len(cuts) - 1, "export slot")
                    receipt = _copy_public(args.source, staged, slot, cuts[slot], instant)
                    receipt.update(scope="public TEST export for separate verification")
                else:
                    receipt = receive(args.domain, staged, cuts, instant)
                receipt.update(cuts_sha256=args.cuts_sha256, historical_at_unix=args.archive_at_unix)
                output = codec.canonical(receipt)
        print(output.decode("ascii"))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
