"""Prepare and assemble a public commissioning receipt without custody keys."""

from argparse import ArgumentParser
from base64 import b64encode
from pathlib import Path
from time import time

from cryptogenesis.ledger import LedgerError, _identifier, _object
from cryptogenesis.wallet import read_json, write_json

from . import commerce_admission, compute_admission, financial_continuity
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger


REQUEST = "sovereign.financial-commissioning-request.v1"


def _scope(args, ledger, observed_at):
    review_scope = {"release": args.release_sha, "topology": args.topology_sha256, "at_unix": observed_at}
    compute = None
    if args.compute_review:
        compute = compute_admission.verify(ledger, read_json(args.compute_review), **review_scope)
    commerce = (
        commerce_admission.verify(ledger, read_json(args.commerce_review), core_review=compute, **review_scope)
        if args.commerce_review else None
    )
    scope = {
        "release_sha": args.release_sha,
        "topology_sha256": args.topology_sha256,
        "at_unix": observed_at,
        "compute_review": compute,
        "commerce_review": commerce,
        "founding_package": args.founding_package,
    }
    if args.repository_release is not None:
        from . import repository_financial_admission

        release = read_json(args.repository_release)
        repository_financial_admission.verify_release_scope(release)
        scope.update(repository_release=release, repository_policy_pin=args.publication_policy_pin)
    opening = (args.opening_witness_policy, args.opening_witness_pin, args.opening_checkpoint)
    if any(value is not None for value in opening):
        if any(value is None for value in opening):
            raise LedgerError("opening witness requires the policy, independent pin and signed checkpoint")
        scope["first_witness"] = read_json(opening[0]), opening[1], read_json(opening[2])
    return scope


def signing_request(statement):
    return {"schema": REQUEST, "statement": statement,
            "transcript_base64": b64encode(financial_continuity.message(statement)).decode("ascii")}


def assemble(initial, policy, statement, fragments, *, allow_incomplete=False):
    """Validate each detached response and assemble a receipt at quorum."""
    signatures = {}
    for fragment in fragments:
        _object(fragment, {"authority", "signatures"}, "detached authority fragment")
        authority = _identifier(fragment["authority"], "commissioning authority")
        if authority in signatures:
            raise LedgerError("duplicate commissioning authority")
        signatures[authority] = fragment["signatures"]
    if financial_continuity.verify_authority_signatures(
        initial, policy, statement, signatures, allow_incomplete=allow_incomplete,
    ):
        return {"statement": statement, "signatures": signatures}
    return None


def main(argv=None):
    shared = ArgumentParser(add_help=False)
    shared.add_argument("--genesis", type=Path, required=True)
    shared.add_argument("--chain-id", required=True)
    shared.add_argument("--release-sha", required=True)
    shared.add_argument("--topology-sha256", required=True)
    shared.add_argument("--policy", type=Path, required=True)
    shared.add_argument("--approval", type=Path, required=True)
    shared.add_argument("--founding-package", type=Path, required=True)
    shared.add_argument("--repository-release", type=Path, help="independently retained immutable successor release scope")
    shared.add_argument("--publication-policy-pin", help="separately retained native admission policy commitment")
    shared.add_argument("--first-seal", type=Path, required=True)
    shared.add_argument("--opening-witness-policy", type=Path, help="separately enrolled opening witness policy")
    shared.add_argument("--opening-witness-pin", help="independently retained opening witness policy commitment")
    shared.add_argument("--opening-checkpoint", type=Path, help="signed witness of the first certified block")
    shared.add_argument("--compute-review", type=Path)
    shared.add_argument("--commerce-review", type=Path)
    shared.add_argument("--output", type=Path, required=True)
    parser = ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest="operation", required=True)
    operations.add_parser("prepare", parents=[shared], help="Verify the first certificate and export an unsigned request.")
    assembly = operations.add_parser("assemble", parents=[shared], help="Verify detached authority signatures.")
    assembly.add_argument("--request", type=Path, required=True)
    assembly.add_argument("--fragment", type=Path, action="append", required=True)
    args = parser.parse_args(argv)

    try:
        ledger = StandardNativeLedger(read_json(args.genesis), StandardCrypto())
        if ledger.chain_id != args.chain_id:
            raise LedgerError("genesis differs from the independent chain identity")
        policy, approval, first = (read_json(path) for path in (args.policy, args.approval, args.first_seal))
        now = int(time())
        if args.operation == "prepare":
            statement = financial_continuity.prepare(ledger, first, policy, approval, **_scope(args, ledger, now))
            write_json(args.output, signing_request(statement))
            return

        request = _object(read_json(args.request), {"schema", "statement", "transcript_base64"}, "commissioning request")
        observed_at = financial_continuity.observation_time({"statement": request["statement"], "signatures": {}}, now)
        expected = financial_continuity.prepare(ledger, first, policy, approval, **_scope(args, ledger, observed_at))
        if request != signing_request(expected):
            raise LedgerError("commissioning request differs from the exact verified founding transcript")
        if len(args.fragment) > len(policy["authorities"]):
            raise LedgerError("too many detached authority fragments")
        write_json(args.output, assemble(ledger, policy, expected, [read_json(path) for path in args.fragment]))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
