"""Build and check a portable selection of original, digest-pinned evidence."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile

from .hosted_archive import copy_checked, entry, inventory, verify as verify_archive
from .nanoda_aggregate import decide
from .nanoda_receipt_audit import audit as audit_consensus, extract_public


def selection(spec, trusted_sha256, identities):
    raw, records = inventory(spec)
    if hashlib.sha256(raw).hexdigest() != trusted_sha256:
        raise ValueError("inventory differs from its independent commitment")
    chosen = set(identities)
    if (not chosen or len(chosen) != len(identities) or any(type(ident) is not int for ident in identities)
            or not chosen <= records.keys()):
        raise ValueError("select distinct artifact IDs from the pinned inventory")
    source = json.loads(raw)
    groups = []
    for run in source["runs"]:
        rows = [row for row in run["artifacts"] if row["id"] in chosen]
        if rows:
            # Job inventories may also describe work omitted by this selection.
            groups.append({key: run[key] for key in ("name", "run", "source", "attempt")} | {"artifacts": rows})
    subset = {"schema": source["schema"], "repository": source["repository"], "runs": groups,
              "parent_inventory_sha256": trusted_sha256, "scope": "selected-original-artifacts"}
    return (json.dumps(subset, indent=2, sort_keys=True) + "\n").encode(), {i: records[i] for i in sorted(chosen)}


def assemble(spec, trusted_sha256, vault, identities, limit, output):
    """Copy only the selected original ZIPs. Publish after every byte is verified."""
    selected, records = selection(spec, trusted_sha256, identities)
    if type(limit) is not int or limit <= 0 or sum(row["bytes"] for row in records.values()) + len(selected) > limit:
        raise ValueError("selected original artifacts exceed the byte budget")
    with TemporaryDirectory(dir=output.parent) as work:
        parent, candidate = Path(work) / "selected.json", Path(work) / "packet.zip"
        parent.write_bytes(selected)
        with zipfile.ZipFile(vault) as source, zipfile.ZipFile(candidate, "w") as packet:
            names = source.namelist()
            if len(names) != len(set(names)):
                raise ValueError("vault contains duplicate member names")
            meta = source.getinfo("inventory.json")
            raw = spec.read_bytes()
            if meta.file_size != len(raw) or source.read(meta) != raw:
                raise ValueError("vault inventory differs from the pinned inventory")
            packet.writestr(entry("inventory.json"), selected)
            for ident, row in records.items():
                name = f"objects/{ident}.zip"
                if source.getinfo(name).file_size != row["bytes"]:
                    raise ValueError(f"vault member size differs for {ident}")
                with source.open(name) as incoming, packet.open(entry(name), "w") as outgoing:
                    copy_checked(incoming, outgoing, row)
        if candidate.stat().st_size > limit:
            raise ValueError("packet including its ZIP index exceeds the byte budget")
        result = verify_archive(parent, candidate)
        os.link(candidate, output)
        return result | {"packet_bytes": output.stat().st_size, "scope": "selected-original-artifacts"}


def verify(spec, trusted_sha256, packet, identities):
    selected, _ = selection(spec, trusted_sha256, identities)
    with TemporaryDirectory() as work:
        path = Path(work) / "selected.json"
        path.write_bytes(selected)
        return verify_archive(path, packet) | {"scope": "selected-original-artifacts"}


def review_evolution(spec, trusted_sha256, packet, published):
    """Recompute the original detached verdict without requesting hosted artifacts."""
    result = json.loads(published.read_bytes())
    originals = result["original_artifacts"]
    selected, records = selection(spec, trusted_sha256, [row["id"] for row in originals.values()])
    for row in originals.values():
        expected = records[row["id"]]
        if any(row[key] != expected[key] for key in ("bytes", "sha256")):
            raise ValueError("published replay and independent inventory disagree")
    with TemporaryDirectory() as work:
        stage = Path(work)
        path = stage / "selected.json"
        path.write_bytes(selected)
        transport = verify_archive(path, packet)
        with zipfile.ZipFile(packet) as bundle:
            for part, row in originals.items():
                archive = stage / f"{row['id']}.zip"
                with bundle.open(f"objects/{row['id']}.zip") as incoming, archive.open("xb") as outgoing:
                    copy_checked(incoming, outgoing, row)
                target = stage / part
                target.mkdir()
                extract_public(archive, target)
        consensus = result["consensus_generation"]
        detached = decide(stage, result["harness"], result["run"], result["attempt"],
                          consensus_generation=(consensus["harness"], consensus["run"], consensus["attempt"]))
        if any(result[key] != value for key, value in detached.items()):
            raise ValueError("offline review disagrees with the published qualification")
        mini = audit_consensus(stage / f"{originals['consensus']['id']}.zip")
        if mini != result["consensus_detached_audit"]:
            raise ValueError("offline controls disagree with the published consensus audit")
    return {"qualification": detached, "transport": transport, "production_authority": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", required=True, type=Path)
    parser.add_argument("--inventory-sha256", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("pack")
    new.add_argument("vault", type=Path)
    new.add_argument("output", type=Path)
    new.add_argument("--byte-budget", required=True, type=int)
    new.add_argument("artifacts", type=int, nargs="+")
    existing = commands.add_parser("verify")
    existing.add_argument("packet", type=Path)
    existing.add_argument("artifacts", type=int, nargs="+")
    proof = commands.add_parser("review-evolution")
    proof.add_argument("packet", type=Path)
    proof.add_argument("--published", type=Path, required=True)
    args = parser.parse_args()
    pins = args.inventory, args.inventory_sha256
    try:
        if args.command == "pack":
            result = assemble(*pins, args.vault, args.artifacts, args.byte_budget, args.output)
        elif args.command == "verify":
            result = verify(*pins, args.packet, args.artifacts)
        else:
            result = review_evolution(*pins, args.packet, args.published)
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as error:
        parser.exit(1, f"evidence packet rejected: {error}\n")
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
