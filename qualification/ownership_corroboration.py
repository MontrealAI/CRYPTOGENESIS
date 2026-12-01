"""Check the exact cross-report ownership fields before advisory analysis of an EMERGENCE checkpoint."""

from argparse import ArgumentParser
import json
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.evidence_binding import unique
from cryptogenesis.peer_tls import CHAIN_ID
from cryptogenesis.research_storage import HEX, read_bounded, sha256


def pinned(path, expected):
    data = read_bounded(path, 2 * 1024**2)
    if sha256(data) != expected:
        raise ValueError("public evidence differs from its independent commitment")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


def compare(checkpoint, replay):
    if (checkpoint["schema"] != "cryptogenesis.emergence-native-checkpoint-evidence.v1"
            or replay["schema"] != "cryptogenesis.reserve-public-verifier.v1"):
        raise ValueError("unsupported public report schema")
    history, public = {}, {}
    for case in checkpoint["campaigns"]:
        report = case["report"]
        head = report["head"]
        anchor = head["anchor"]
        seats = head["validator_count"]
        if type(seats) is not int or seats in history:
            raise ValueError("duplicate or invalid checkpoint roster")
        history[seats] = {"archive": report["archive_sha256"], "block": anchor["block_id"], "height": anchor["height"],
                          "chain": anchor["chain_id"], "balances": head["balances"]}
    for row in replay["replay_cases"]:
        seats = row["validators"]
        if type(seats) is not int or seats in public:
            raise ValueError("duplicate or invalid independent replay roster")
        public[seats] = {"archive": row["ledger_sha256"], "block": row["tip"], "height": row["height"],
                         "chain": row["chain_id"], "balances": row["balances"]}
    if history.keys() != {4, 7} or public.keys() != history.keys():
        raise ValueError("expected one independent report per four- and seven-validator history")
    for row in (*history.values(), *public.values()):
        if (type(row["height"]) is not int or row["height"] < 1
                or type(row["balances"]) is not dict or not row["balances"]
                or any(not k or type(v) is not int or v < 0 for k, v in row["balances"].items())
                or not HEX.fullmatch(row["archive"]) or not CHAIN_ID.fullmatch(row["block"])
                or not CHAIN_ID.fullmatch(row["chain"])):
            raise ValueError("invalid public ownership projection")
    mismatches = {str(n): [key for key in history[n] if canonical(history[n][key]) != canonical(public[n][key])]
                  for n in sorted(history)}
    return {"schema": "cryptogenesis.cross-report-ownership.v1", "mismatches": mismatches,
            "matches": all(not differences for differences in mismatches.values()),
            "scope": "Typed equality of archive, block, chain, height and complete balance maps across two pinned reports.",
            "production_authority": False}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for src in ("checkpoint", "replay"):
        parser.add_argument("--" + src, type=Path, required=True)
        parser.add_argument("--" + src + "-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        result = compare(pinned(args.checkpoint, args.checkpoint_sha256), pinned(args.replay, args.replay_sha256))
    except (ValueError, KeyError, TypeError, OSError, RecursionError) as error:
        parser.exit(1, f"ownership corroboration: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
