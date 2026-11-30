"""Measure matched signature-policy costs on one GENESIS transfer transcript."""

from __future__ import annotations

import argparse
import base64
from itertools import combinations
import json
import platform
from statistics import median
from time import perf_counter_ns

from .codec import canonical
from .crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, envelope, make_genesis, make_policy, tx_message
from .wallet import new_keys, sign_message


def benchmark(samples: int = 5) -> dict:
    """Use ephemeral keys and record raw nanosecond observations."""
    if type(samples) is not int or not 1 <= samples <= 100:
        raise ValueError("samples must be between 1 and 100")
    crypto = OpenSSLCrypto()
    alice_keys = new_keys(crypto)
    alice_policy = make_policy(alice_keys.values())
    bob_policy = make_policy(new_keys(crypto).values())
    validators = {
        f"validator-{index}": make_policy(new_keys(crypto).values())
        for index in range(1, 5)
    }
    ledger = Ledger(
        make_genesis({
            "alice": {"balance": 10, "policy": alice_policy},
            "bob": {"balance": 0, "policy": bob_policy},
        }, validators, "CRYPTOGENESIS benchmark"),
        crypto=crypto,
    )
    body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
    message = tx_message(body)
    results = []
    for count in range(1, len(DEFAULT_ALGORITHMS) + 1):
        for algorithms in combinations(DEFAULT_ALGORITHMS, count):
            keys = {algorithm: alice_keys[algorithm] for algorithm in algorithms}
            sign_ns, verify_ns, preview_ns = [], [], []
            for _ in range(samples):
                start = perf_counter_ns()
                signatures = sign_message(crypto, keys, message)
                signed = perf_counter_ns()
                verified = all(
                    crypto.verify(algorithm, key.public_key, signatures[algorithm], message)
                    for algorithm, key in keys.items()
                )
                finished = perf_counter_ns()
                if not verified:
                    raise RuntimeError("benchmark provider verification failed")
                sign_ns.append(signed - start)
                verify_ns.append(finished - signed)
                if count >= 2:
                    transaction = envelope(body, signatures)
                    start = perf_counter_ns()
                    ledger.prepare_block([transaction])
                    preview_ns.append(perf_counter_ns() - start)
            results.append({
                "profile": "one-family baseline" if count == 1 else "GENESIS 2-of-3",
                "algorithms": list(algorithms),
                "raw_signature_bytes": sum(len(base64.b64decode(sig)) for sig in signatures.values()),
                "canonical_signature_map_bytes": len(canonical(signatures)),
                "wallet_sign_ns_samples": sign_ns,
                "provider_verify_ns_samples": verify_ns,
                "wallet_sign_ns_median": int(median(sign_ns)),
                "provider_verify_ns_median": int(median(verify_ns)),
                "ledger_preview_ns_samples": preview_ns,
                "ledger_preview_ns_median": int(median(preview_ns)) if preview_ns else None,
            })
    return {
        "measurement": "Local sequential signing and verification of the same unsigned transfer transcript",
        "scope": (
            "Includes Python, OpenSSL subprocess and temporary-file overhead. One-family rows measure "
            "the corresponding signature baseline only. GENESIS preview validates transaction "
            "authorization and builds an unsigned block. The preview does not measure consensus."
        ),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "openssl": crypto.version,
        "samples_per_profile": samples,
        "message_bytes": len(message),
        "profiles": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.samples <= 100:
        parser.error("--samples must be between 1 and 100")
    print(json.dumps(benchmark(args.samples), indent=2))


if __name__ == "__main__":
    main()
