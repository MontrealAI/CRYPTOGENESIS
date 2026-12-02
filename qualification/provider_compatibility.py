"""Replay identical public history with the exact incumbent and candidate libsodium."""

from argparse import ArgumentParser
import ctypes
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis import crypto
from cryptogenesis.continuum_missions import historical_replay
from cryptogenesis.historical_compat import DEFAULT_FIXTURES
from qualification.image_inventory import SODIUM_BINARY_SHA256

CANDIDATE_SOURCE_SHA256 = "adbdd8f16149e81ac6078a03aca6fc03b592b89ef7b5ed83841c086191be3349"
CANDIDATE_SOURCE_COMMIT = "77e1ce5d6dee871c49ef211222ba18ef0c486bda"
EXPECTED_VERSIONS = {"incumbent": "1.0.18", "candidate": "1.0.22"}


def check(arm):
    path = Path(os.environ["CRYPTOGENESIS_LIBSODIUM"]).resolve(strict=True)
    with path.open("rb") as binary:
        pin = hashlib.file_digest(binary, "sha256").hexdigest()
    if arm == "incumbent" and pin != SODIUM_BINARY_SHA256:
        raise ValueError("the incumbent binary differs from the qualified validator image")
    loaded = crypto._sodium()
    loaded.sodium_version_string.restype = ctypes.c_char_p
    version = loaded.sodium_version_string().decode("ascii")
    if version != EXPECTED_VERSIONS[arm] or loaded._name != str(path):
        raise ValueError("unexpected in-process verification provider")
    started = perf_counter_ns()
    with patch.object(crypto, "_valid_ed25519_point", wraps=crypto._valid_ed25519_point) as validate:
        result = historical_replay(DEFAULT_FIXTURES)
    if not result["passed"] or not validate.call_count:
        raise ValueError("the observed verifier did not replay all five archives through the selected library")
    return {
        "arm": arm, "libsodium_version": version, "libsodium_binary_sha256": pin,
        "observation": result, "ed25519_point_calls": validate.call_count,
        "python_wall_ns": perf_counter_ns() - started,
    }


def compare(incumbent, candidate):
    expected = ("incumbent", "candidate")
    for arm, name in zip((incumbent, candidate), expected, strict=True):
        if arm["arm"] != name or arm["libsodium_version"] != EXPECTED_VERSIONS[name]:
            raise ValueError("incompatible or mixed provider receipts")
    if candidate["observation"] != incumbent["observation"]:
        raise ValueError("the two provider builds disagree on public histories")
    if candidate["ed25519_point_calls"] != incumbent["ed25519_point_calls"]:
        raise ValueError("verification provider paths evaluated different work")
    if incumbent["libsodium_binary_sha256"] != SODIUM_BINARY_SHA256:
        raise ValueError("the incumbent binary lacks its historical qualification pin")
    return {
        "schema": "cryptogenesis.libsodium-compatibility.v1", "verdict": "pass",
        "incumbent": incumbent, "candidate": candidate,
        "candidate_source_commit": CANDIDATE_SOURCE_COMMIT,
        "candidate_source_archive_sha256": CANDIDATE_SOURCE_SHA256,
        "scope": "Five historical public archives and observable Ed25519 point-validation calls.",
        "production_authority": False,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--arm", choices=EXPECTED_VERSIONS)
    action.add_argument("--compare", type=Path, nargs=2, metavar=("INCUMBENT", "CANDIDATE"))
    args = parser.parse_args()
    if args.arm:
        result = check(args.arm)
    else:
        result = compare(*(json.loads(path.read_bytes()) for path in args.compare))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
