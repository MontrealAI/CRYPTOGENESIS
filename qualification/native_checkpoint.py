"""Independent witnessed recovery of a valueless UnifiedLedger archive."""

import argparse
from pathlib import Path
import time

from cryptogenesis import archive, codec, crypto, history, history_renewal, pin_floor, wallet
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS

from .reserve_verifier import _ReplayCrypto, open_verifiers
from .unified_rules import UnifiedLedger


WITNESS = "native-witness.json"
CUSTODIAN = "native-custodian.json"
RECOVERY = "native-recovery.json"
RETIRED = "native-outgoing-renewal.json"


def require_active(directory):
    """Keep all incumbent signing paths closed after a durable outgoing handover vote."""
    marker = directory / RETIRED
    if marker.exists() or marker.is_symlink():
        raise history.HistoryError("operator has sealed its outgoing committee renewal")
STATE_SCHEMA = "cryptogenesis.unified-checkpoint-state.v1"
RECEIPT = "cryptogenesis.unified-checkpoint-recovery.v1"


class Policies:
    """Bind both independently managed committees to one pinned native genesis."""

    def __init__(self, chain, witnesses, witness_digest, custodians, pin_digest, verifier):
        history._commitment(chain, "independently trusted native genesis")
        witness_keys = pin_floor._policy(witnesses, witness_digest, pin_digest, verifier)
        pin_keys = pin_floor._policy(custodians, pin_digest, witness_digest, verifier)
        if witnesses["chain_id"] != chain or custodians["chain_id"] != chain:
            raise history.HistoryError("the two independently pinned policies must name the native genesis")
        if witness_keys & pin_keys:
            raise history.HistoryError("checkpoint witness and pin custodian keys must be disjoint")
        self.chain = chain
        self.witnesses = witnesses
        self.witness_digest = witness_digest
        self.custodians = custodians
        self.pin_digest = pin_digest
        self.keys = witness_keys | pin_keys

    @property
    def pins(self):
        return self.custodians, self.pin_digest, self.witness_digest

    def authenticate(self, checkpoint, at_unix, verifier, previous=None):
        anchor, _ = history.authenticate(self.witnesses, self.witness_digest, checkpoint,
                                         at_unix=at_unix, previous=previous, backend=verifier)
        return anchor

    def anchor(self, anchor):
        history._check_previous(anchor, anchor)
        if (anchor["chain_id"], anchor["policy_digest"], anchor["policy_version"]) != (
            self.chain, self.witness_digest, self.witnesses["version"]
        ):
            raise history.HistoryError("retained native anchor names a different policy or genesis")


