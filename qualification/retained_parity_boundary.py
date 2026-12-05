"""Check applicability of the published h96-to-h97 application comparison."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

PINNED = {
    "h96-h97-native-projection.json": "404eac0266961f9f8740f15dca1f25e3eedd0063e67ebf15ab2d44f300d4e125",
    "summary.json": "740dd945d630605d5e155c3fce0b3bbafc8279b2005b31b501dcc289de8ad1b6",
    "h97-geth-context-probe.json": "51ec27a63997253b8e93c48bd8d5c0873bd32d9e166242989e724c1cf92776ec",
}
MAX_BYTES = 512 * 1024


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def load_pinned(directory, name):
    with (directory / name).open("rb") as src:
        raw = src.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or sha256(raw).hexdigest() != PINNED[name]:
        raise ValueError(f"unreviewed retained evidence: {name}")
    return json.loads(raw)


def compile_boundary(directory):
    """Project the reviewed transition into the fields checked on every reuse."""
    native = load_pinned(directory, "h96-h97-native-projection.json")
    comparison = load_pinned(directory, "summary.json")
    probe = load_pinned(directory, "h97-geth-context-probe.json")
    evm = native["receipt"]["evm"]
    if not (
        comparison["status"] == "PASS_EXACT_H97_V5_GETH_EQUALITY"
        and comparison["native_projection_sha256"] == PINNED["h96-h97-native-projection.json"]
        and comparison["h96"] == native["predecessor"]
        and comparison["h97"] == native["terminal"]
        and comparison["same_exact_signed_transaction"] == native["transaction"]
        and comparison["native_state_sha256"] == comparison["geth_state_sha256"] == digest(native["h97_evm_state"])
        and comparison["native_gas"] == comparison["geth_gas"] == evm["gas_used"]
        and comparison["geth_output"] == evm["output"]
        and comparison["geth_logs"] == evm["logs"]
        and comparison["geth_error"] is None
        and comparison["observed_context_opcodes"] == ["TIMESTAMP"]
        and comparison["exact_timestamp"] == native["timestamp"]
        and probe["exact_number_supported_by_run"] is False
    ):
        raise ValueError("retained effect comparison and context obligations disagree")
    return {
        "schema": "sovereign.r13.retained-parity-boundary.v1",
        "request": {
            "source": native["source"],
            "checkpoint": native["predecessor"],
            "transaction": native["transaction"],
            "call_digest": digest({key: native[key] for key in (
                "actor", "origin", "origin_nonce", "payer", "signed_input",
            )}),
            "trace_sha256": comparison["raw_geth_trace_sha256"],
            "observed_context": {"TIMESTAMP": native["timestamp"]},
        },
        "matched_effects": {
            "poststate_sha256": comparison["native_state_sha256"],
            "settled_message_gas": evm["gas_used"],
            "return_bytes": evm["output"],
            "log_count": len(evm["logs"]),
            "output_checkpoint": native["terminal"],
        },
        "source_file_sha256": PINNED.copy(),
        "scope": "Admit a reference to the same reviewed comparison only; future message or context coverage requires fresh evidence.",
    }


def covers(boundary, request):
    """Return whether the request binds the exact reviewed comparison and dependencies."""
    return isinstance(request, dict) and digest(request) == digest(boundary["request"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("evidence", type=Path)
    cli.add_argument("--request", type=Path, help="check a reference against the compiled evidence boundary")
    args = cli.parse_args()
    boundary = compile_boundary(args.evidence)
    if args.request is None:
        print(json.dumps(boundary, indent=2, sort_keys=True))
        return
    with args.request.open("rb") as src:
        raw = src.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or not covers(boundary, json.loads(raw)):
        cli.exit(1, "outside the exact retained comparison scope\n")
    print(json.dumps({"status": "PASS_RETAINED_REFERENCE_SCOPE", "matched_effects": boundary["matched_effects"]}))


if __name__ == "__main__":
    main()
