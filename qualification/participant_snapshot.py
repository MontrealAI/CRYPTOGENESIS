"""Publish a public native explorer snapshot or inspect a detached transfer at an independently pinned head."""

from argparse import ArgumentParser
import json
from pathlib import Path

from cryptogenesis import custody
from cryptogenesis.wallet import read_json

from .live_migration_campaign import replay
from .reserve_verifier import _ReplayCrypto, open_verifiers


def public_state(ledger, seal):
    """Export only display data. Account key material and signing envelopes are omitted."""
    state = ledger.state
    accounts = {name: {"balance": str(account["balance"]), "nonce": str(account["nonce"]),
                       "version": account["policy"]["version"]} for name, account in sorted(state["accounts"].items())}
    row = {"height": ledger.height, "tip": ledger.tip, "accounts": accounts,
           "members": sorted(state["validators"]), "quorum": ledger.quorum,
           "active": list(ledger.active_algorithms), "retired": list(state["retired_families"])}
    if seal is not None:
        block = seal["native_block"]
        tx, = block["body"]["transactions"]
        body = tx["body"]
        details = {key: str(value) for key, value in body["payload"].items()
                   if key in {"amount", "to", "validator", "incoming", "outgoing", "family", "algorithm"}}
        row.update(kind=body["kind"], actor=body["actor"], details=details, round=seal["precommits"]["round"],
                   voters=sorted(block["certificate"]))
    return row


def inspect(directory, crypto, chain_id, tip, request=None):
    rows = []
    reviewed = None

    def capture(ledger, seal):
        nonlocal reviewed
        rows.append(public_state(ledger, seal))
        if ledger.tip == tip and request is not None:
            result = custody.inspect_request(ledger, request)
            if result["transaction"]["kind"] != "transfer":
                raise ValueError("participant wallet accepts transfer requests only")
            reviewed = {key: result[key] for key in ("request_id", "anchor", "transaction")}

    verified = replay(directory, crypto, chain_id, tip, observe_certified=capture)
    if request is not None:
        if reviewed is None:
            raise ValueError("request has no matching verified head")
        return reviewed
    return {"schema": "cryptogenesis.public-native-history.v1", "profile": "unified-pq-research-v1",
            "chain_id": verified["chain_id"], "tip": verified["tip"], "height": verified["height"], "states": rows}


def render_script(result):
    # Standalone classic script also works under file://. No fetched JSON, evaluator or inline script required.
    return "const participantHistory = " + json.dumps(result, ensure_ascii=True, sort_keys=True,
                                                       separators=(",", ":")) + ";\n"


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="public governed archive with genesis possession and round seals")
    for name in ("chain-id", "tip"):
        parser.add_argument("--" + name, required=True, help="independently obtained exact commitment")
    for name in ("sqisign-archive", "faest-archive"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="new history.js for the standalone explorer")
    mode.add_argument("--review-request", type=Path, help="independently check an unsigned transfer JSON")
    args = parser.parse_args(argv)
    try:
        request = read_json(args.review_request) if args.review_request else None
        if args.review_request and type(request) is not dict:
            raise ValueError("invalid wallet request")
        with open_verifiers(args.sqisign_archive, args.faest_archive, cmake_root=args.cmake_root) as backends:
            result = inspect(args.directory, _ReplayCrypto(*backends), args.chain_id, args.tip, request)
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(render_script(result))
            print(f"Wrote {result['height']} verified blocks to {args.output}")
        else:
            print(json.dumps(result, sort_keys=True, indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"participant verification stopped: {exc}\n")


if __name__ == "__main__":
    main()