class NativeArchive:
    """Replay certificates and genesis possession using a public-only reserve backend."""

    def __init__(self, path, possession, tip, policies, verifier):
        history._commitment(tip, "independently trusted native tip")
        if type(verifier) is not _ReplayCrypto:
            raise history.HistoryError("native history requires the detached public reserve verifier")
        self.path = path
        self.possession = possession
        self.tip = tip
        self.policies = policies
        self.verifier = verifier

    def replay(self, anchor=None, *, floors=(), additional_keys=()):
        observed = history._observes_history(self.policies.keys.union(additional_keys), *floors, anchor)

        def observe(ledger, block):
            if block is None:
                ledger.verify_genesis_possession(self.possession)
            observed(ledger, block)

        if anchor is not None and anchor["block_id"] != self.tip:
            raise history.HistoryError("witnessed block does not match the independently trusted native tip")
        ledger = archive.verify_archive(self.path, expected_chain_id=self.policies.chain, expected_tip=self.tip,
                                        observe_state=observe, ledger_type=UnifiedLedger, crypto=self.verifier)
        if anchor is not None and ledger.height != anchor["height"]:
            raise history.HistoryError("native archive does not end at the witnessed height")
        return ledger

    def prepare(self, *, issued_at, valid_until):
        ledger = self.replay()
        statement = {"schema": history.STATEMENT, "chain_id": ledger.chain_id,
                     "policy_digest": self.policies.witness_digest,
                     "policy_version": self.policies.witnesses["version"], "height": ledger.height,
                     "block_id": ledger.tip, "state_root": codec.digest("state", ledger.state),
                     "issued_at": issued_at, "valid_until": valid_until}
        self._statement(statement, issued_at)
        return statement

    def _statement(self, statement, at_unix):
        history.validate_statement(statement, self.policies.witnesses, self.policies.witness_digest,
                                   at_unix=at_unix, minimum_height=self.policies.custodians["minimum_height"])
        return history.retained_anchor(statement)

    def approve(self, state, statement, identity, keyset, *, initialize=False):
        """Replay against local pins and durably retain the witness floor before exporting approval."""
        _role(self.policies.witnesses, identity)
        with history_renewal._state_lock(state) as directory:
            require_active(directory)
            now = int(time.time())
            target = directory / WITNESS
            previous = self._operator_floor(target, identity, now, initialize)
            anchor = self._statement(statement, now)
            history._check_previous(anchor, previous)
            self.replay(anchor, floors=[previous])
            approval = history._sign(identity, keyset, statement, self.policies.witnesses, crypto.OpenSSLCrypto())
            authorized = pin_floor._recovery_freshness(now, statement["valid_until"])
            _write(target, self.policies, identity, anchor, authorized, approval)
        return approval

    def retain(self, state, checkpoint, identity, *, initialize=False):
        """Install a witness-approved floor on a separate custodian's protected state."""
        _role(self.policies.custodians, identity)
        with history_renewal._state_lock(state) as directory:
            require_active(directory)
            now = int(time.time())
            target = directory / CUSTODIAN
            previous = self._operator_floor(target, identity, now, initialize)
            anchor = self.policies.authenticate(checkpoint, now, self.verifier, previous)
            self._statement(checkpoint["statement"], now)
            self.replay(anchor, floors=[previous])
            authorized = pin_floor._recovery_freshness(now, checkpoint["statement"]["valid_until"])
            _write(target, self.policies, identity, anchor, authorized, checkpoint)
        return anchor

    def _operator_floor(self, target, identity, now, initialize):
        retained = _read(target, self.policies, identity, now)
        if retained is None and not initialize:
            raise history.HistoryError("operator lacks its protected native floor or first-enrollment authorization")
        return retained["anchor"] if retained else None

    def verify(self, checkpoint, request, responses, *, at_unix, previous=None):
        """Replay an exact native head authorized by both externally pinned committees."""
        pin_floor._check_challenge(request, *self.policies.pins, at_unix)
        if type(responses) is not list:
            raise history.HistoryError("pin responses must be a list")
        floors = pin_floor._verify_responses(responses, request, self.policies.custodians, at_unix, self.verifier)
        anchor = self.policies.authenticate(checkpoint, at_unix, self.verifier, previous)
        self._statement(checkpoint["statement"], at_unix)
        retained_by = pin_floor._require_exact_floor(anchor, floors, self.policies.custodians)
        at_height = {}
        for floor in (*floors.values(), previous, anchor):
            if floor is None:
                continue
            self.policies.anchor(floor)
            history._check_previous(anchor, floor)
            existing = at_height.setdefault(floor["height"], floor)
            if any(floor[field] != existing[field] for field in ("block_id", "state_root")):
                raise history.HistoryError("independent floors conflict at the same native height")
        ledger = self.replay(anchor, floors=at_height.values())
        return {"schema": RECEIPT, "verified": True, "anchor": anchor, "previous_anchor": previous,
                "retained_by": retained_by, "pin_policy_digest": self.policies.pin_digest,
                "challenge_digest": codec.digest("independent-pin-floor-challenge", request),
                "verified_at": at_unix, "valid_until": min(checkpoint["statement"]["valid_until"],
                                                           request["valid_until"]),
                "balances": {name: account["balance"] for name, account in ledger.state["accounts"].items()},
                "validator_count": len(ledger.state["validators"]), "production_qualification": False}

    def audit(self, proof, *, at_unix, previous=None):
        """Reproduce an archived receipt at its independently supplied historical time."""
        history._fields(proof, ("checkpoint", "challenge", "responses", "receipt"), "native recovery proof")
        receipt = self.verify(proof["checkpoint"], proof["challenge"], proof["responses"],
                              at_unix=at_unix, previous=previous)
        if receipt != proof["receipt"]:
            raise history.HistoryError("replayed native checkpoint does not match the recorded receipt")
        return receipt | {"historical_audit": True}

    def recover(self, state, checkpoint, request, responses):
        """Publish proof and pointer atomically under a local monotone trust-state lock."""
        with history_renewal._state_lock(state) as directory:
            now = int(time.time())
            target = directory / RECOVERY
            retained = _read(target, self.policies, "recovery", now)
            previous = retained["anchor"] if retained else None
            receipt = self.verify(checkpoint, request, responses, at_unix=now, previous=previous)
            authorized = pin_floor._recovery_freshness(now, receipt["valid_until"])
            receipt["verified_at"] = authorized
            proof = {"checkpoint": checkpoint, "challenge": request, "responses": responses, "receipt": receipt}
            _write(target, self.policies, "recovery", receipt["anchor"], authorized, proof)
        return receipt


