"""Export signed logical records from live native storage and replay them without keys."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.delayed_settlement import pins
from qualification import evolution_campaign as campaign, versioned_seals
from qualification.public_evidence import EVOLUTION_FILES, PRIVATE_MATERIAL


HEIGHTS = range(1, 10)
COMPRESSED = range(5, 10)


def check(valid, description):
    if not valid:
        raise ValueError(description)


def put(path, value):
    encoded = canonical(value)
    check(not PRIVATE_MATERIAL.search(encoded), "credential material in public evolution input")
    wallet.write_json(path, value)


def source_check(source):
    check(isinstance(source, str) and re.fullmatch(r"[0-9a-f]{40}", source), "expected a complete Git commit")


def peer_check(genesis, observation, get_seal):
    seats = sorted(genesis["validators"])
    check(set(observation) == {"schema", "transport", "validators", "checkpoints"} and
          observation["schema"] == "public.evolution.peer-run.v1" and observation["transport"] == "mutual TLS on loopback"
          and len(seats) == 4 and observation["validators"] == seats, "unexpected process observation")
    checkpoints = observation["checkpoints"]
    check(len(checkpoints) == len(HEIGHTS), "incomplete observed peer coverage")
    for height, item in zip(HEIGHTS, checkpoints, strict=True):
        check(set(item) == {"height", "tip", "peer_sources"} and type(item["height"]) is int
              and item["height"] == height and item["tip"] == ledger.block_id(get_seal(height)["native_block"]["body"])
              and set(item["peer_sources"]) == set(seats)
              and all(label in ("local-quorum", "peer-sync") for label in item["peer_sources"].values()),
              "peer observation differs from the certified block or the registered seats")


def framed(report):
    check(report["financial_authority"] is False and report["terminal_job"] == "settled" and
          report["pins"]["height"] == len(HEIGHTS) and report["compressed_heights"] == list(COMPRESSED) and
          [b["component"] for b in report["boundaries"]] == ["cryptography", "consensus", "storage", "networking"],
          "expected the settled four-transition framed campaign")


def write_public(history, output, source):
    source_check(source)
    head = wallet.read_json(history / "pins.json")
    report = campaign.verify(history, head, source)
    framed(report)
    output.mkdir(parents=True, exist_ok=False)
    (output / "seals").mkdir()
    for name in ("genesis.json", "prior-pins.json", "pins.json", "peer-observations.json"):
        put(output / name, wallet.read_json(history / name))
    for height in HEIGHTS:
        record, compressed = versioned_seals.read(history / "seals", height, expected_compressed=height in COMPRESSED)
        seal = record["seal"] if compressed else record
        put(output / "seals" / f"{height:08d}.json", seal)
    put(output / "producer-storage.json", {"schema": "sovereign.evolution.producer-storage.v1",
        "file": versioned_seals.NAME, "sha256": sha256((history / "seals" / versioned_seals.NAME).read_bytes()).hexdigest(),
        "heights": list(COMPRESSED)})
    put(output / "report.json", report)
    (output / "source.txt").write_text(source + "\n", encoding="ascii")
    return verify(output, head, source)


def export(history, output, source):
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".se-", dir=output.parent) as staging:
        prepared = Path(staging) / "public"
        result = write_public(history, prepared, source)
        prepared.rename(output)
    return result


def verify(directory, trusted_head, source):
    source_check(source)
    actual = list(directory.rglob("*"))
    check(all(not p.is_symlink() and (p.is_file() or p == directory / "seals" and p.is_dir()) for p in actual)
          and {p.relative_to(directory).as_posix() for p in actual if p.is_file()} == EVOLUTION_FILES,
          "public evolution receipt must contain exactly the reviewed files")
    check((directory / "source.txt").read_bytes() == (source + "\n").encode("ascii") and
          wallet.read_json(directory / "pins.json") == trusted_head, "source or supplied checkpoint differs")
    for path in actual:
        if path.is_file():
            check(path.stat().st_size <= 16 * 1024**2 and not PRIVATE_MATERIAL.search(path.read_bytes()),
                  "unexpected size or credential material in public receipt")
    storage = wallet.read_json(directory / "producer-storage.json")
    check(set(storage) == {"schema", "file", "sha256", "heights"} and
          storage["schema"] == "sovereign.evolution.producer-storage.v1" and storage["file"] == versioned_seals.NAME
          and storage["heights"] == list(COMPRESSED) and isinstance(storage["sha256"], str)
          and re.fullmatch(r"[0-9a-f]{64}", storage["sha256"]), "invalid producer storage inventory")
    genesis = wallet.read_json(directory / "genesis.json")
    def seal(height):
        return wallet.read_json(directory / "seals" / f"{height:08d}.json")
    peer_check(genesis, wallet.read_json(directory / "peer-observations.json"), seal)
    first = campaign.verify_certified(campaign.StandardNativeLedger(genesis, campaign.StandardCrypto()), seal(1))
    check(pins(first) == wallet.read_json(directory / "prior-pins.json"), "prior checkpoint differs")
    # Only signed logical records travel. The new storage backend receives compact-era
    # records through its ordinary API. Producer-specific database pages stay local.
    with tempfile.TemporaryDirectory(prefix="se-") as scratch:
        restored = Path(scratch)
        (restored / "seals").mkdir()
        put(restored / "genesis.json", genesis)
        for height in HEIGHTS:
            if height in COMPRESSED:
                versioned_seals.write(restored / "seals", height, {"source": "local-quorum", "seal": seal(height)})
            else:
                put(restored / "seals" / f"{height:08d}.json", seal(height))
        observed = campaign.verify(restored, trusted_head, source)
    framed(observed)
    check(wallet.read_json(directory / "report.json") == observed, "published report differs from certified replay")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    send = sub.add_parser("export")
    send.add_argument("history", type=Path)
    send.add_argument("output", type=Path)
    read = sub.add_parser("verify")
    read.add_argument("directory", type=Path)
    read.add_argument("--pins", type=Path, required=True)
    for cmd in (send, read):
        cmd.add_argument("--source", required=True)
    args = parser.parse_args()
    if args.operation == "export":
        result = export(args.history, args.output, args.source)
    else:
        result = verify(args.directory, wallet.read_json(args.pins), args.source)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
