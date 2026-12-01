"""Jointly renew the two pinned committees for a valueless native archive."""

import argparse
from pathlib import Path
import time

from cryptogenesis import codec, crypto, history, history_renewal, pin_floor, wallet
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS

from . import native_checkpoint as native
from .reserve_verifier import _ReplayCrypto, open_verifiers


SEATS = ("outgoing-witness", "outgoing-custodian", "incoming-witness", "incoming-custodian")
INCOMING = SEATS[2:]
INCOMING_DECISION = "native-incoming-renewal.json"
PLAN = "cryptogenesis.native-committee-renewal.v1"
APPROVAL = "cryptogenesis.native-committee-vote.v1"
BUNDLE = "cryptogenesis.native-committee-certificate.v1"


def policy_pins(chain, tip, policies):
    history._fields(policies, SEATS, "four committee policies")
    return {"chain": chain, "tip": tip, "digests": {seat: history.policy_digest(policies[seat]) for seat in SEATS}}


def commitment(pins):
    return codec.digest("native-committee-external-pins", pins)


def _message(plan, seat, operator):
    return b"CRYPTOGENESIS/native-committee-renewal/v1\0" + codec.canonical(
        {"plan": plan, "role": seat, "operator": operator})


def _profile(policy):
    n = len(policy["witnesses"])
    q = policy["witness_threshold"]
    return (q, 2 * q - n - 1, n - q, policy["minimum_height"], -policy["maximum_age_seconds"])


def _check_role_approvals(policy, approvals, plan, seat, backend, *, quorum):
    voters = policy["witnesses"]
    if type(approvals) is not dict or not quorum <= len(approvals) <= len(voters):
        raise history.HistoryError(f"missing or oversized {seat} quorum")
    for operator, signatures in approvals.items():
        account = native._role(policy, operator)
        history._fields(signatures, PQ_ONLY_ALGORITHMS, "renewal dual-PQ signatures")
        for suite in PQ_ONLY_ALGORITHMS:
            if not backend.verify(suite, account["keys"][suite], signatures[suite], _message(plan, seat, operator)):
                raise history.HistoryError(f"invalid {seat} renewal signature")