def _role(policy, identity):
    if type(identity) is not str or identity not in policy["witnesses"]:
        raise history.HistoryError("unknown independent native checkpoint operator")
    return policy["witnesses"][identity]


def _read(path, policies, identity, now):
    try:
        state = history_renewal._load_private(path)
    except FileNotFoundError:
        return None
    history._fields(state, ("schema", "operator", "pin_policy_digest", "anchor", "verified_at", "proof"),
                    "protected native checkpoint state")
    if (state["schema"], state["operator"], state["pin_policy_digest"]) != (STATE_SCHEMA, identity, policies.pin_digest):
        raise history.HistoryError("native checkpoint state names a different operator or pin policy")
    policies.anchor(state["anchor"])
    history._integer(state["verified_at"], state["anchor"]["issued_at"], "retained native verification time")
    history._integer(now, state["verified_at"], "native checkpoint clock moved backwards")
    return state


def _write(path, policies, identity, anchor, now, proof):
    wallet.write_json(path, {"schema": STATE_SCHEMA, "operator": identity, "pin_policy_digest": policies.pin_digest,
                             "anchor": anchor, "verified_at": now, "proof": proof}, replace=True)


def respond(state, policies, request, identity, keyset):
    """Sign the previously retained witness-approved floor for one live challenge."""
    standard = crypto.OpenSSLCrypto()
    role = _role(policies.custodians, identity)
    with history_renewal._state_lock(state) as directory:
        require_active(directory)
        now = int(time.time())
        pin_floor._check_challenge(request, *policies.pins, now)
        retained = _read(directory / CUSTODIAN, policies, identity, now)
        if retained is None:
            raise history.HistoryError("custodian has no protected native checkpoint")
        anchor = policies.authenticate(retained["proof"], now, standard)
        if anchor != retained["anchor"] or anchor["height"] < policies.custodians["minimum_height"]:
            raise history.HistoryError("stored custodian state lacks its exact witness authorization")
        statement = {"schema": pin_floor.RESPONSE, "challenge": request, "authority": identity,
                     "anchor": anchor, "signed_at": now}
        signatures = wallet.sign_message(standard, keyset, pin_floor._message(statement), policy=role)
        if set(signatures) != set(PQ_ONLY_ALGORITHMS):
            raise history.HistoryError("custodian wallet lacks both approved PQ credentials")
        pin_floor._recovery_freshness(now, min(request["valid_until"], retained["proof"]["statement"]["valid_until"]))
        return {"statement": statement, "signatures": signatures}


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "approve", "retain", "challenge", "respond", "verify", "recover", "audit"):
        item = commands.add_parser(command)
        item.add_argument("--chain", required=True)
        item.add_argument("--policy", type=Path, required=True)
        item.add_argument("--policy-digest", required=True)
        item.add_argument("--pin-policy", type=Path, required=True)
        item.add_argument("--pin-policy-digest", required=True)
        if command in ("prepare", "approve", "retain", "verify", "recover", "audit"):
            item.add_argument("--archive", type=Path, required=True)
            item.add_argument("--genesis-possession", type=Path, required=True)
            item.add_argument("--tip", required=True)
            item.add_argument("--sqisign-archive", type=Path, required=True)
            item.add_argument("--faest-archive", type=Path, required=True)
            item.add_argument("--cmake-root", type=Path)
        if command in ("prepare", "challenge"):
            item.add_argument("--lifetime", type=int, default=300)
        if command in ("approve", "retain", "respond", "recover"):
            item.add_argument("--state", type=Path, required=True)
        if command in ("approve", "retain", "respond"):
            item.add_argument("--operator", required=True)
        if command in ("approve", "retain"):
            item.add_argument("--initialize", action="store_true", help="allow the initial operator ceremony")
        if command in ("approve", "respond"):
            item.add_argument("--wallet", type=Path, required=True)
        if command == "approve":
            item.add_argument("--statement", type=Path, required=True)
        if command in ("retain", "verify", "recover"):
            item.add_argument("--checkpoint", type=Path, required=True)
        if command in ("respond", "verify", "recover"):
            item.add_argument("--challenge", type=Path, required=True)
        if command in ("verify", "recover"):
            item.add_argument("--response", type=Path, action="append", required=True)
        if command == "audit":
            item.add_argument("--proof", type=Path, required=True)
            item.add_argument("--at-unix", type=int, required=True)
            item.add_argument("--previous-anchor", type=Path)
        item.add_argument("--output", type=Path, required=command in ("prepare", "approve", "challenge", "respond"))
    return parser


