"""Cold-replay the public examples in an authenticated worldwide operator kit."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


def run(directory, *args, expected_exit=0):
    command = [sys.executable, "-E", "-S", *args]
    result = subprocess.run(
        command, check=False, cwd=directory, capture_output=True, text=True, timeout=90
    )
    if result.returncode != expected_exit:
        raise ValueError(f"{args} exited {result.returncode}; expected {expected_exit}\n{result.stderr}")
    return result


def replay(archive, trusted_sha256):
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != trusted_sha256:
        raise ValueError("worldwide operator kit differs from the trusted SHA-256")
    with tempfile.TemporaryDirectory() as temporary, ZipFile(BytesIO(data)) as package:
        root = Path(temporary)
        for name in package.namelist():
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts or "\\" in name or ":" in name:
                raise ValueError(f"invalid archive member: {name}")
            if not member.is_relative_to("sources") or name.endswith("/index.html"):
                continue
            destination = root.joinpath(*member.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as output:
                output.write(package.read(name))

        sources = root / "sources"
        networks = {}
        for name in ("bitcoin-mainnet", "ethereum-mainnet", "solana-mainnet"):
            result = run(
                sources,
                "-m",
                "cryptogenesis.blockchain_integration",
                name,
                f"examples/blockchain-integration/{name}.json",
            )
            receipt = json.loads(result.stdout)
            if receipt["matched_exports"] != 1 or receipt["observations"][0]["network"] != name:
                raise ValueError(f"unexpected public identity result for {name}")
            networks[name] = receipt["observations"][0]["genesis"]
        tests = run(sources, "-m", "unittest", "-v", "tests.test_blockchain_integration")
        count = re.search(r"Ran (\d+) tests?", tests.stderr)
        if not count or int(count[1]) == 0:
            raise ValueError("public blockchain suite ran no tests")

        pilot = sources / "portable/cryptogenesis_assess"
        assessment = json.loads(
            run(
                pilot,
                "cryptogenesis_assess.py",
                "assess",
                "examples/inventory.json",
                "--policy",
                "examples/policy.json",
                "--evidence-dir",
                "examples/evidence",
                "--as-of",
                "2026-12-03",
            ).stdout
        )
        rows = {row["asset"]: row for row in assessment["rows"]}
        candidate = rows["candidate-signer"]
        needed = {"compatibility", "custody", "governance", "performance", "recovery"}
        if candidate["required_evidence_gaps"] or candidate["checks"] != dict.fromkeys(
            needed, "reported-pass"
        ):
            raise ValueError("packaged candidate is missing one of its five public evidence fixtures")
        controls = {}
        for fixture, status, exit_code in [("recovered", "equal", 0), ("altered", "different", 2)]:
            comparison = json.loads(
                run(
                    pilot,
                    "cryptogenesis_assess.py",
                    "continuity",
                    "examples/records-before.json",
                    f"examples/records-{fixture}.json",
                    expected_exit=exit_code,
                ).stdout
            )
            if (
                comparison["status"] != status
                or comparison["before_totals"] != comparison["after_totals"]
            ):
                raise ValueError(f"unexpected record comparison for {fixture}")
            controls[fixture] = {
                "exit": exit_code,
                "status": status,
                "changes": len(comparison["changed"]),
            }
        qualification = json.loads(run(pilot, "qualify.py", "--without-openssl").stdout)
        if assessment["migration_assets"] != qualification["inventory_sql_reference"]["migration_assets"]:
            raise ValueError("packaged assessment and SQLite reference disagree")
        if controls["altered"]["changes"] != len(qualification["synthetic_record_differences"]):
            raise ValueError("packaged continuity check and SQLite reference disagree")
        return {
            "archive_sha256": trusted_sha256,
            "members": len(package.namelist()),
            "public_genesis": networks,
            "blockchain_tests": int(count[1]),
            "inventory_rows": len(assessment["rows"]),
            "candidate_public_checks": sorted(needed),
            "continuity_controls": controls,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument(
        "--sha256",
        required=True,
        help="SHA-256 from the authenticated release manifest or reviewed Git tree",
    )
    args = parser.parse_args()
    print(json.dumps(replay(args.archive, args.sha256), indent=2, sort_keys=True))
