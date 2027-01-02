"""Witness-authenticated state bootstrap and atomic pruning for keyless native followers."""

from argparse import ArgumentParser
from contextlib import contextmanager
from itertools import chain
from pathlib import Path
import sqlite3
import time

from cryptogenesis import dynamic_sov_roster, history, profile_progression, state_pages, wallet
from cryptogenesis.codec import MAX_INT, canonical, loads
from cryptogenesis.ledger import (
    LedgerError, SOV_DYNAMIC_ROSTER_PROFILE, SUSTAINED_ROUND_PROFILE, _identifier, _integer, _object, block_id,
)
from cryptogenesis.wallet_sdk import Gateway
from cryptogenesis.wallet_storage import private_directory

from .native_history import NativeHistory, seal_reader
from .unified_network import StandardCrypto, verify_certified
from .unified_rules import StandardNativeLedger


SCHEMA = "cryptogenesis.native-sync.v1"
HEAD_FIELDS = {"chain_id", "height", "block_id", "state_root"}


def state_head(ledger):
    return {"chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip,
            "state_root": ledger.state_commitment()}


def page_name(commitment):
    history._commitment(commitment, "state page digest")
    return commitment.replace(":", "-") + ".json"


def publish(ledger, folder):
    if ledger.genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE or not ledger.height:
        raise LedgerError("snapshot requires a certified head with paged native state")
    target = Path(folder)
    target.mkdir(mode=0o700)
    state = ledger._state
    manifest = state_pages.index(state)
    for commitment, page in state_pages.snapshot_objects(state, manifest):
        wallet.write_json(target / "pages" / page_name(commitment), page)
    package = {"schema": SCHEMA, "head": state_head(ledger), "index": manifest}
    wallet.write_json(target / "manifest.json", package)
    return package


def restore_ledger(genesis, expected_chain_id, policy, policy_pin, bundle, manifest, fetch, *,
                   at_unix, minimum_height=0, backend=None):
    """Every downloaded page is subordinate to the independent witness commitment."""
    ledger = StandardNativeLedger(genesis, backend if backend is not None else StandardCrypto())
    if ledger.chain_id != expected_chain_id or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE:
        raise LedgerError("snapshot requires the independently pinned native genesis")
    anchor, witness_keys = history.authenticate(policy, policy_pin, bundle, at_unix=at_unix,
                                                minimum_height=minimum_height, backend=ledger.crypto)
    history._check_capability_review_roles(genesis, witness_keys)
    _object(manifest, {"schema", "head", "index"}, "native state manifest")
    head = _object(manifest["head"], HEAD_FIELDS, "snapshot head")
    if (manifest["schema"] != SCHEMA or head["chain_id"] != ledger.chain_id
            or head != {field: anchor[field] for field in HEAD_FIELDS}
            or state_pages.root(manifest["index"]) != head["state_root"]):
        raise LedgerError("snapshot manifest differs from the witness-signed state")
    state = state_pages.restore(manifest["index"], fetch)
    if profile_progression.review_keys(genesis) & witness_keys:
        raise LedgerError("a checkpoint witness key is reserved for separate profile review")
    history._check_no_role_overlap(ledger.state, witness_keys)
    history._check_no_role_overlap(state, witness_keys)
    _validate_state(ledger, state, head["height"])
    if ledger.state_commitment(state) != head["state_root"]:
        raise LedgerError("restored state differs from the witnessed commitment")
    ledger._state, ledger._height, ledger._tip = state, head["height"], head["block_id"]
    return ledger, witness_keys