def _archive_command(args, sources):
    with open_verifiers(args.sqisign_archive, args.faest_archive, cmake_root=args.cmake_root) as verifiers:
        backend = _ReplayCrypto(*verifiers)
        policies = Policies(*sources, backend)
        native = NativeArchive(args.archive, wallet.read_json(args.genesis_possession), args.tip, policies, backend)
        if args.command == "prepare":
            now = int(time.time())
            return native.prepare(issued_at=now, valid_until=now + args.lifetime)
        if args.command == "approve":
            keyset = wallet.load_wallet(args.wallet, crypto.OpenSSLCrypto())
            return native.approve(args.state, wallet.read_json(args.statement), args.operator, keyset,
                                  initialize=args.initialize)
        if args.command == "audit":
            previous = wallet.read_json(args.previous_anchor) if args.previous_anchor else None
            return native.audit(wallet.read_json(args.proof), at_unix=args.at_unix, previous=previous)
        checkpoint = wallet.read_json(args.checkpoint)
        if args.command == "retain":
            return native.retain(args.state, checkpoint, args.operator, initialize=args.initialize)
        if len(args.response) > 8:
            raise history.HistoryError("provide at most eight pin responses")
        request = history_renewal._load_private(args.challenge)
        responses = [wallet.read_json(path) for path in args.response]
        if args.command == "recover":
            return native.recover(args.state, checkpoint, request, responses)
        now = int(time.time())
        result = native.verify(checkpoint, request, responses, at_unix=now)
        result["verified_at"] = pin_floor._recovery_freshness(now, result["valid_until"])
        return result


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        sources = (args.chain, wallet.read_json(args.policy), args.policy_digest,
                   wallet.read_json(args.pin_policy), args.pin_policy_digest)
        if args.command in ("challenge", "respond"):
            standard = crypto.OpenSSLCrypto()
            policies = Policies(*sources, standard)
            if args.command == "challenge":
                result = pin_floor.challenge(*policies.pins, at_unix=int(time.time()), lifetime=args.lifetime)
            else:
                keyset = wallet.load_wallet(args.wallet, standard)
                result = respond(args.state, policies, wallet.read_json(args.challenge), args.operator, keyset)
        else:
            result = _archive_command(args, sources)
        if args.output is not None:
            wallet.write_json(args.output, result)
        else:
            print(codec.canonical(result).decode("ascii"))
        return 0
    except (OSError, ValueError) as exc:
        parser.exit(2, f"native checkpoint refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
