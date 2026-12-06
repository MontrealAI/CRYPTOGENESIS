"""Persist certified contract storage transitions from a public native archive."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from cryptogenesis import sdk, wallet
from cryptogenesis.evm_storage_tree import LEAF_KIND, SlotTree
from qualification.checkpoint_sync import state_head
from qualification.erc4626_portability.comparison import measured_engine
from qualification.erc4626_portability.qualify import VerifyOnlyCrypto
from qualification.native_history import NativeHistory, seal_reader
from . import slot_snapshot
from .slot_store import SlotStore


def slots(tree):
    return {record["slot"]: record["value"] for _, record in tree.objects() if record["kind"] == LEAF_KIND}


def scoped_tree(record):
    stored = record["storage"]
    if type(stored) is SlotTree:
        return stored, "native-slot-root"
    return SlotTree.from_slots(stored), "root-derived-from-certified-slot-map"


def verify(args):
    report_bytes = (args.archive / "report.json").read_bytes()
    if sha256(report_bytes).hexdigest() != args.report_sha256:
        raise ValueError("archive report differs from the selected digest")
    report = json.loads(report_bytes)
    expected = wallet.read_json(args.checkpoint)
    if report["head"] != expected:
        raise ValueError("archive terminal checkpoint differs from its independent pin")

    args.output.mkdir(parents=True, exist_ok=False)
    contracts = {name: report["addresses"][name][2:] for name in ("asset", "vault")}
    genesis = wallet.read_json(args.archive / "genesis.json")
    receipts, stores, terminals = [], {}, {}
    with ExitStack() as on_close:
        on_close.enter_context(measured_engine("revm", args.worker))
        history = on_close.enter_context(closing(NativeHistory(
            genesis, expected["chain_id"], seal_reader(args.archive / "seals"), retain_blocks=False,
            backend=VerifyOnlyCrypto(memory_library=args.libcrypto))))
        for check in report["rows"]:
            checkpoint = check["checkpoint"]
            history.advance(checkpoint["height"], checkpoint["block_id"])
            ledger = history.ledger
            compute = ledger._state["compute"]
            if (state_head(ledger) != checkpoint or compute["receipts"][check["transaction"]] != check["receipt"]
                    or sdk.native_supply(ledger)["total"] != report["supply"]):
                raise ValueError("slot update source differs from the certified application checkpoint")
            row = {"height": checkpoint["height"], "transaction": check["transaction"], "contracts": {}}
            for name, address in contracts.items():
                account = compute["evm"].get(address)
                if account is None:
                    continue
                target, classification = scoped_tree(account)
                if name not in stores:
                    packed = BytesIO()
                    slot_snapshot.write(target, packed)
                    packed.seek(0)
                    stores[name] = on_close.enter_context(closing(SlotStore.create(
                        args.output / f"{name}.db", packed, root=target.root, words=len(target),
                        maximum_words=args.maximum_words)))
                    updates = len(target)
                else:
                    store = stores[name]
                    previous, after = slots(store.tree), slots(target)
                    changed = {key: after.get(key) for key in previous.keys() | after.keys()
                               if previous.get(key) != after.get(key)}
                    updates = len(changed)
                    if changed:
                        store.advance(changed, parent=store.tree.root, root=target.root,
                                      maximum_updates=args.maximum_updates)
                if stores[name].tree.root != target.root:
                    raise ValueError("durable contract state differs from its certified source")
                terminals[name] = {"root": target.root, "words": len(target), "classification": classification}
                row["contracts"][name] = {**terminals[name], "changed_slots": updates}
            receipts.append(row)
        if state_head(history.ledger) != expected or set(terminals) != set(contracts):
            raise ValueError("the durable state trial did not reach the pinned terminal checkpoint")

    for name, terminal in terminals.items():
        with closing(SlotStore(args.output / f"{name}.db", root=terminal["root"], words=terminal["words"],
                               maximum_words=args.maximum_words)) as recovered:
            if recovered.tree.root != terminal["root"]:
                raise ValueError("the cold contract store differs from the certified root")
    return {"schema": "sovereign.certified-slot-checkpoint-trial.v1", "source": expected,
            "signed_operations": len(receipts), "operations": receipts, "terminal": terminals,
            "keyless_archive": True, "allowed_words": args.maximum_words, "allowed_updates": args.maximum_updates}


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("archive", "checkpoint", "output", "worker", "libcrypto"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--maximum-words", required=True, type=int)
    parser.add_argument("--maximum-updates", required=True, type=int)
    args = parser.parse_args()
    print(json.dumps(verify(args), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