def _validate_state(ledger, state, height):
    from cryptogenesis import omega_reserve
    if "potential_research" in ledger.genesis:
        # Research profile accepts only the pre-issuance activation snapshot.
        # Later checkpoints require the predecessor and actual native seal history.
        from copy import deepcopy
        initial = deepcopy(ledger.state)
        initial["potential_research"]["activated"] = 1
        initial["accounts"]["Operator"]["nonce"] = 1
        if height != 1 or state != initial:
            raise LedgerError("necessity research snapshot requires exact H1 pre-issuance state and full suffix replay")
    expected = set(ledger.state)
    from cryptogenesis import evolution_registry
    evolution_registry.validate_snapshot(ledger.genesis, state, height)
    profile_progression.validate_snapshot(ledger.genesis, state, height)
    if profile_progression.FIELD in ledger.genesis and state[profile_progression.HISTORY]:
        expected.add("compute")
    if state.keys() != expected:
        raise LedgerError("snapshot state does not match the active native rules")
    if "certified_time" in state:
        _validate_certified_time(ledger, state, height)
    if state["retired_families"] != ["elliptic-curve"]:
        raise LedgerError("standard-only snapshot cannot change the active signature families")
    for name in ("epoch", "governance_nonce"):
        _integer(state[name], label=name)
    if state["governance_nonce"] != state["epoch"]:
        raise LedgerError("snapshot governance sequence differs from its epoch")
    if "validator_payees" in state:
        _integer(state["fee_fraction"], 0, 9_999, "fee fraction")
        _integer(state["reward_cursor"], 0, len(state["validators"]) - 1, "payout cursor")
        payouts = _object(state["validator_payees"], set(state["validators"]), "snapshot payout roster")
        for seat, payee in payouts.items():
            ledger._check_payee(state, seat, payee)
    names, keys, supply = set(), profile_progression.review_keys(ledger.genesis), 0
    for policy in ledger.genesis.get("evolution_registry", {}).get("reviewers", {}).values():
        ledger._unique_genesis_keys(policy, keys)
    for field in ("validators", "governors"):
        group = _object(state[field], label=field)
        if len(group) != len(ledger.genesis[field]):
            raise LedgerError("snapshot changes the size of an authority roster")
        for identity, policy in group.items():
            _identifier(identity, "authority")
            ledger._policy(policy, state["retired_families"], admitted=ledger.active_algorithms)
            ledger._unique_genesis_keys(policy, keys)
            if identity in names or identity == "governance":
                raise LedgerError("authority identity overlaps another role")
            names.add(identity)
    for name, account in state["accounts"].items():
        _identifier(name, "account")
        if name in names or name == "governance":
            raise LedgerError("account identifier overlaps a privileged role")
        fields = {"balance", "nonce", "policy"}
        if "compute" in state:
            fields.add("compute_id")
        if type(account) is not dict or set(account) not in (fields, fields | {"recovery"}):
            raise LedgerError("invalid account record in authenticated snapshot")
        supply += _integer(account["balance"], label="balance")
        _integer(account["nonce"], label="account nonce")
        for policy in [account["policy"], *([account["recovery"]] if "recovery" in account else [])]:
            ledger._policy(policy, state["retired_families"], admitted=ledger.active_algorithms)
            ledger._unique_genesis_keys(policy, keys)
    if "compute" in state:
        from sovereign_compute import native

        native.validate_snapshot(ledger, state, height)
        supply += native.locked_supply(state)
    from cryptogenesis import monetary_constitution
    omega_reserve.validate_snapshot(ledger.genesis, state, height)
    monetary_constitution.validate_snapshot(ledger.genesis, state, height)
    from cryptogenesis import contribution_pool
    contribution_pool.validate_snapshot(ledger.genesis, state)
    from cryptogenesis import frontier_institution
    frontier_institution.validate_snapshot(ledger.genesis, state)
    if "capital_reinvestment" in ledger.genesis and state.get("capital_reinvestment") != {}:
        raise LedgerError("capital reinvestment marker differs from its genesis enrollment")
    if "test_federation" in state:
        from cryptogenesis.native_federation import reconciled_local_supply, validate_epoch

        if (state["validators"] != ledger.genesis["validators"] or not validate_epoch(ledger.genesis, state, height)
                or supply != reconciled_local_supply(ledger, state)):
            raise LedgerError("snapshot differs from the fixed federation roster, epoch or locally circulating supply")
    elif supply != ledger._supply:
        raise LedgerError("snapshot changes the genesis supply")


