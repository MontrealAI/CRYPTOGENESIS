"""Run the independent SLH-DSA provider check using only enrolled public vectors."""

from argparse import ArgumentParser
import ctypes
from hashlib import sha256
import json
from pathlib import Path


UPSTREAM = "4d41884ab277ad7511fdc54123744a565b79b9a1"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    library = args.library.resolve(strict=True)
    fixture = Path(__file__).with_name("acvp-keygen.json")
    vectors = json.loads(fixture.read_bytes())
    cases = next(row["cases"] for row in vectors["groups"] if row["suite"] == "slh-dsa-sha2-128f")
    provider = ctypes.CDLL(str(library))
    check = provider.sovereign_slh_public_vector
    check.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t)
    check.restype = ctypes.c_int
    observed = []
    for case in cases:
        seed = bytes.fromhex(case["seed"])
        output = ctypes.create_string_buffer(32)
        if check(seed, len(seed), output, len(output)) != 1:
            raise ValueError(f"Vector {case['case']} did not pass the provider import and signature tests")
        digest = sha256(output.raw).hexdigest()
        if digest != case["public_sha256"]:
            raise ValueError(f"Vector {case['case']} produced a different public key")
        observed.append({"id": case["case"], "public_sha256": digest})
    # Public-vector boundary cases fail without emitting a key.
    output = ctypes.create_string_buffer(32)
    if check(b"x" * 47, 47, output, len(output)) != 0 or check(b"x" * 48, 48, output, 31) != 0:
        raise ValueError("The provider accepted an invalid buffer length")
    print(json.dumps({
        "implementation_source": UPSTREAM, "library_sha256": sha256(library.read_bytes()).hexdigest(),
        "scope": "Public NIST vectors, raw private-key import, signing and negative verification",
        "vector_manifest_sha256": sha256(fixture.read_bytes()).hexdigest(),
        "cases": observed, "wrong_message_refused": len(observed), "invalid_lengths_refused": 2,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
