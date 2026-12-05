"""Bounded local intent, packet, outcome and lossless certificate storage."""

from gzip import GzipFile, compress
import os
from tempfile import NamedTemporaryFile

from cryptogenesis import wallet
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_storage import regular_fd, sync_directory

from .native_adapter import require

OPENING_HEIGHT = 43


def exact_write(path, value):
    if path.exists():
        require(wallet.read_json(path) == value, f"immutable durable record differs: {path.name}")
    else:
        wallet.write_json(path, value)


class Journal:
    """Retain the signed packet before any vote. Store the outcome after the seal."""

    FIELDS = ("intent", "packet", "outcome")

    def __init__(self, directory, *, create=True):
        self.directory = directory
        if create:
            directory.mkdir(mode=0o700, exist_ok=True)
            for field in self.FIELDS:
                (directory / field).mkdir(mode=0o700, exist_ok=True)
        require(all((directory / field).is_dir() for field in self.FIELDS), "durable journal directories are missing")

    def path(self, field, index):
        return self.directory / field / f"{index:08d}.json"

    def get(self, index):
        paths = [self.path(field, index) for field in self.FIELDS]
        return tuple(wallet.read_json(path) if path.exists() else None for path in paths)

    def prepare(self, index, intent):
        exact_write(self.path("intent", index), intent)

    def bind_packet(self, index, packet):
        intent, _, _ = self.get(index)
        require(intent is not None and packet["body"] == intent["body"], "signed packet differs from durable intent")
        exact_write(self.path("packet", index), packet)

    def complete(self, index, outcome):
        intent, packet, _ = self.get(index)
        require(intent is not None and packet is not None and transaction_id(packet) == outcome["transaction"],
                "certified outcome differs from the durable signed packet")
        exact_write(self.path("outcome", index), outcome)

    def count(self):
        intent, packet, outcome = ({path.name for path in (self.directory / field).glob("*.json")}
                                   for field in self.FIELDS)
        require(outcome <= packet <= intent and len(intent) - len(outcome) <= 1,
                "durable journal has orphan records or multiple unresolved intents")
        for roster in (intent, packet, outcome):
            require(roster == {f"{index:08d}.json" for index in range(1, len(roster) + 1)},
                    "durable journal does not contain a contiguous order")
        return len(intent)


class CompressedSeals:
    """Present original logical seals to the unchanged stock verification engine."""

    def __init__(self, public, *, create=True):
        self.opening = public / "seals"
        self.directory = public / "durable-seals"
        if create:
            self.directory.mkdir(mode=0o700, exist_ok=True)
        require(self.directory.is_dir(), "durable certificate archive is missing")

    def path(self, height):
        return self.directory / f"{height:08d}.json.gz"

    def __call__(self, height):
        if height <= OPENING_HEIGHT:
            return wallet.read_json(self.opening / f"{height:08d}.json")
        with os.fdopen(regular_fd(self.path(height)), "rb") as source, GzipFile(fileobj=source) as compressed:
            return loads(compressed.read(MAX_BYTES + 1))

    def append(self, height, seal):
        require(height > OPENING_HEIGHT and seal["native_block"]["body"]["height"] == height,
                "durable certificate does not match its enrolled height")
        with NamedTemporaryFile(dir=self.directory, prefix=".pending-seal-") as staging:
            staging.write(compress(canonical(seal), compresslevel=3, mtime=0))
            staging.flush()
            os.fsync(staging.fileno())
            os.link(staging.name, self.path(height))
            sync_directory(self.directory)

    def count(self):
        names = {path.name for path in self.directory.glob("*.json.gz")}
        require(names == {f"{height:08d}.json.gz" for height in range(OPENING_HEIGHT + 1, OPENING_HEIGHT + 1 + len(names))},
                "durable certificate archive has a missing height")
        return len(names)
