"""Qualify the native signing transcript with an independent implementation."""

from __future__ import annotations

import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from cryptogenesis.archive import verify_archive
from cryptogenesis.crypto import ALGORITHMS, OpenSSLCrypto, SIGNATURE_CONTEXT
from cryptogenesis.ledger import block_message, tx_message


SUITES = ("ml-dsa-65", "slh-dsa-sha2-128f")
MODULE = Path(__file__).resolve().parent / "comet-orderer"


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _alter_signature(signature: str) -> str:
    decoded = base64.b64decode(signature, validate=True)
    return _b64(bytes([decoded[0] ^ 1]) + decoded[1:])


def _probe(helper, operation, algorithm, message, *, context=SIGNATURE_CONTEXT, **material):
    request = {"operation": operation, "algorithm": algorithm,
               "message": _b64(message), "context": context, **material}
    result = subprocess.run([helper], input=json.dumps(request), capture_output=True,
                            check=True, text=True, timeout=30)
    return json.loads(result.stdout)


def _verify(helper, algorithm, public_key, signature, message, *, context=SIGNATURE_CONTEXT):
    result = _probe(helper, "verify", algorithm, message, context=context,
                    public_key=public_key, signature=signature)
    return result["verified"] is True


def _qualify_fresh(helper, backend, algorithm, message):
    native_key = backend.generate(algorithm)
    native_signature = backend.sign(native_key, message)
    circl = _probe(helper, "sign", algorithm, message)
    openssl_to_circl = {
        "valid": _verify(helper, algorithm, native_key.public_key, native_signature, message),
        "changed_message_rejected": not _verify(
            helper, algorithm, native_key.public_key, native_signature, message + b"!"
        ),
        "changed_signature_rejected": not _verify(
            helper, algorithm, native_key.public_key, _alter_signature(native_signature), message
        ),
        "changed_context_rejected": not _verify(
            helper, algorithm, native_key.public_key, native_signature, message,
            context=SIGNATURE_CONTEXT + "!"
        ),
    }
    circl_public = circl["public_key"]
    circl_signature = circl["signature"]
    circl_to_openssl = {
        "valid": backend.verify(algorithm, circl_public, circl_signature, message),
        "changed_message_rejected": not backend.verify(
            algorithm, circl_public, circl_signature, message + b"!"
        ),
        "changed_signature_rejected": not backend.verify(
            algorithm, circl_public, _alter_signature(circl_signature), message
        ),
        "changed_context_rejected": not backend.verify(
            algorithm, circl_public, circl["other_context_signature"], message
        ),
    }
    tools = {key: circl[key] for key in ("go_version", "circl_version", "circl_checksum")}
    return {"openssl_to_circl": openssl_to_circl, "circl_to_openssl": circl_to_openssl}, tools


def _qualify_archive(helper, backend, path, expected_chain_id, expected_tip):
    counts = {suite: 0 for suite in SUITES}
    preceding_state = None

    def observe(ledger, block):
        nonlocal preceding_state
        state = ledger.state
        if block is not None:
            transcript = block_message(block["body"])
            for validator, signatures in block["certificate"].items():
                keys = preceding_state["validators"][validator]["keys"]
                for suite in SUITES:
                    if suite in signatures and ALGORITHMS[suite].family not in state["retired_families"]:
                        if not _verify(helper, suite, keys[suite], signatures[suite], transcript):
                            raise RuntimeError(f"CIRCL rejected {suite} finality signature at height {ledger.height}")
                        counts[suite] += 1
        preceding_state = state

    ledger = verify_archive(path, expected_chain_id=expected_chain_id, expected_tip=expected_tip,
                            crypto=backend, observe_state=observe)
    if not all(counts.values()):
        raise RuntimeError("the pinned archive must contain native finality signatures in both suites")
    return {"chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height,
            "native_finality_signatures_verified_by_circl": counts}


def qualify(go, archive=None, expected_chain_id=None, expected_tip=None):
    backend = OpenSSLCrypto()
    message = tx_message({"protocol": 1, "chain_id": "interop-fixture", "kind": "transfer",
                          "actor": "alice", "nonce": 0, "policy_version": 1,
                          "valid_until": 100, "payload": {"to": "bob", "amount": 17}})
    environment = dict(os.environ, GOTOOLCHAIN="local", GOWORK="off", GOENV="off", CGO_ENABLED="0",
                       GOFLAGS="", GOEXPERIMENT="", GOPROXY="https://proxy.golang.org",
                       GOSUMDB="sum.golang.org", GOPRIVATE="", GONOSUMDB="", GOMAXPROCS="4")
    for variable in ("GOOS", "GOARCH", "GOROOT", "GONOPROXY"):
        environment.pop(variable, None)
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-interop-") as temporary:
        helper = Path(temporary) / "circl-signature-probe"
        subprocess.run([go, "build", "-mod=readonly", "-buildvcs=false", "-trimpath",
                        "-o", helper, "./interop"], cwd=MODULE, env=environment,
                       check=True, timeout=180)
        suites = {}
        for suite in SUITES:
            suites[suite], tools = _qualify_fresh(helper, backend, suite, message)
        checks = [value for results in suites.values() for direction in results.values()
                  for value in direction.values()]
        report = {"format": "cryptogenesis.signature-interop.v1", "ok": all(checks),
                  "passed": sum(checks), "checks": len(checks), "openssl": backend.version,
                  **tools, "signature_context": SIGNATURE_CONTEXT, "suites": suites,
                  "fresh_transfer_transcript_sha256": sha256(message).hexdigest()}
        if archive is not None:
            report["archive"] = _qualify_archive(helper, backend, archive, expected_chain_id, expected_tip)
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--go", default="go", help="path to the pinned Go 1.26.5 executable")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--expected-chain-id")
    parser.add_argument("--expected-tip")
    args = parser.parse_args(argv)
    pins = (args.archive, args.expected_chain_id, args.expected_tip)
    if any(pins) and not all(pins):
        parser.error("archive, expected chain ID and expected tip are required together")
    go = shutil.which(args.go)
    if go is None:
        parser.error("Go executable unavailable")
    report = qualify(str(Path(go).resolve()), *pins)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
