"""Replay Prague message effects and original BLS fixtures against independent references."""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
from subprocess import run
import tarfile
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical
from qualification.prague.differential import run as reference
from qualification.prague.differential.verify_published import ARCHIVE, MEMBER_HASH, project
from sovereign_compute import evm, prague


PREFIX = "fixtures/state_tests/prague/eip2537_bls_12_381_precompiles/"
MEMBERS = {
    "bls12_g1add": (6, MEMBER_HASH),
    "bls12_g1mul": (6, "eda1f67f997128a4237eaf3c32ca7467efdc006836112f3c2605867e9e1deccf"),
    "bls12_g1msm": (6, "ecc3e1cc2c1945f951c9b525c65a1280e62f590550f2deb90453db155ca6029c"),
    "bls12_g2add": (6, "7c2c070f1dbf2d18abf491df1cbfb783ddba8a2ae8876dae2833918d35816d4d"),
    "bls12_g2mul": (6, "c9e251c064d31ec450d465a9df538e4b68b4854ad1266f91d891025100a1b962"),
    "bls12_g2msm": (6, "b697e93040f01440f08edd9be4e6e68e5b1ac24f69e48e5ad8cd9719d08e6995"),
    "bls12_map_fp_to_g1": (3, "eebab57c93be389637e6e92cda4f6978940eb0270905cc2e40bca89d73657ff4"),
    "bls12_map_fp2_to_g2": (3, "27379009fcbfd82a62a6b3354db5b44f1b06e7cd08b513cb0b6bae64d754c7d4"),
    "bls12_pairing": (3, "a5f48ceb52a04caca21dd84ca325810b0b8b694b65305e328bada6c21bae95da"),
}


def sparse_message(query):
    """Adapt a small differential fixture to the sparse state-reader interface."""
    world = query["evm"]
    native = {}
    for chunk in query["accounts"]:
        for offset in range(0, len(chunk), 32):
            row = chunk[offset:offset + 32]
            native[evm.native_address(len(native) + 1)] = {"balance": int(row[:16], 16), "nonce": int(row[16:], 16)}
    request = {key: value for key, value in query.items() if key not in ("accounts", "evm")}
    result, read_addresses = prague._exchange(request, (world | native).get)
    if result != {"limit": True} and result["receipt"]["outcome"] == "success":
        records = dict(world)
        for address, row in result["records"].items():
            if row is None:
                del records[address]
            else:
                records[address] = row
        result["records"] = records
        result["balances"] = {str(int(address[-16:], 16)): value for address, value in result["balances"].items()}
    return result, len(read_addresses)


def campaign(tarball, dependencies, state_test):
    reference.check_lock(dependencies)
    with tarball.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("fixture release archive SHA-256 differs")
    cases, members = [], []
    with tarfile.open(tarball, "r:gz") as archive, TemporaryDirectory() as directory:
        for name, (count, expected_hash) in MEMBERS.items():
            path = PREFIX + name + "/call_types.json"
            item = archive.getmember(path)
            if not item.isfile() or not 0 < item.size <= 1_000_000:
                raise ValueError("invalid upstream case member")
            raw = archive.extractfile(item).read()
            if sha256(raw).hexdigest() != expected_hash:
                raise ValueError("upstream case digest differs")
            projection = project(raw)["cases"]
            if len(projection) != count:
                raise ValueError("upstream case count differs")
            fixture = Path(directory) / f"{name}.json"
            fixture.write_bytes(raw)
            trial = run([str(state_test.resolve()), "statetest", str(fixture)], capture_output=True, timeout=90)
            original = json.loads(trial.stdout)
            roots = {row["name"]: row["stateRoot"] for row in original if row["pass"] is True and row["fork"] == "Prague"}
            expected_roots = {case["name"]: case["original_post_root"] for case in projection}
            members.append({"path": path, "sha256": expected_hash, "case_count": count,
                            "original_roots": roots, "expected_roots": expected_roots,
                            "all_roots_verified": trial.returncode == 0 and len(original) == count and roots == expected_roots})
            cases.extend(projection)

    comparisons = []

    def compare(label, request, *, expected_storage=None, expected_status="success", expected_word=None):
        legacy = evm._worker(request)
        candidate, reads = sparse_message(request)
        other = reference.reference_message(request, dependencies)
        report = {"case": label, "predecessor_reads": reads,
                  "candidate_sha256": sha256(canonical(candidate)).hexdigest(),
                  "legacy_sha256": sha256(canonical(legacy)).hexdigest(),
                  "ethereumjs_sha256": sha256(canonical(other)).hexdigest()}
        checks = {}
        if candidate == {"limit": True}:
            checks["message_budget"] = False
        else:
            checks = {f"ethereumjs_{key}": matches for key, matches in reference.compare_effects(candidate, other).items()}
            checks["legacy"] = candidate == legacy
            checks["expected_status"] = candidate["receipt"]["outcome"] == expected_status
            if expected_storage is not None:
                checks["published_storage"] = candidate["records"].get(request["message"]["to"], {}).get("storage") == expected_storage
            if expected_word is not None:
                checks["published_return_word"] = candidate["receipt"]["output"] == f"{expected_word:064x}"
        comparisons.append({**report, "checks": checks})
        # The conventional message sequence uses the legacy result to produce the
        # next input, so later cases still run if an earlier comparison disagrees.
        return legacy

    reference.exercise_cases(reference.HERE.parent / "contracts.json", {"cases": cases}, compare)
    return {"schema": "sovereign.prague-sparse-differential.v1", "archive_sha256": ARCHIVE, "members": members,
            "comparisons": comparisons, "all_matched": all(row["all_roots_verified"] for row in members)
            and all(all(row["checks"].values()) for row in comparisons)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("tarball", type=Path)
    parser.add_argument("npm_installation", type=Path)
    parser.add_argument("--state-test", required=True, type=Path)
    options = parser.parse_args()
    result = campaign(options.tarball, options.npm_installation, options.state_test)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["all_matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
