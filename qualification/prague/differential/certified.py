"""Compare the Prague messages in a signed qualification history with EthereumJS."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague.differential.run import check_lock, compare_effects, reference_message
from qualification.unified_network import StandardCrypto
from sovereign_compute import evm


def compare(directory, head, dependencies, backend=None):
    check_lock(dependencies)
    # This verifier processes one known-size public campaign using a retained terminal head.
    if not 1 <= head["height"] <= 100:
        raise ValueError("checkpoint outside the certified comparison campaign bounds")
    cases, seen = [], set()
    candidate = evm._worker

    def evaluate(query):
        effects = candidate(query)
        identity = sha256(canonical(query)).hexdigest()
        if query["static"] or identity in seen:
            return effects
        seen.add(identity)
        reference = reference_message(query, dependencies)
        cases.append({"height": query["height"], "request_sha256": identity,
                      "checks": compare_effects(effects, reference),
                      "candidate_sha256": sha256(canonical(effects)).hexdigest(),
                      "reference_sha256": sha256(canonical(reference)).hexdigest(),
                      "candidate_gas": effects["receipt"]["gas_used"],
                      "reference_gas": reference["receipt"]["gas_used"], "outcome": effects["receipt"]["outcome"]})
        return effects

    # Intercept messages during this dedicated replay process. Consensus keeps the pinned candidate.
    with patch.object(evm, "_worker", evaluate):
        history = NativeHistory(read_json(directory / "genesis.json"), head["chain_id"], seal_reader(directory / "seals"),
                                retain_blocks=False, backend=backend or StandardCrypto())
        chain, _ = history.advance(head["height"], head["block_id"])
    if state_head(chain) != head:
        raise ValueError("compared messages differ from the retained checkpoint")
    return {"schema": "sovereign.prague-certified-message-differential.v1", "head": head,
            "case_count": len(cases), "matching": sum(all(case["checks"].values()) for case in cases), "cases": cases}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--head", type=Path, required=True)
    parser.add_argument("--npm-installation", type=Path, required=True)
    parser.add_argument("--libcrypto", type=Path)
    args = parser.parse_args()
    backend = StandardCrypto(memory_library=str(args.libcrypto)) if args.libcrypto else None
    report = compare(args.directory, read_json(args.head), args.npm_installation, backend)
    print(canonical(report).decode())
    raise SystemExit(0 if report["matching"] == report["case_count"] > 0 else 1)