def _validate_certified_time(ledger, state, height):
    from cryptogenesis import certified_time
    from sovereign_compute import prague_state_intent, prague_temporal_intent

    time = _object(state["certified_time"], {"activation_height", "height", "timestamp", "slot"},
                   "certified-time snapshot")
    policy = ledger._genesis["certified_time"]
    _integer(time["height"], 0, height, "certified-time snapshot height")
    certified_time.body_time(policy, policy["anchor"], time["timestamp"], time["slot"])
    storage_active = prague_state_intent.active(state)
    if not (prague_temporal_intent.active(state) or storage_active):
        if time != ledger._state["certified_time"]:
            raise LedgerError("snapshot changes the unused certified-time anchor")
        return
    activation = _integer(time["activation_height"], 1, height, "certified-time activation height")
    registry = state["evolution_registry"]
    recent = next((row["height"] for row in registry["transitions"] if row["component"] == "evm"
                   and row["successor"]["implementation"] == prague_temporal_intent.PROFILE), None)
    if recent is not None:
        if activation != recent:
            raise LedgerError("certified-time activation differs from the registry lineage")
    else:
        checkpoint = registry.get("archive", {})
        archived = {"evolution_registry": {"active": checkpoint.get("active", {})}}
        retained = (prague_temporal_intent.active(archived) or prague_state_intent.active(archived)
                    if storage_active else checkpoint.get("active", {}).get("evm") == registry["active"]["evm"])
        if activation > checkpoint.get("height", 0) or not retained:
            raise LedgerError("certified-time activation is absent from the archived registry lineage")
    if height == activation:
        if time != {**ledger._state["certified_time"], "activation_height": activation}:
            raise LedgerError("activation block cannot claim an observed timestamp")
    else:
        _integer(time["height"], height, height, "certified-time snapshot height")


