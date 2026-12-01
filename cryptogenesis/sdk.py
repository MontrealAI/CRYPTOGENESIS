"""A watch-only client for witnessed balances and detached transaction assembly."""

from pathlib import Path

from . import archive, custody
from .history_renewal import retained_checkpoint


class WitnessedClient:
    """Use the client's protected local witness state and a portable public archive."""

    def __init__(self, archive_path, trust_state):
        self._trust_state = Path(trust_state)
        self._checkpoint = retained_checkpoint(self._trust_state)
        self._ledger = archive.verify_archive(Path(archive_path), checkpoint=self._checkpoint,
                                              expected_tip=self._checkpoint["block_id"])
        if self._ledger.height != self._checkpoint["height"]:
            raise ValueError("archive must end at the currently witnessed height")

    def _current(self):
        if retained_checkpoint(self._trust_state) != self._checkpoint:
            raise ValueError("witnessed head advanced; open the updated archive")
        return self._ledger

    def head(self):
        ledger = self._current()
        return {"chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip,
                "native_asset": ledger.genesis.get("native_asset")}

    def balance(self, account):
        record = self._current().state["accounts"].get(account)
        if record is None:
            raise ValueError("account is absent from the witnessed head")
        return record["balance"]

    def transfer_request(self, owner, recipient, amount, *, valid_for=20):
        """Prepare the exact unsigned object reviewed by the offline custody signer."""
        return custody.prepare_request(self._current(), "transfer", owner,
                                      {"to": recipient, "amount": amount}, valid_for=valid_for)

    def sponsorship_request(self, sponsor, account, policy, amount, *, valid_for=20):
        return custody.prepare_request(self._current(), "sponsor_account", sponsor,
                                      {"account": account, "policy": policy, "amount": amount}, valid_for=valid_for)

    def review(self, request):
        return custody.inspect_request(self._current(), request)

    def assemble(self, request, approved_request, fragments):
        """Return a validated signed transaction for the operator's ordinary submit RPC workflow."""
        return custody.combine_fragments(self._current(), request, approved_request, fragments)
