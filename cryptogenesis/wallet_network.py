"""Manage an explicitly pinned network and verify each public synchronization response."""

from hmac import compare_digest
import os
from pathlib import Path
from time import time

from . import history, wallet
from .codec import digest
from .ledger import SUSTAINED_ROUND_PROFILE, _integer, _object, block_id
from .wallet_sdk import Gateway


PROFILE = "cryptogenesis.wallet.network.v1"
SYNC_PAGE = 12
ARCHIVE_PAGE = 8


def profile_pin(profile):
    return digest("wallet-network-profile-v1", profile)


def inspect_profile(profile, expected_pin):
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger

    _object(profile, {"schema", "chain_id", "genesis", "witness_policy",
                      "witness_pin", "minimum_height"}, "wallet network profile")
    history._commitment(expected_pin, "independently obtained network profile pin")
    if profile["schema"] != PROFILE or not compare_digest(profile_pin(profile), expected_pin):
        raise ValueError("network profile differs from the pin you approved")
    genesis = profile["genesis"]
    ledger = StandardNativeLedger(genesis, StandardCrypto())
    witnesses = profile["witness_policy"]
    keys = history.validate_policy(witnesses, profile["witness_pin"], ledger.crypto)
    if (genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or profile["chain_id"] != ledger.chain_id or witnesses["chain_id"] != ledger.chain_id):
        raise ValueError("the wallet profile must pin one sustained native chain")
    _integer(profile["minimum_height"], witnesses["minimum_height"], label="wallet checkpoint floor")
    history._check_no_role_overlap(ledger.state, keys)
    return "financial" if "financial_authority" in genesis else "research"


class WalletNetwork:
    def __init__(self, directory, *, allow_valueless_loopback=False):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        info = self.root.stat()
        if self.root.is_symlink() or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("wallet network storage must be private and locally owned")
        self.path = self.root / "network.json"
        self.allow_loopback = allow_valueless_loopback
        self.profile = self.scope = self.gateway = self.pin = None
        if self.path.exists() or self.path.is_symlink():
            saved = wallet._read_regular(self.path, private=True)
            _object(saved, {"profile", "pin", "gateway"}, "local wallet network")
            self._activate(saved["profile"], saved["pin"], saved["gateway"])

    def _check(self, profile, pin, origin):
        scope = inspect_profile(profile, pin)
        gateway = Gateway(origin, allow_loopback=self.allow_loopback and scope == "research")
        if (self.profile is not None and profile["chain_id"] == self.profile["chain_id"]
                and profile["minimum_height"] < self.profile["minimum_height"]):
            raise ValueError("the selected profile would lower the retained checkpoint floor")
        return scope, gateway

    def _activate(self, profile, pin, origin):
        scope, gateway = self._check(profile, pin, origin)
        self.profile, self.pin, self.scope, self.gateway = profile, pin, scope, gateway

    def configure(self, profile, pin, origin):
        scope, gateway = self._check(profile, pin, origin)
        document = {"profile": profile, "pin": pin, "gateway": gateway.origin}
        wallet.write_json(self.path, document, replace=True)
        self.profile, self.pin, self.scope, self.gateway = profile, pin, scope, gateway
        return self.describe()

    def select_gateway(self, origin):
        if self.profile is None:
            raise ValueError("import a pinned network profile before selecting a gateway")
        return self.configure(self.profile, self.pin, origin)

    def describe(self):
        return {"configured": self.profile is not None, "scope": self.scope,
                "origin": self.gateway.origin if self.gateway else None,
                "chain_id": self.profile["chain_id"] if self.profile else None,
                "pin": self.pin}

    def follower(self, *, read_snapshot=False):
        from qualification.checkpoint_sync import Follower

        if self.profile is None:
            raise ValueError("import an independently pinned network profile to connect")
        profile = self.profile
        # Distinct witness policies have distinct protected stores.
        name = digest("wallet-follower-store", [profile["chain_id"], profile["witness_pin"]])[:96]
        return Follower(self.root / name, profile["genesis"], profile["chain_id"],
                        profile["witness_policy"], profile["witness_pin"], minimum_height=profile["minimum_height"],
                        read_snapshot=read_snapshot)

    def sync_archive(self):
        with self.follower() as client:
            retained = client.backfill(lambda height: self.gateway._request("/v1/sync/body/" + str(height)),
                                       limit=ARCHIVE_PAGE)
            return {"retained_from": retained}

    def sync(self):
        from qualification.checkpoint_sync import page_name, state_head

        gateway = self.gateway
        with self.follower() as client:
            advertised = gateway.head()
            if advertised["chain_id"] != client.chain_id or advertised["height"] < client.ledger.height:
                raise ValueError("gateway offered another chain or an older head")
            candidate = None
            if not client.base_height:
                candidate = gateway._request("/v1/sync/bundle")
                manifest = _object(gateway._request("/v1/sync/manifest"), label="gateway snapshot")
                head = _object(manifest.get("head"), label="advertised checkpoint")
                if _integer(head.get("height"), label="gateway checkpoint height") > advertised["height"]:
                    raise ValueError("gateway checkpoint is ahead of its advertised head")
                client.bootstrap(candidate, manifest, lambda key: gateway._request(
                    "/v1/sync/page/" + page_name(key).removesuffix(".json")))
            target = min(advertised["height"], client.ledger.height + SYNC_PAGE)
            for index in range(client.ledger.height + 1, target + 1):
                seal = gateway._request("/v1/sync/seal/" + str(index))
                if index == advertised["height"]:
                    if _object(seal, label="gateway seal").get("native_block") is None:
                        raise ValueError("gateway did not provide a native terminal seal")
                    if block_id(seal["native_block"]["body"]) != advertised["tip"]:
                        raise ValueError("gateway terminal commitment differs from its seal")
                client.apply(seal)
            if advertised["height"] == client.ledger.height and advertised["tip"] != client.ledger.tip:
                raise ValueError("gateway head differs from the authenticated checkpoint")
            now = int(time())
            if candidate is None and now >= client.valid_until and target == advertised["height"]:
                candidate = gateway._request("/v1/sync/bundle")
                client.renew(candidate, at_unix=now)
            return {"verified": state_head(client.ledger), "more": target < advertised["height"],
                    "valid_until": client.valid_until}
