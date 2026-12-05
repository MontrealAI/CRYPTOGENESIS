"""Verify an exact native checkpoint in a dedicated, keyless process.

Supervised Prague replay is an explicit qualification option. The issued
adapter, state validation, and all certificate checks remain in use.
"""

from argparse import ArgumentParser
from contextlib import closing, contextmanager, nullcontext
from hashlib import sha256
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch


MODULE = "qualification.native_observer_replay"


def main(argv=None):
    """Enter a fresh isolated interpreter before binding any alternate worker."""
    args = sys.argv[1:] if argv is None else argv
    # Re-execute in the same process so an interrupted caller cannot leave a
    # separate wrapper or bypass the worker pool's parent-death guard.
    os.execv(sys.executable, [sys.executable, "-I", "-B", "-m", MODULE, *args])


def _load_pins(path):
    from cryptogenesis.custody import _commitment
    from cryptogenesis.ledger import _object
    from cryptogenesis.wallet import read_json
    from sovereign_compute import prague_state_execution as issued

    pins = _object(read_json(path), {"specification", "dependencies", "broker_sha256", "supervisor_sha256"},
                   "observer supervisor pins")
    if (_commitment(pins["specification"], "Prague V5 specification") != issued.specification()
            or _commitment(pins["dependencies"], "Prague dependencies") != issued.dependencies()):
        raise ValueError("issued Prague V5 source or dependency pins differ")
    for name, file in (("broker_sha256", "prague_supervised_broker.py"),
                       ("supervisor_sha256", "prague_worker_supervisor.py")):
        expected = pins[name]
        if (type(expected) is not str or not re.fullmatch("[0-9a-f]{64}", expected)
                or sha256(Path(__file__).with_name(file).read_bytes()).hexdigest() != expected):
            raise ValueError(f"installed Prague worker source pin differs for {file}")
    return pins


@contextmanager
def _broker(pins):
    from sovereign_compute import prague_state_execution as issued
    from .prague_supervised_broker import supervised

    counts = {"supervised_exchanges": 0}
    with supervised(specification=pins["specification"], dependencies=pins["dependencies"]) as exchange:
        def count_exchange(request, account_lookup, slot_lookup):
            result = exchange(request, account_lookup, slot_lookup)
            counts["supervised_exchanges"] += 1
            return result

        # The legacy adapter fingerprints its own source. Bind the broker only
        # in this dedicated replay process and restore it before leaving.
        with patch.object(issued, "_exchange", count_exchange):
            yield counts


def _replay(args):
    from cryptogenesis.custody import _commitment
    from cryptogenesis.ledger import LedgerError
    from cryptogenesis.wallet import read_json
    from .native_history import NativeHistory, seal_reader
    from .unified_network import StandardCrypto

    class VerifyOnlyCrypto(StandardCrypto):
        def generate(self, algorithm):
            raise PermissionError("observer replay cannot generate signing keys")

        def sign(self, key, message):
            raise PermissionError("observer replay cannot sign")

    state_root = _commitment(args.expected_state_root, "terminal state")
    pins = None if args.supervisor_pins is None else _load_pins(args.supervisor_pins)
    worker = _broker(pins) if pins is not None else nullcontext({"supervised_exchanges": 0})
    with closing(NativeHistory(read_json(args.genesis), args.expected_chain_id,
                               seal_reader(args.seals, sealed_store=args.node_store_seals),
                               retain_blocks=False, backend=VerifyOnlyCrypto())) as history, worker as counts:
        history.advance(args.expected_height, args.expected_tip)
        terminal = history.ledger
        if terminal.state_commitment() != state_root:
            raise LedgerError("verified native history differs from the required terminal state")
        if pins is not None and counts["supervised_exchanges"] == 0:
            raise LedgerError("verified history did not exercise the selected V5 supervisor")
        return {"chain_id": terminal.chain_id, "height": terminal.height, "tip": terminal.tip,
                "state_root": state_root, "execution": args.execution, "supervisor_pins": pins, **counts}


def _isolated_main(argv):
    from cryptogenesis.codec import canonical
    from sovereign_compute.isolated_vm import WorkerUnavailable

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--seals", type=Path, required=True)
    parser.add_argument("--expected-chain-id", required=True)
    parser.add_argument("--expected-height", type=int, required=True)
    parser.add_argument("--expected-tip", required=True)
    parser.add_argument("--expected-state-root", required=True)
    parser.add_argument("--execution", choices=("stock", "supervised"), default="stock")
    parser.add_argument("--supervisor-pins", type=Path, help="independently retained supervisor pins JSON")
    parser.add_argument("--node-store-seals", action="store_true", help="read wrapped peer-store records")
    args = parser.parse_args(argv)
    if (args.execution == "supervised") != (args.supervisor_pins is not None):
        parser.error("supervised replay requires --execution supervised and --supervisor-pins together")
    try:
        receipt = _replay(args)
    except (OSError, ValueError, KeyError, TypeError, WorkerUnavailable) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(receipt).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(_isolated_main(sys.argv[1:]) if sys.flags.isolated else main())
