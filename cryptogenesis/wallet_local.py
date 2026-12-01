"""Local account selections and an exact-byte signed transaction outbox."""

import os
from pathlib import Path

from . import wallet
from .codec import digest
from .ledger import _identifier, _object
from .submission import transaction_id


class LocalWalletState:
    def __init__(self, directory):
        self.root = Path(directory)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = self.root.stat()
        if self.root.is_symlink() or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("wallet session data must be private and locally owned")

    def _network(self, chain):
        return self.root / digest("wallet-local-chain", chain)[:96]

    def accounts(self, chain):
        path = self._network(chain) / "accounts.json"
        if not (path.exists() or path.is_symlink()):
            return {}
        return _object(wallet._read_regular(path, private=True), label="saved wallet accounts")

    def track(self, chain, name, vault=None):
        _identifier(name, "account ID")
        if vault is not None:
            _identifier(vault, "vault")
        entries = self.accounts(chain)
        if name not in entries and len(entries) >= 128:
            raise ValueError("the local list already contains 128 accounts")
        entries[name] = vault
        wallet.write_json(self._network(chain) / "accounts.json", entries, replace=True)
        return entries

    def stage(self, chain, envelope):
        identity = transaction_id(envelope)
        path = self._network(chain) / "pending" / (identity + ".json")
        if path.exists() or path.is_symlink():
            if envelope != wallet._read_regular(path, private=True):
                raise ValueError("the locally retained transaction differs from the exact submitted bytes")
        else:
            if sum(1 for _ in path.parent.glob("*.json")) >= 128:
                raise ValueError("the signed outbox is full; verify or remove retained entries")
            wallet.write_json(path, envelope)
        return identity

    def pending(self, chain, identity=None):
        from .wallet_sdk import _ID

        folder = self._network(chain) / "pending"
        if identity is None:
            return [path.stem for path in sorted(folder.glob("*.json")) if _ID.fullmatch(path.stem)]
        if type(identity) is not str or not _ID.fullmatch(identity):
            raise ValueError("enter the retained transaction ID")
        data = wallet._read_regular(folder / (identity + ".json"), private=True)
        if transaction_id(data) != identity or data["body"]["chain_id"] != chain:
            raise ValueError("retained transaction bytes differ from the selected transaction or chain")
        return data

    def discard(self, chain, identity):
        self.pending(chain, identity)
        folder = self._network(chain) / "pending"
        (folder / (identity + ".json")).unlink()
        descriptor = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
