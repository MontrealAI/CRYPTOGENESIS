"""Replay standard native round proofs and restore a fresh, keyless observer store."""

from argparse import ArgumentParser
from contextlib import contextmanager, nullcontext
import os
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from weakref import finalize

from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import EXPANDED_TEST_ROUND_BYTES, LedgerError, _integer, _object, block_id
from cryptogenesis.node import Store
from cryptogenesis.wallet import read_json

from .unified_network import StandardCrypto, verify_certified
from .unified_rules import StandardNativeLedger


class _SealedPrefix:
    """Process-local disk index of authenticated tips and exact signed native blocks."""

    def __init__(self, fetch, chain_id):
        self.fetch = fetch
        self.count = 0
        self.width = len(chain_id)
        self.file = TemporaryFile(mode="w+b")
        self.close = finalize(self, self.file.close)

    def __len__(self):
        return self.count

    def _position(self, number):
        return number * self.width * 2

    def stage(self, number, tip, block):
        fingerprint = digest("sov-replay-native-certificate-v1", block["certificate"])
        record = (tip + fingerprint).encode("ascii")
        if len(record) != self.width * 2:
            raise LedgerError("unexpected commitment width in compact history")
        self.file.seek(self._position(number))
        if self.file.write(record) != len(record):
            raise OSError("incomplete compact history index write")

    def tip(self, number):
        if not 0 <= number < self.count:
            raise IndexError(number)
        self.file.seek(self._position(number))
        record = self.file.read(self.width)
        if len(record) != self.width:
            raise LedgerError("incomplete compact history index")
        return record.decode("ascii")

    def __getitem__(self, index):
        if isinstance(index, slice):
            return (self[position] for position in range(*index.indices(len(self))))
        number = index if index >= 0 else len(self) + index
        tip = self.tip(number)
        fingerprint = self.file.read(self.width)
        block = self.fetch(number + 1)["native_block"]
        if (block_id(block["body"]) != tip
                or digest("sov-replay-native-certificate-v1", block["certificate"]).encode("ascii") != fingerprint):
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
        self.blocks = [] if retain_blocks else _SealedPrefix(read_seal, chain_id)

    def close(self):
        if isinstance(self.blocks, _SealedPrefix):
            self.blocks.close()

    def tip_at(self, height):
        _integer(height, 0, self.ledger.height, "verified height")
        if not height:
            return self.ledger.chain_id
        if isinstance(self.blocks, _SealedPrefix):
            return self.blocks.tip(height - 1)
        return block_id(self.blocks[height - 1]["body"])

    @contextmanager
    def _replay(self, height, expected_tip, *, checkpoint=None, stage_block=None):
        _integer(height, self.ledger.height, label="native history height")
        _commitment(expected_tip, "terminal block")
        if checkpoint is not None:
            if checkpoint["chain_id"] != self.ledger.chain_id:
                raise LedgerError("certified source cannot reach the retained witness checkpoint")
            floor = _integer(checkpoint["height"], 0, height, "retained checkpoint height")
            witness_tip = self.tip_at(floor) if floor <= self.ledger.height else None
        staged = self.ledger
        compact = isinstance(self.blocks, _SealedPrefix)
        additions = []
        try:
            for index in range(staged.height + 1, height + 1):
                seal = self.read_seal(index)
                staged = verify_certified(staged, seal)
                block = seal["native_block"]
                if compact:
                    self.blocks.stage(index - 1, staged.tip, block)
                else:
                    additions.append(block)
                if checkpoint is not None and index == floor:
                    witness_tip = staged.tip
                if stage_block is not None:
                    stage_block(block)
            if staged.tip != expected_tip:
                raise LedgerError("verified native history differs from the required terminal commitment")
            if checkpoint is not None and witness_tip != checkpoint["block_id"]:
                raise LedgerError("native history does not extend the retained witness checkpoint")
            if compact:
                self.blocks.file.flush()
            yield staged, additions
        except BaseException:
            if compact:
                self.blocks.file.truncate(self.blocks._position(self.blocks.count))
            raise
        if compact:
            self.blocks.count = staged.height
        else:
            self.blocks.extend(additions)
        self.ledger = staged

    def advance(self, height, expected_tip, *, checkpoint=None, apply=None):
        # Keep callbacks behind both terminal and witness checks, including in compact mode.
        spool = apply is not None and isinstance(self.blocks, _SealedPrefix)
        pending_file = TemporaryFile() if spool else nullcontext(None)
        with pending_file as pending:
            write = (lambda block: pending.write(canonical(block) + b"\n")) if spool else None
            with self._replay(height, expected_tip, checkpoint=checkpoint, stage_block=write) as (_, additions):
                if spool:
                    pending.seek(0)
                    for line in pending:
                        apply(loads(line[:-1]))
                elif apply is not None:
                    for block in additions:
                        apply(block)
        return self.ledger, self.blocks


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


def seal_reader(root, *, sealed_store=False, max_bytes=MAX_BYTES):
    root = Path(root)
    if max_bytes == EXPANDED_TEST_ROUND_BYTES and not sealed_store:
        # The expanded TEST genesis cannot activate the pinned storage adapter.
        return lambda height: read_json(root / f"{height:08d}.json", max_bytes=max_bytes)
    if max_bytes != MAX_BYTES:
        raise LedgerError("unsupported certified history envelope")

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
            with history._replay(height, tip, stage_block=observer.commit) as (staged, _):
                if (observer.ledger.tip != tip or observer._pinned_validator is not None
                        or observer.ledger.state_commitment() != staged.state_commitment()):
                    raise LedgerError("fresh observer did not reach the exact trusted commitment")
                observer.close()
                observer = None
                if destination.exists() or destination.is_symlink():
                    raise LedgerError("observer destination appeared during restoration")
                os.rename(ready, destination)
                parent = os.open(destination.parent, os.O_DIRECTORY | os.O_RDONLY)
                try:
                    os.fsync(parent)
                finally:
                    os.close(parent)
        finally:
            if observer is not None:
                observer.close()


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
