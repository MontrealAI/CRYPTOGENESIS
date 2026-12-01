"""Prepare and check device-independent signing transcripts without importing a key."""

from argparse import ArgumentParser
from base64 import b64encode
from pathlib import Path

from . import custody, governance, wallet
from .codec import canonical
from .crypto import SUPPORTED_ALGORITHMS


def prepare(ledger, request, approved, role, algorithm, purpose, *, member=None):
    """Resolve the exact enrolled key and protocol message from trusted history."""
    custody._commitment(approved, "approved request")
    if role == "account":
        body, authorization, proof = custody._resolve(ledger, request, approved)
        public = custody._eligible_key(ledger, authorization, proof, purpose, algorithm)
        message = custody._transaction_message(body, purpose)
        receipt = custody._receipt_message
        fragment = {"schema": custody.FRAGMENT_SCHEMA, "request_id": approved, "algorithm": algorithm,
                    "purpose": purpose}
    elif role == "governance":
        _, body, requirements = governance._resolve(ledger, request, approved)
        public = governance._eligible_key(ledger, body, requirements, member, algorithm, purpose)
        message = governance._message(body, purpose)
        receipt = governance._receipt_message
        fragment = {"schema": governance.FRAGMENT_SCHEMA, "request_id": approved, "validator": member,
                    "algorithm": algorithm, "purpose": purpose}
    else:
        raise ValueError("unknown detached signing role")
    return public, message, receipt, fragment


def exchange(ledger, request, approved, role, algorithm, purpose, *, member=None, signature=None, receipt=None):
    public, message, receipt_message, fragment = prepare(
        ledger, request, approved, role, algorithm, purpose, member=member,
    )
    if signature is not None:
        if not ledger.crypto.verify(algorithm, public, signature, message):
            raise ValueError("device signature does not match the enrolled key and exact transcript")
        fragment["signature"] = signature
        message = receipt_message(fragment)
    if receipt is not None:
        if signature is None or not ledger.crypto.verify(algorithm, public, receipt, message):
            raise ValueError("device receipt does not bind the signed fragment")
        return {**fragment, "receipt": receipt}
    return {"schema": "cryptogenesis.external-signing-transcript.v1", "stage": "receipt" if signature else "signature",
            "algorithm": algorithm, "public_key": public, "request_id": approved,
            "message_base64": b64encode(message).decode("ascii")}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    custody._pinned_arguments(parser)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--approved-request", required=True)
    parser.add_argument("--role", choices=("account", "governance"), required=True)
    parser.add_argument("--member", help="governance approver or proof-of-possession role")
    parser.add_argument("--purpose", choices=("authorize", "approve", "proof"), required=True)
    parser.add_argument("--algorithm", choices=tuple(SUPPORTED_ALGORITHMS), required=True)
    parser.add_argument("--signature", type=Path, help="device-produced Base64 signature as a JSON string")
    parser.add_argument("--receipt", type=Path, help="device-produced Base64 receipt as a JSON string")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if bool(args.member) != (args.role == "governance"):
        parser.error("provide a member identity for governance fragments")
    try:
        ledger = custody.load_pinned_history(args.archive, args.expected_chain_id, args.expected_tip)
        result = exchange(ledger, wallet.read_json(args.request), args.approved_request, args.role,
                          args.algorithm, args.purpose, member=args.member,
                          signature=wallet.read_json(args.signature) if args.signature else None,
                          receipt=wallet.read_json(args.receipt) if args.receipt else None)
        wallet.write_json(args.output, result)
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical({"output": str(args.output)}).decode())


if __name__ == "__main__":
    main()
