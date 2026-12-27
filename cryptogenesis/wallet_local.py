"""Local account selections and an exact-byte signed transaction outbox."""

from . import wallet
from .codec import digest
from .ledger import _identifier, _object
from .submission import transaction_id
from .wallet_storage import private_directory, sync_directory


class LocalWalletState:
    def __init__(self, directory):
        self.root = private_directory(directory, "wallet session data must be private and locally owned")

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

    def interrupted(self, chain):
        """Return unverified lookup hints only. Never promote a temporary file."""
        network = self._network(chain)
        folder = network / "pending"
        try:
            if network.is_symlink() or getattr(network, "is_junction", lambda: False)():
                raise ValueError("unsafe wallet network directory")
            try:
                folder.lstat()
            except FileNotFoundError:
                return None
            private_directory(folder, "private outbox required", create=False)
            fragments = [p for p in folder.iterdir() if p.name.startswith(".cryptogenesis-")]
            if not fragments:
                return None
            # Keep the overview within the desktop outbox's existing capacity.
            # Larger inventories still block dispatch and need offline review.
            if len(fragments) > 128:
                raise ValueError("offline inventory required")
            hints = set()
            for path in fragments:
                item = wallet._read_regular(path, private=True)
                if item["body"]["chain_id"] != chain:
                    raise ValueError("wrong interrupted outbox")
                hints.add(transaction_id(item))
            return {"ids": sorted(hints)}
        except (ValueError, OSError, KeyError, TypeError, RecursionError):
            # Even one unreadable file rules out a complete list of hints.
            return {"ids": []}

    def require_clear(self, chain):
        if self.interrupted(chain) is not None:
            raise ValueError("interrupted outbox requires offline review")

    def stage(self, chain, envelope):
        self.require_clear(chain)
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
        self.require_clear(chain)
        self.pending(chain, identity)
        folder = self._network(chain) / "pending"
        (folder / (identity + ".json")).unlink()
        sync_directory(folder)