class Follower:
    """Replay an authenticated suffix. A checkpoint never creates a signing identity."""

    def __init__(self, directory, genesis, chain_id, policy, policy_pin, *, minimum_height=0, read_snapshot=False,
                 backend=None, certified_checkpoint=None):
        if certified_checkpoint is not None:
            if genesis.get("validator_capacity") != SOV_DYNAMIC_ROSTER_PROFILE:
                raise LedgerError("certified Genesis replay requires the dynamic native SOV roster profile")
            dynamic_sov_roster.check_profile(genesis)
            _object(certified_checkpoint, HEAD_FIELDS | {"schema", "policy_digest", "policy_version", "issued_at"},
                    "independently retained current checkpoint")
            if (certified_checkpoint["schema"], certified_checkpoint["chain_id"],
                    certified_checkpoint["policy_digest"]) != (history.ANCHOR, chain_id, policy_pin):
                raise LedgerError("independently retained checkpoint differs from the pinned chain or witness policy")
            certified_checkpoint = loads(canonical(certified_checkpoint))
        try:
            self.root = private_directory(directory, "native follower requires a private operator-owned directory")
        except ValueError as error:
            raise LedgerError(str(error)) from error
        database = self.root / "history.sqlite3"
        if database.is_symlink():
            raise LedgerError("follower database cannot be a symbolic link")
        self.db = sqlite3.connect(database, isolation_level=None)
        self.genesis, self.chain_id, self.policy, self.policy_pin = genesis, chain_id, policy, policy_pin
        self.minimum_height = minimum_height
        self.read_snapshot = read_snapshot
        self.backend = backend
        self.certified_checkpoint = certified_checkpoint
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, content BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS pages (commitment TEXT PRIMARY KEY, content BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS seals (height INTEGER PRIMARY KEY, content BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS archive (height INTEGER PRIMARY KEY, id TEXT NOT NULL, content BLOB NOT NULL);
            """)
            trust = {"chain_id": chain_id, "witness_policy": policy_pin}
            if certified_checkpoint is not None:
                trust["certified_checkpoint"] = certified_checkpoint
            binding = canonical(trust)
            self.db.execute("INSERT OR IGNORE INTO settings VALUES ('binding',?)", (binding,))
            if self.db.execute("SELECT content FROM settings WHERE name='binding'").fetchone()[0] != binding:
                raise LedgerError("follower trust configuration differs from the retained chain")
            self.db.execute("BEGIN")
            self._reload()
            if not read_snapshot:
                self.db.commit()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @contextmanager
    def _write(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def _page(self, commitment):
        row = self.db.execute("SELECT content FROM pages WHERE commitment=?", (commitment,)).fetchone()
        if row is None:
            raise LedgerError("missing retained state page")
        return loads(row[0])

    def _reload(self):
        saved = self.db.execute("SELECT content FROM settings WHERE name='base'").fetchone()
        self.witness_keys = set()
        self.valid_until = 0
        if saved and self.certified_checkpoint is not None:
            document = _object(loads(saved[0]), {"bundle"}, "retained certified Genesis checkpoint")
            rows = self.db.execute("SELECT height,content FROM seals ORDER BY height")
            try:
                self.ledger, self.witness_keys = self._replay_prefix(
                    document["bundle"], ((height, loads(raw)) for height, raw in rows))
            finally:
                rows.close()
            self._base_record = saved
            self.base_height, self.base_tip = 0, self.chain_id
            self.valid_until = document["bundle"]["statement"]["valid_until"]
            return
        if saved:
            document = loads(saved[0])
            self.valid_until = document["bundle"]["statement"]["valid_until"]
            checked = _integer(document["accepted_at"], 0, int(time.time()), "retained verification time")
            self.ledger, self.witness_keys = restore_ledger(
                self.genesis, self.chain_id, self.policy, self.policy_pin, document["bundle"],
                document["manifest"], self._page, at_unix=checked, minimum_height=self.minimum_height,
                backend=self.backend,
            )
        else:
            self.ledger = StandardNativeLedger(self.genesis, self.backend if self.backend is not None else StandardCrypto())
            if self.ledger.chain_id != self.chain_id:
                raise LedgerError("follower genesis differs from its trusted chain ID")
        self._base_record = saved
        self.base_height = self.ledger.height
        self.base_tip = self.ledger.tip
        freshness = self.db.execute("SELECT content FROM settings WHERE name='freshness'").fetchone()
        anchor = None
        if freshness:
            renewed = loads(freshness[0])
            checked = _integer(renewed["accepted_at"], 0, int(time.time()), "retained renewal time")
            anchor, witness_keys = history.authenticate(self.policy, self.policy_pin, renewed["bundle"],
                at_unix=checked, minimum_height=self.base_height, backend=self.ledger.crypto)
            if anchor["chain_id"] != self.chain_id or witness_keys != self.witness_keys:
                raise LedgerError("renewed checkpoint uses another chain or witness set")
        reached = anchor is None or self._at_anchor(self.ledger, anchor)
        for height, raw in self.db.execute("SELECT height,content FROM seals ORDER BY height"):
            if self.certified_checkpoint is not None:
                raise LedgerError("retained seals lack the certified Genesis witness checkpoint")
            if height != self.ledger.height + 1:
                raise LedgerError("retained seal sequence has a gap")
            self.ledger = self._verify(self.ledger, loads(raw))
            if anchor is not None and self._at_anchor(self.ledger, anchor):
                reached = True
        if not reached:
            raise LedgerError("retained suffix does not prove the renewed witness head")
        if anchor is not None:
            self.valid_until = max(self.valid_until, renewed["bundle"]["statement"]["valid_until"])

    @staticmethod
    def _at_anchor(ledger, anchor):
        return (ledger.height == anchor["height"] and ledger.tip == anchor["block_id"]
                and ledger.state_commitment() == anchor["state_root"])

    @contextmanager
    def certified_blocks(self, *, newest=False, include_archive=False):
        """Bind read-only iteration to the exact replayed SQLite snapshot."""
        if self.read_snapshot:
            with self._blocks(newest, include_archive) as blocks:
                yield blocks
            return
        with self.db:
            self.db.execute("BEGIN")
            self._reload()
            with self._blocks(newest, include_archive) as blocks:
                yield blocks

    @contextmanager
    def _blocks(self, newest, include_archive):
        if include_archive and not newest:
            raise LedgerError("the checkpoint archive is authenticated in descending order")
        order = "DESC" if newest else "ASC"
        rows = self.db.execute("SELECT content FROM seals WHERE height <= ? ORDER BY height " + order,
                               (self.ledger.height,))
        suffix = (loads(raw)["native_block"] for (raw,) in rows)
        archive = self._archival_bodies()
        try:
            yield chain(suffix, archive) if include_archive else suffix
        finally:
            archive.close()
            rows.close()

    def _check_body(self, body, height, expected):
        _object(body, label="archived block body")
        if body.get("chain_id") != self.chain_id or body.get("height") != height or block_id(body) != expected:
            raise LedgerError("archived block differs from its checkpoint-linked commitment")
        parent = body.get("parent_hash")
        history._commitment(parent, "archived parent commitment")
        if height == 1 and parent != self.chain_id:
            raise LedgerError("the archived history does not reach the pinned genesis")

    def _archival_bodies(self):
        expected_height, expected = self.base_height, self.base_tip
        rows = self.db.execute("SELECT height,id,content FROM archive WHERE height <= ? ORDER BY height DESC",
                               (self.base_height,))
        try:
            for height, identity, raw in rows:
                if height != expected_height or identity != expected:
                    break
                body = loads(raw)
                self._check_body(body, height, expected)
                expected = body["parent_hash"]
                expected_height -= 1
                yield {"body": body}
        finally:
            rows.close()

    def archive_status(self):
        """Check the cached range by walking from the current independently witnessed anchor."""
        height, tip = self.base_height, self.base_tip
        for block in self._archival_bodies():
            height, tip = block["body"]["height"] - 1, block["body"]["parent_hash"]
        return height, tip

    def backfill(self, fetch, *, limit):
        """Retain a bounded, atomic page of older bodies without changing spendable state."""
        _integer(limit, 1, 48, "archive page size")
        with self._write():
            self._reload()
            if not self.base_height:
                raise LedgerError("archive retrieval needs an authenticated checkpoint")
            pending, expected = self.archive_status()
            for height in range(pending, max(0, pending - limit), -1):
                body = fetch(height)
                self._check_body(body, height, expected)
                self.db.execute("INSERT OR REPLACE INTO archive VALUES (?,?,?)", (height, expected, canonical(body)))
                expected = body["parent_hash"]
        return max(0, pending - limit) + 1

    def _verify(self, parent, seal):
        return verify_certified(parent, seal, witness_keys=self.witness_keys)

    def _replay_prefix(self, bundle, seals):
        ledger = StandardNativeLedger(self.genesis, self.backend if self.backend is not None else StandardCrypto())
        now = int(time.time())
        anchor, keys = history.authenticate(self.policy, self.policy_pin, bundle, at_unix=now,
                                            minimum_height=self.minimum_height, backend=ledger.crypto)
        if ledger.chain_id != self.chain_id or canonical(anchor) != canonical(self.certified_checkpoint):
            raise LedgerError("witness bundle differs from the independently retained current checkpoint")
        history.require_dual_family_witnesses(self.policy)
        history._observes_history(keys)(ledger, None)
        reached = False
        for height, seal in seals:
            if height != ledger.height + 1:
                raise LedgerError("retained seal sequence has a gap")
            ledger = verify_certified(ledger, seal, witness_keys=keys)
            if height == anchor["height"]:
                if not self._at_anchor(ledger, anchor):
                    raise LedgerError("certified Genesis prefix differs from the witnessed head")
                reached = True
        if not reached:
            raise LedgerError("certified Genesis prefix does not reach the witnessed head")
        history.validate_statement(bundle["statement"], self.policy, self.policy_pin,
                                   at_unix=int(time.time()), minimum_height=self.minimum_height)
        return ledger, keys

    def bootstrap_certified(self, bundle, fetch):
        """Atomically retain the full certified prefix for an explicitly pinned dynamic SOV checkpoint."""
        if self.certified_checkpoint is None:
            raise LedgerError("certified Genesis bootstrap requires an independently retained current checkpoint")
        with self._write():
            self._reload()
            record = canonical({"bundle": bundle})
            if self._base_record is not None:
                if self._base_record != (record,):
                    raise LedgerError("certified Genesis checkpoint already retained with a different bundle")
                return

            def download():
                for height in range(1, self.certified_checkpoint["height"] + 1):
                    seal = fetch(height)
                    yield height, seal
                    self.db.execute("INSERT INTO seals VALUES (?,?)", (height, canonical(seal)))

            ledger, witness_keys = self._replay_prefix(bundle, download())
            self.db.execute("INSERT INTO settings VALUES ('base',?)", (record,))
        self.ledger, self.witness_keys, self._base_record = ledger, witness_keys, (record,)
        self.valid_until = bundle["statement"]["valid_until"]

    def bootstrap(self, bundle, manifest, fetch, *, at_unix=None):
        if self.certified_checkpoint is not None:
            raise LedgerError("certified Genesis replay cannot import state pages")
        now = int(time.time()) if at_unix is None else at_unix
        with self._write():
            self._reload()
            base = self.ledger.height
            requested = set()

            def page(commitment):
                requested.add(commitment)
                known = self.db.execute("SELECT content FROM pages WHERE commitment=?", (commitment,)).fetchone()
                if known is not None:
                    return loads(known[0])
                content = fetch(commitment)
                if state_pages.object_digest(content) != commitment:
                    raise LedgerError("remote page differs from its committed digest")
                self.db.execute("INSERT INTO pages VALUES (?,?)", (commitment, canonical(content)))
                return content
            ledger, witness_keys = restore_ledger(
                self.genesis, self.chain_id, self.policy, self.policy_pin, bundle, manifest, page,
                at_unix=now, minimum_height=max(base, self.minimum_height), backend=self.backend,
            )
            if base and state_head(self.ledger) != state_head(ledger):
                raise LedgerError("replay the certified suffix before advancing the local checkpoint")
            record = canonical({"manifest": manifest, "bundle": bundle, "accepted_at": now})
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('base',?)", (record,))
            self.db.execute("DELETE FROM settings WHERE name='freshness'")
            # The new checkpoint and deletion of obsolete cached data are atomic.
            self.db.execute("DELETE FROM seals")
            self.db.execute("CREATE TEMP TABLE IF NOT EXISTS keep_pages (commitment TEXT PRIMARY KEY)")
            self.db.execute("DELETE FROM keep_pages")
            self.db.executemany("INSERT OR IGNORE INTO keep_pages VALUES (?)",
                                ((name,) for name in requested))
            self.db.execute("DELETE FROM pages WHERE commitment NOT IN (SELECT commitment FROM keep_pages)")
        self.ledger, self.witness_keys, self.base_height, self.base_tip = ledger, witness_keys, ledger.height, ledger.tip
        self._base_record = (record,)
        self.valid_until = bundle["statement"]["valid_until"]

    def renew(self, bundle, *, at_unix=None):
        """Refresh witness validity at the exact head, preserving verified transaction history."""
        if self.certified_checkpoint is not None:
            raise LedgerError("replay a newly retained current checkpoint in a separate follower directory")
        now = int(time.time()) if at_unix is None else at_unix
        with self._write():
            self._reload()
            if not self.base_height:
                raise LedgerError("renewal needs a witnessed bootstrap")
            anchor, keys = history.authenticate(self.policy, self.policy_pin, bundle, at_unix=now,
                minimum_height=self.ledger.height, backend=self.ledger.crypto)
            if anchor["chain_id"] != self.chain_id or keys != self.witness_keys or not self._at_anchor(self.ledger, anchor):
                raise LedgerError("renewal must witness the exact certified head")
            valid_until = bundle["statement"]["valid_until"]
            if valid_until <= self.valid_until:
                raise LedgerError("renewal must extend the current witness validity")
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('freshness',?)",
                            (canonical({"bundle": bundle, "accepted_at": now}),))
        self.valid_until = valid_until

    def apply(self, seal):
        with self._write():
            # Compare the durable cursor under the database write lock.
            record = self.db.execute("SELECT max(height) FROM seals").fetchone()
            floor = self.db.execute("SELECT content FROM settings WHERE name='base'").fetchone()
            # A witnessed base may replace the suffix at the same height and tip.
            # Replay must then use the witness-role constraints of that base.
            if floor != self._base_record:
                raise LedgerError("follower checkpoint changed in another process; reopen before applying")
            durable = record[0] if record[0] is not None else self.base_height
            if durable != self.ledger.height:
                raise LedgerError("follower advanced in another process; reopen before applying")
            if self.certified_checkpoint is not None and int(time.time()) >= self.valid_until:
                raise LedgerError("certified Genesis replay needs a current witnessed checkpoint")
            advanced = self._verify(self.ledger, seal)
            if self.certified_checkpoint is not None and int(time.time()) >= self.valid_until:
                raise LedgerError("certified Genesis witness expired while verifying the suffix")
            self.db.execute("INSERT INTO seals VALUES (?,?)", (advanced.height, canonical(seal)))
        self.ledger = advanced
        return state_head(advanced)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    export = modes.add_parser("publish")
    export.add_argument("--seals", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--height", type=int, required=True)
    export.add_argument("--tip", required=True)
    follower = modes.add_parser("sync")
    follower.add_argument("--storage", type=Path, required=True)
    follower.add_argument("--witness-policy", type=Path, required=True)
    follower.add_argument("--witness-pin", required=True)
    follower.add_argument("--minimum-height", type=int, default=0)
    follower.add_argument("--snapshot", type=Path)
    follower.add_argument("--bundle", type=Path)
    follower.add_argument("--certified-genesis", type=Path, metavar="INDEPENDENT_CHECKPOINT",
                          help="replay and retain a certified dynamic SOV prefix for this current independent anchor")
    follower.add_argument("--seals", type=Path)
    follower.add_argument("--through", type=int)
    follower.add_argument("--https-origin")
    for mode in (export, follower):
        mode.add_argument("--genesis", type=Path, required=True)
        mode.add_argument("--chain-id", required=True)
    args = parser.parse_args(argv)
    try:
        genesis = wallet.read_json(args.genesis)
        if args.mode == "publish":
            verifier = NativeHistory(genesis, args.chain_id, seal_reader(args.seals))
            verifier.advance(args.height, args.tip)
            print(canonical(publish(verifier.ledger, args.output)["head"]).decode())
            return
        certified_checkpoint = None
        if args.certified_genesis is not None:
            if args.snapshot is not None or args.https_origin is not None:
                parser.error("certified Genesis replay requires locally retained evidence and no state snapshot")
            if args.bundle is not None and args.seals is None:
                parser.error("certified Genesis bootstrap needs the complete local seal directory")
            if args.seals is not None and args.bundle is None and args.through is None:
                parser.error("provide the current witness bundle or a suffix with its terminal height")
            certified_checkpoint = _object(wallet.read_json(args.certified_genesis),
                                           label="independently retained current checkpoint")
        elif (args.snapshot is None) != (args.bundle is None) or (
                args.seals is not None and args.through is None):
            parser.error("provide a snapshot with its witness bundle and a suffix with its terminal height")
        if args.https_origin and (args.snapshot or args.seals):
            parser.error("choose an explicit HTTPS source or locally retained evidence")
        remote = Gateway(args.https_origin) if args.https_origin else None
        with Follower(args.storage, genesis, args.chain_id, wallet.read_json(args.witness_policy),
                      args.witness_pin, minimum_height=args.minimum_height,
                      certified_checkpoint=certified_checkpoint) as client:
            if certified_checkpoint is not None:
                if args.bundle is not None:
                    client.bootstrap_certified(wallet.read_json(args.bundle), seal_reader(args.seals))
                if not client.witness_keys:
                    parser.error("certified Genesis bootstrap needs both the witness bundle and the complete seals")
            if args.snapshot is not None:
                client.bootstrap(wallet.read_json(args.bundle), wallet.read_json(args.snapshot / "manifest.json"),
                                 lambda digest: wallet.read_json(args.snapshot / "pages" / page_name(digest)))
            if remote is not None and client.ledger.height == 0:
                client.bootstrap(remote._request("/v1/sync/bundle"), remote._request("/v1/sync/manifest"),
                                 lambda digest: remote._request("/v1/sync/page/" + page_name(digest)[:-5]))
            if args.through is not None:
                if args.seals is None and remote is None:
                    parser.error("provide a local or remote certified suffix")
                fetch = (lambda height: remote._request("/v1/sync/seal/" + str(height))) if remote else seal_reader(args.seals)
                end = _integer(args.through, client.ledger.height, MAX_INT, "terminal height")
                for number in range(client.ledger.height + 1, end + 1):
                    client.apply(fetch(number))
            print(canonical(state_head(client.ledger)).decode())
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
