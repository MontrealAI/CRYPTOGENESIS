"""Compare zero-value contract writes without promoting the REVM shadow to consensus."""

from argparse import ArgumentParser
from contextlib import closing
import hashlib
import json
from pathlib import Path
from subprocess import Popen
from tempfile import TemporaryFile
from unittest.mock import patch

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_live_launcher import operator_launcher
from qualification.unified_network import StandardCrypto
from sovereign_compute import prague_state_execution as issued


class VerifyOnly(StandardCrypto):
    def generate(self, algorithm):
        raise PermissionError("this shadow has no signer")

    def sign(self, key, message):
        raise PermissionError("this shadow has no signer")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compare_history(args):
    sealed = args.history / "seals"
    pin = read_json(args.history / "checkpoint.json")
    genesis = read_json(args.history / "genesis.json")
    backend = VerifyOnly(memory_library=str(args.libcrypto.resolve(strict=True)))
    normal_exchange = issued._exchange
    binary = args.shadow.resolve(strict=True)
    rows = {}
    creations = set()

    def compare(request, account, slot):
        stock = normal_exchange(request, account, slot)
        if request["static"]:
            return stock
        commitment = digest(canonical(request))
        message = request["message"]
        if "to" not in message:
            creations.add(commitment)
            return stock
        if message["value"] != 0:
            raise ValueError("unexpected native value in the frozen ERC-4626 scope")
        if commitment in rows:
            return stock

        shadow = None
        failure = None
        with TemporaryFile() as diagnostic:
            def launch(_command, **options):
                options["stderr"] = diagnostic
                return Popen([str(binary), "--shadow-existing-storage"], **options)

            try:
                with patch.object(issued, "Popen", launch):
                    shadow, accounts_read, slots_read = normal_exchange(request, account, slot)
            except (RuntimeError, ValueError, OSError) as error:
                diagnostic.seek(0)
                failure = {"broker": str(error), "worker": diagnostic.read(1600).decode(errors="replace").strip()}

        answer = stock[0]
        opinion = {"height": request["height"], "seal_sha256": digest((sealed / f'{request["height"]:08d}.json').read_bytes()),
                   "input_sha256": commitment, "selector": message["data"][:8],
                   "stock_result_sha256": digest(canonical(answer)),
                   "outcome": answer.get("receipt", {}).get("outcome"),
                   "gas_used": answer.get("receipt", {}).get("gas_used"),
                   "storage_slots_written": sum(len(v["slots"]) for v in answer.get("records", {}).values() if v),
                   "logs": len(answer.get("receipt", {}).get("logs", []))}
        if shadow is None:
            opinion.update(verdict="FAIL", error=failure)
        else:
            authenticated_delta = (shadow.get("records", {}).keys() <= accounts_read and
                                   all((address, key) in slots_read for address, row in shadow.get("records", {}).items()
                                       if row for key in row["slots"]))
            matches = authenticated_delta and shadow == answer
            opinion.update(verdict="PASS" if matches else "MISMATCH", shadow_result_sha256=digest(canonical(shadow)),
                           written_rows_read=authenticated_delta)
            if not matches:
                opinion.update(differences=[field for field in set(answer) | set(shadow)
                                            if answer.get(field) != shadow.get(field)],
                               shadow_receipt=shadow.get("receipt"), stock_receipt=answer.get("receipt"))
        rows[commitment] = opinion
        return stock

    with operator_launcher(1), patch.object(issued, "_exchange", compare), closing(NativeHistory(
        genesis, pin["chain_id"], seal_reader(sealed), backend=backend,
    )) as archive:
        archive.advance(pin["height"], pin["block_id"])
        if archive.ledger.state_commitment() != pin["state_root"]:
            raise ValueError("the certified history does not reach the retained state")

    entries = sorted(rows.values(), key=lambda row: row["height"])
    equal = sum(row["verdict"] == "PASS" for row in entries)
    return {"verdict": "PASS" if len(entries) == equal == 12 and len(creations) == 2 else "FAIL",
            "scope": "sealed valueless ERC-4626 replay, zero-value calls to existing contracts",
            "certified_checkpoint": pin, "stock_engine_retained": True, "creation_calls_excluded": len(creations),
            "compared_calls": len(entries), "matched_calls": equal, "binary_sha256": digest(binary.read_bytes()),
            "observations": entries}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("shadow", type=Path)
    parser.add_argument("libcrypto", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    receipt = compare_history(args)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "observations"}, sort_keys=True))
    if receipt["verdict"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
