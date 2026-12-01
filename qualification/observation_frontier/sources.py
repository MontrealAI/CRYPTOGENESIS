"""Produce new observations from signed archives and original checker artifacts."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cryptogenesis.archive import verify_archive
from cryptogenesis.codec import loads
from cryptogenesis.historical_compat import _inflate, _report
from cryptogenesis.ledger import Ledger
from qualification.evidence_packet import assemble, review_evolution

ROOT = Path(__file__).resolve().parents[2]
HISTORICAL = ROOT / "tests/fixtures/historical"
EVIDENCE = ROOT / "evidence"
HISTORICAL_PIN = "6f22d05cdcfdf519db2ccaa6fe85e1cfd7ee7bbec86df9610dcd6581e0dd6af7"
INVENTORY_PIN = "1bfceb417a25e063a0005054f61687013c60fa95370e85f9c844c88ed5176ed2"
VAULT_PIN = "d30c4e6c4483f7bb02b542c5f08475925b013850f174121af273b1f239accf16"
PUBLISHED_PIN = "5469312a8a39c43cc335012a0b491b6d97095fd1ea5acdbc04336f1b74a1b440"
CONSENSUS_PIN = "44bf6a714c31df98d9ba3f7b4ca71551770b80d80d00b9bab22b10c079f85751"
SCOPE = {
    "history": {"kind": "signed-public-historical-prefixes", "manifest_sha256": HISTORICAL_PIN},
    "proof": {"kind": "detached-records-of-selected-lattice-statements", "retained_vault_sha256": VAULT_PIN,
              "inventory_sha256": INVENTORY_PIN, "comparison_sha256": PUBLISHED_PIN,
              "consensus_receipt_sha256": CONSENSUS_PIN},
}


def fingerprint(raw):
    return sha256(raw).hexdigest()


def state_row(ledger, block):
    state = ledger.state
    return {"block": ledger.tip, "balance": {name: record["balance"] for name, record in state["accounts"].items()},
            "retired": state["retired_families"],
            "certificate_algorithms": sorted({alg for keys in block["certificate"].values() for alg in keys})
            if block is not None else [],
            "transactions": [tx["body"]["kind"] for tx in block["body"]["transactions"]]
            if block is not None else []}


def history(*, reference=False):
    raw = (HISTORICAL / "manifest.json").read_bytes()
    if fingerprint(raw) != HISTORICAL_PIN:
        raise ValueError("historical source changed")
    records, scanned, blocks = {}, len(raw), 0
    for item in loads(raw)["archives"]:
        _report(HISTORICAL, item)
        public = _inflate(HISTORICAL, item)
        scanned += len(public) + (HISTORICAL / item["report"]).stat().st_size
        scope = item["name"]
        if reference:
            header, *transactions, footer = public.splitlines()
            genesis = loads(header)["genesis"]
            ledger = Ledger(genesis)
            balances = {name: account["balance"] for name, account in genesis["accounts"].items()}
            retired = set()
            records[f"prefix/{scope}/0000"] = {
                "block": ledger.tip, "balance": balances.copy(), "retired": [],
                "certificate_algorithms": [], "transactions": [],
            }
            for line in transactions:
                block = loads(line)
                ledger.commit(block)
                body = block["body"]
                kinds = []
                for transaction in body["transactions"]:
                    intent = transaction["body"]
                    kind, payload = intent["kind"], intent["payload"]
                    if kind == "transfer":
                        balances[intent["actor"]] -= payload["amount"]
                        balances[payload["to"]] += payload["amount"]
                    elif kind == "retire_family":
                        retired.add(payload["family"])
                    elif kind not in {"rotate", "rotate_validator", "admit_reserve"}:
                        raise ValueError("unsupported movement in the pinned reference history")
                    kinds.append(kind)
                algorithms = set().union(*(set(signatures) for signatures in block["certificate"].values()))
                records[f"prefix/{scope}/{body['height']:04d}"] = {
                    "block": ledger.tip, "balance": balances.copy(), "retired": sorted(retired),
                    "certificate_algorithms": sorted(algorithms), "transactions": kinds,
                }
            end = loads(footer)
            if end != {"format": "cryptogenesis.archive.end.v1", "height": item["height"],
                       "chain_id": item["chain_id"], "tip": item["tip"]}:
                raise ValueError("independent history footer disagrees with the trusted manifest")
        else:
            def observe(ledger, block):
                records[f"prefix/{scope}/{ledger.height:04d}"] = state_row(ledger, block)

            with TemporaryDirectory() as folder:
                path = Path(folder) / "pinned.jsonl"
                path.write_bytes(public)
                ledger = verify_archive(path, expected_chain_id=item["chain_id"], expected_tip=item["tip"],
                                        observe_state=observe)
        if (ledger.chain_id, ledger.tip, ledger.height) != (item["chain_id"], item["tip"], item["height"]):
            raise ValueError("history diverges from the pinned terminal checkpoint")
        blocks += ledger.height
    return records, {"verified_blocks": blocks, "verified_histories": 5, "source_bytes": scanned}


def _member(packet, artifact, name):
    payload = packet.read(f"objects/{artifact}.zip")
    with ZipFile(BytesIO(payload)) as archive:
        info = archive.getinfo(name)
        if info.file_size > 1024 * 1024:
            raise ValueError("unexpected detached record size")
        return json.loads(archive.read(info))


def proof(*, reference=False):
    vault = EVIDENCE / "EVOLUTION-hosted-originals.zip"
    inventory = EVIDENCE / "evolution-hosted-inventory.json"
    published = EVIDENCE / "nanoda-requalification.json"
    consensus = EVIDENCE / "evolution-cross-round-kernels.json"
    raw = vault.read_bytes()
    if fingerprint(raw) != VAULT_PIN:
        raise ValueError("unexpected archived qualification bytes")
    comparison, legacy = published.read_bytes(), consensus.read_bytes()
    if fingerprint(comparison) != PUBLISHED_PIN or fingerprint(legacy) != CONSENSUS_PIN:
        raise ValueError("proof comparison or historical consensus anchor differs from its commitment")
    ids = {part: row["id"] for part, row in json.loads(comparison)["original_artifacts"].items()}
    with TemporaryDirectory() as folder:
        path = Path(folder) / "pinned.zip"
        assemble(inventory, INVENTORY_PIN, vault, list(ids.values()), len(raw), path)
        verified = review_evolution(inventory, INVENTORY_PIN, path, published)["qualification"]
    with ZipFile(BytesIO(raw)) as originals:
        axioms = _member(originals, ids["build"], "axioms.json")
        parts = _member(originals, ids["build"], "selected-statements.json")
        for name, statements in parts.items():
            pairing = _member(originals, ids[name], "requalification.json")
            if set(statements) != set(pairing["theorems"]):
                raise ValueError("original statement and checker scopes differ")
    partition = {theorem: name for name, names in parts.items() for theorem in names}
    if len(partition) != verified["lattice_statements"] or partition.keys() != axioms.keys():
        raise ValueError("proof observations disagree with the detached qualification")
    if reference:
        statements = {f"statement/{name}": {"axioms": sorted(value), "part": partition[name]}
                      for name, value in axioms.items()}
        reverse = {f"axiom/{axiom}/{name}": partition[name]
                   for axiom in sorted({axiom for used in axioms.values() for axiom in used})
                   for name in sorted(partition) if axiom in axioms[name]}
        records = statements | reverse
    else:
        records = {}
        for name, used in axioms.items():
            records[f"statement/{name}"] = {"axioms": sorted(used), "part": partition[name]}
            for axiom in used:
                records[f"axiom/{axiom}/{name}"] = partition[name]
    scanned = len(raw) + inventory.stat().st_size + len(comparison) + len(legacy)
    return records, {"statements": len(partition), "axiom_records": len(axioms),
                     "consensus_theorems_in_parent_qualification": verified["consensus_theorems"],
                     "source_bytes": scanned}


SOURCES = {"history": history, "proof": proof}
