"""Replay standard native round proofs and restore a fresh, keyless observer store."""

from argparse import ArgumentParser
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import LedgerError, _integer, _object, block_id
from cryptogenesis.node import Store
from cryptogenesis.wallet import read_json

from .unified_network import StandardCrypto, verify_certified
from .unified_rules import StandardNativeLedger


class _SealedPrefix:
    """Keep only verified block commitments resident and recover bodies lazily."""

    def __init__(self, fetch):
        self.fetch, self.tips = fetch, []

    def __len__(self):
        return len(self.tips)

    def __getitem__(self, index):
        if isinstance(index, slice):
            return (self[position] for position in range(*index.indices(len(self))))
        number = index if index >= 0 else len(self) + index
        if not 0 <= number < len(self):
            raise IndexError(index)
        block = self.fetch(number + 1)["native_block"]
        if block_id(block["body"]) != self.tips[number]:
            raise LedgerError("certified history changed after verification")
        return block

    def __iter__(self):
        return iter(self[:])


class NativeHistory:
    def __init__(self, genesis, chain_id, read_seal, *, retain_blocks=True, backend=None):
        self.ledger = StandardNativeLedger(genesis, StandardCrypto() if backend is None else backend)
        if self.ledger.chain_id != _commitment(chain_id, "chain ID"):
            raise LedgerError("native history does not belong to independently trusted genesis")
        self.read_seal = read_seal
        self.blocks = [] if retain_blocks else _SealedPrefix(read_seal)

    def tip_at(self, height):
        if not height:
            return self.ledger.chain_id
        if isinstance(self.blocks, _SealedPrefix):
            return self.blocks.tips[height - 1]
        return block_id(self.blocks[height - 1]["body"])

    def _replay(self, height, expected_tip, *, checkpoint=None, stage_block=None):
        _integer(height, self.ledger.height, label="native history height")
        _commitment(expected_tip, "terminal block")
        if checkpoint is not None and (checkpoint["chain_id"] != self.ledger.chain_id
                                       or not 0 <= checkpoint["height"] <= height):
            raise LedgerError("certified source cannot reach the retained witness checkpoint")
        staged = self.ledger
        range_blocks, range_tips = [], []
        for index in range(staged.height + 1, height + 1):
            seal = self.read_seal(index)
            staged = verify_certified(staged, seal)
            range_tips.append(staged.tip)
            if stage_block is not None:
                stage_block(seal["native_block"])
            if type(self.blocks) is list:
                range_blocks.append(seal["native_block"])
        if staged.tip != expected_tip:
            raise LedgerError("verified native history differs from the required terminal commitment")
        if checkpoint is not None:
            floor = checkpoint["height"]
            tip = (self.tip_at(floor) if floor <= self.ledger.height
                   else range_tips[floor - self.ledger.height - 1])
            if tip != checkpoint["block_id"]:
                raise LedgerError("native history does not extend the retained witness checkpoint")
        return staged, range_blocks, range_tips

    def _adopt(self, replay):
        staged, range_blocks, range_tips = replay
        self.ledger = staged
        if isinstance(self.blocks, _SealedPrefix):
            self.blocks.tips.extend(range_tips)
        else:
            self.blocks.extend(range_blocks)
        return self.ledger, self.blocks

    def advance(self, height, expected_tip, *, checkpoint=None, apply=None):
        pending = []
        replay = self._replay(height, expected_tip, checkpoint=checkpoint,
                              stage_block=pending.append if apply is not None else None)
        if apply is not None:
            for block in pending:
                apply(block)
        return self._adopt(replay)


def observe_history(genesis_path, seals, pin, observe_state):
    """Verify native round finality and stream each authenticated state to an observer."""
    height = _integer(pin["height"], label="terminal height")
    _commitment(pin["block_id"], "terminal block")
    history = NativeHistory(read_json(genesis_path), pin["chain_id"], seal_reader(seals))
    ledger = history.ledger
    observe_state(ledger, None)
    for index in range(1, height + 1):
        seal = history.read_seal(index)
        ledger = verify_certified(ledger, seal)
        observe_state(ledger, seal["native_block"])
    if ledger.tip != pin["block_id"]:
        raise LedgerError("native seals differ from the retained witness checkpoint")
    return ledger


def seal_reader(root, *, sealed_store=False):
    root = Path(root)

    def read(height):
        from .versioned_seals import read
        value, compressed = read(root, height)
        if compressed:
            return value["seal"]
        if sealed_store:
            _object(value, {"source", "seal"}, "retained native certificate")
            return value["seal"]
        return value

    return read


def restore(history, height, tip, destination):
    """Stream verified blocks into a private keyless store before publishing it."""
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise LedgerError("choose a new observer destination")
    if history.ledger.height:
        raise LedgerError("observer restoration must start from trusted genesis")
    with TemporaryDirectory(prefix="native-recovery-", dir=destination.parent) as root:
        ready = Path(root) / "observer"
        observer = Store(ready, history.ledger.genesis, crypto=history.ledger.crypto)
        try:
            replay = history._replay(height, tip, stage_block=observer.commit)
            if (observer.ledger.tip != tip or observer._pinned_validator is not None
                    or observer.ledger.state_commitment() != replay[0].state_commitment()):
                raise LedgerError("fresh observer did not reach the exact trusted commitment")
        finally:
            observer.close()
        if destination.exists() or destination.is_symlink():
            raise LedgerError("observer destination appeared during restoration")
        os.rename(ready, destination)
        parent = os.open(destination.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    history._adopt(replay)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--seals", type=Path, required=True)
    parser.add_argument("--expected-chain-id", required=True)
    parser.add_argument("--expected-height", type=int, required=True)
    parser.add_argument("--expected-tip", required=True)
    parser.add_argument("--restore-observer", type=Path)
    parser.add_argument("--node-store-seals", action="store_true", help="read wrapped peer-store records")
    args = parser.parse_args(argv)
    try:
        history = NativeHistory(read_json(args.genesis), args.expected_chain_id,
                                seal_reader(args.seals, sealed_store=args.node_store_seals), retain_blocks=False)
        if args.restore_observer:
            restore(history, args.expected_height, args.expected_tip, args.restore_observer)
        else:
            history.advance(args.expected_height, args.expected_tip)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical({"chain_id": history.ledger.chain_id, "height": history.ledger.height,
                     "tip": history.ledger.tip, "observer_restored": bool(args.restore_observer)}).decode())


if __name__ == "__main__":
    main()