class Renewal:
    """Derive a handover from all four pinned policies and one fully replayed activation block."""

    def __init__(self, archive, possession, policies, pins, trusted_commitment, verifier):
        if commitment(pins) != trusted_commitment:
            raise history.HistoryError("independent committee and activation pins do not match")
        history._fields(pins, ("chain", "tip", "digests"), "renewal pins")
        if policy_pins(pins["chain"], pins["tip"], policies) != pins:
            raise history.HistoryError("proposed committee policy differs from the externally pinned digest")
        self.policies = policies
        self.verifier = verifier
        self.pins = pins
        self.old, self.new = [
            native.Policies(pins["chain"], policies[w], pins["digests"][w], policies[c], pins["digests"][c], verifier)
            for w, c in (SEATS[:2], INCOMING)]
        if self.new.keys & self.old.keys:
            raise history.HistoryError("full committee replacement requires disjoint old and new credentials")
        for old_seat, new_seat in zip(SEATS, INCOMING):
            old, new = policies[old_seat], policies[new_seat]
            if new["version"] != old["version"] + 1:
                raise history.HistoryError("each renewed committee must advance exactly one version")
            if any(right < left for left, right in zip(_profile(old), _profile(new))):
                raise history.HistoryError("committee renewal weakens an incumbent trust or availability bound")
        self.old_archive = native.NativeArchive(archive, possession, pins["tip"], self.old, verifier)
        self.new_archive = native.NativeArchive(archive, possession, pins["tip"], self.new, verifier)
        ledger = self.old_archive.replay(additional_keys=self.new.keys)
        if ledger.height < max(policy["minimum_height"] for policy in policies.values()):
            raise history.HistoryError("activation head is below a committee's minimum height")
        self.plan = {"schema": PLAN, "pins": pins, "height": ledger.height, "state_root": codec.digest("state", ledger.state)}

    def _check_seats(self, votes, roles):
        history._fields(votes, roles, "requested committee quorums")
        for seat in roles:
            policy = self.policies[seat]
            _check_role_approvals(policy, votes[seat], self.plan, seat, self.verifier, quorum=policy["witness_threshold"])

    def vote(self, state, seat, operator, keys, *, incoming=None):
        if seat not in SEATS:
            raise history.HistoryError("unknown renewal role")
        outgoing = seat in SEATS[:2]
        if outgoing:
            self._check_seats(incoming, INCOMING)
        policy = self.policies[seat]
        role = native._role(policy, operator)
        marker = native.RETIRED if outgoing else INCOMING_DECISION
        committees = self.old if outgoing else self.new
        with history_renewal._state_lock(state) as directory:
            path = directory / marker
            try:
                previous = history_renewal._load_private(path)
            except FileNotFoundError:
                previous = None
            if previous is not None:
                history._fields(previous, ("schema", "plan", "seat", "operator", "signatures"), "durable committee vote")
                if (previous["schema"] != APPROVAL or codec.canonical(previous["plan"]) != codec.canonical(self.plan)
                        or (previous["seat"], previous["operator"]) != (seat, operator)):
                    raise history.HistoryError("operator already sealed a different renewal decision")
                _check_role_approvals(policy, {operator: previous["signatures"]}, self.plan, seat, self.verifier, quorum=1)
                return previous
            now = int(time.time())
            filename = native.WITNESS if seat.endswith("-witness") else native.CUSTODIAN
            retained = native._read(directory / filename, committees, operator, now)
            if retained is None or not self._at_activation(retained["anchor"]):
                raise history.HistoryError("operator lacks its protected floor at the exact activation head")
            statement = retained["proof"]["statement"]
            history.validate_statement(statement, committees.witnesses, committees.witness_digest, at_unix=now,
                                       minimum_height=self.plan["height"])
            if history.retained_anchor(statement) != retained["anchor"]:
                raise history.HistoryError("operator's signed checkpoint differs from its floor")
            if filename == native.CUSTODIAN:
                committees.authenticate(retained["proof"], now, self.verifier)
            else:
                evidence = retained["proof"]
                if evidence["schema"] != history.FRAGMENT or evidence["witness"] != operator:
                    raise history.HistoryError("incorrect protected witness receipt")
                history._fields(evidence["signatures"], PQ_ONLY_ALGORITHMS, "witness checkpoint signatures")
                for suite, signature in evidence["signatures"].items():
                    if not self.verifier.verify(suite, role["keys"][suite], signature, history.checkpoint_message(statement)):
                        raise history.HistoryError("invalid protected witness receipt")
            signatures = wallet.sign_message(crypto.OpenSSLCrypto(), keys, _message(self.plan, seat, operator), policy=role)
            _check_role_approvals(policy, {operator: signatures}, self.plan, seat, self.verifier, quorum=1)
            proof = {"schema": APPROVAL, "plan": self.plan, "seat": seat, "operator": operator, "signatures": signatures}
            pin_floor._recovery_freshness(now, statement["valid_until"])
            wallet.write_json(path, proof)
            return proof

    def _at_activation(self, anchor):
        return (anchor["block_id"], anchor["state_root"], anchor["height"]) == (
            self.pins["tip"], self.plan["state_root"], self.plan["height"])

    def assemble(self, fragments, *, ready_only=False):
        roles = INCOMING if ready_only else SEATS
        values = {seat: {} for seat in roles}
        for vote in fragments:
            history._fields(vote, ("schema", "plan", "seat", "operator", "signatures"), "committee vote")
            seat, operator = vote["seat"], vote["operator"]
            if (vote["schema"] != APPROVAL or codec.canonical(vote["plan"]) != codec.canonical(self.plan)
                    or type(seat) is not str or seat not in values or type(operator) is not str
                    or operator in values[seat]):
                raise history.HistoryError("mixed or duplicate committee vote")
            values[seat][operator] = vote["signatures"]
        self._check_seats(values, roles)
        return values if ready_only else {"schema": BUNDLE, "plan": self.plan, "votes": values}

    def verify(self, bundle):
        history._fields(bundle, ("schema", "plan", "votes"), "committee renewal certificate")
        if bundle["schema"] != BUNDLE or codec.canonical(bundle["plan"]) != codec.canonical(self.plan):
            raise history.HistoryError("certificate does not name the exact replayed handover")
        self._check_seats(bundle["votes"], SEATS)
        return codec.digest("native-committee-certificate", bundle)

    def install(self, state, bundle, checkpoint, challenge, responses):
        """Atomically advance an existing client after live incoming witness and custodian confirmation."""
        certificate = self.verify(bundle)
        with history_renewal._state_lock(state) as directory:
            now = int(time.time())
            path = directory / native.RECOVERY
            try:
                record = history_renewal._load_private(path)
            except FileNotFoundError as exc:
                raise history.HistoryError("renewal requires an independently installed old client floor") from exc
            # A retried commit uses the current policy's own floor and the same activation head.
            already_new = record.get("pin_policy_digest") == self.new.pin_digest
            current = self.new if already_new else self.old
            prior = native._read(path, current, "recovery", now)["anchor"]
            if already_new and not self._at_activation(prior):
                raise history.HistoryError("client already advanced beyond this committee handover")
            evidence = directory / ("native-renewal-" + certificate.replace(":", "-") + ".json")
            try:
                saved = history_renewal._load_private(evidence)
            except FileNotFoundError:
                if already_new:
                    raise history.HistoryError("incoming client has no retained certificate for this handover")
                saved = None
            else:
                if codec.canonical(saved) != codec.canonical(bundle):
                    raise history.HistoryError("saved rotation certificate differs from its commitment")
            fresh = self.new_archive.verify(checkpoint, challenge, responses, at_unix=now)
            target = fresh["anchor"]
            history._check_previous(target, prior)
            self.old_archive.replay(floors=[prior, target], additional_keys=self.new.keys)
            # Keep certificate evidence first. An interruption here cannot activate the successor.
            if saved is None:
                wallet.write_json(evidence, bundle)
            verified = pin_floor._recovery_freshness(now, fresh["valid_until"])
            fresh["verified_at"] = verified
            proof = {"checkpoint": checkpoint, "challenge": challenge, "responses": responses, "receipt": fresh}
            native._write(path, self.new, "recovery", target, verified, proof)
            return {"certificate": certificate, "prior": prior, "current": target, "balances": fresh["balances"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pins_cmd = commands.add_parser("pins", help="prepare proposed public policy digests for out-of-band authentication")
    pins_cmd.add_argument("--chain", required=True)
    pins_cmd.add_argument("--tip", required=True)
    pins_cmd.add_argument("--policies", type=Path, required=True)
    pins_cmd.add_argument("--output", type=Path, required=True)
    for command in ("plan", "vote", "ready", "assemble", "verify", "install"):
        item = commands.add_parser(command)
        for name in ("archive", "genesis-possession", "policies", "pins", "sqisign-archive", "faest-archive"):
            item.add_argument("--" + name, type=Path, required=True)
        item.add_argument("--pins-digest", required=True)
        item.add_argument("--cmake-root", type=Path)
        item.add_argument("--output", type=Path)
        if command in ("vote", "install"):
            item.add_argument("--state", type=Path, required=True)
        if command == "vote":
            item.add_argument("--seat", choices=SEATS, required=True)
            item.add_argument("--operator", required=True)
            item.add_argument("--wallet", type=Path, required=True)
            item.add_argument("--ready", type=Path)
        if command in ("ready", "assemble"):
            item.add_argument("--fragment", type=Path, action="append", required=True)
        if command in ("verify", "install"):
            item.add_argument("--certificate", type=Path, required=True)
        if command == "install":
            item.add_argument("--checkpoint", type=Path, required=True)
            item.add_argument("--challenge", type=Path, required=True)
            item.add_argument("--response", type=Path, action="append", required=True)
    args = parser.parse_args(argv)
    read = wallet.read_json
    try:
        if args.command == "pins":
            pins = policy_pins(args.chain, args.tip, read(args.policies))
            wallet.write_json(args.output, pins)
            print(commitment(pins))
            return
        with open_verifiers(args.sqisign_archive, args.faest_archive, cmake_root=args.cmake_root) as providers:
            renewal = Renewal(args.archive, read(args.genesis_possession), read(args.policies),
                              read(args.pins), args.pins_digest, _ReplayCrypto(*providers))
            if args.command == "plan":
                result = renewal.plan
            elif args.command == "vote":
                keys = wallet.load_wallet(args.wallet, crypto.OpenSSLCrypto())
                result = renewal.vote(args.state, args.seat, args.operator, keys,
                                      incoming=read(args.ready) if args.ready else None)
            elif args.command in ("ready", "assemble"):
                if len(args.fragment) > len(SEATS) * 8:
                    raise history.HistoryError("too many approval fragments")
                result = renewal.assemble([read(path) for path in args.fragment], ready_only=args.command == "ready")
            elif args.command == "verify":
                result = {"certificate": renewal.verify(read(args.certificate)), "plan": renewal.plan}
            else:
                if len(args.response) > 8:
                    raise history.HistoryError("too many custodian responses")
                challenge = history_renewal._load_private(args.challenge)
                result = renewal.install(args.state, read(args.certificate), read(args.checkpoint),
                                         challenge, [read(path) for path in args.response])
        if args.output:
            wallet.write_json(args.output, result)
        else:
            print(codec.canonical(result).decode("ascii"))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"committee renewal refused: {exc}\n")


if __name__ == "__main__":
    main()
