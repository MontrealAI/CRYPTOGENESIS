"""Read back RC.11 amount boundaries against a versioned qualification codec."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from cryptogenesis import codec, ledger, wallet_sdk
from qualification.monetary.amounts import Amount, UINT256_MAX, exact_mul_div
from sovereign_compute import prague_rpc


ROOT = Path(__file__).resolve().parents[2]
SOURCE = "812eb31e81fd5c2fee133b46ed6efe4b5e5065ce"
RC11_PATHS = (
    "cryptogenesis/codec.py",
    "cryptogenesis/ledger.py",
    "cryptogenesis/wallet_sdk.py",
    "cryptogenesis/state_pages.py",
    "sovereign_compute/prague_rpc.py",
    "sovereign_compute/prague_worker.py",
    "sovereign_compute/prague_state_worker.py",
    "sovereign_compute/runtime.py",
    "wallet-adapters/metamask/review.mjs",
)
FIXTURE = codec.digest("qualification.amount.asset", {"unit": "illustrative"})
SCENARIOS = (("capitalized_value", 15 * 10**15), ("annual_output", 128 * 10**18))
PRECISIONS = (2, 6, 9, 18)
BOUNDARIES = (0, 2**53 - 1, 2**53 + 1, 10**18, 2**63 - 1, 2**63, 2**64 - 1,
              2**64, 2**128 - 1, 2**128, UINT256_MAX, UINT256_MAX + 1)


def source_pins():
    pins = {}
    for path in RC11_PATHS:
        frozen = subprocess.check_output(["git", "show", f"{SOURCE}:{path}"], cwd=ROOT)
        if (ROOT / path).read_bytes() != frozen:
            raise ValueError(f"runtime input differs from RC.11: {path}")
        pins[path] = sha256(frozen).hexdigest()
    return pins


def exact_result(operation, expected):
    try:
        actual = operation()
    except ValueError:
        return "refuse"
    if type(actual) is not type(expected) or actual != expected:
        raise ValueError(f"amount changed from {expected} to {actual}")
    return "accept"


def snap_results(counts):
    script = """
import { onRpcRequest } from './wallet-adapters/metamask/review.mjs';
const counts = JSON.parse(process.argv[1]);
const id = 'a'.repeat(96) + ':' + 'b'.repeat(96);
const verdicts = [];
for (const amount of counts) {
  try {
    const result = await onRpcRequest({request:{method:'sovereign_transfer_handoff',
      params:{actor:'payer', recipient:'receiver', amount, chain_id:id, fee:'0'}}});
    if (JSON.parse(result.proposal).amount !== amount) throw new TypeError('amount changed');
    verdicts.push('accept');
  } catch (error) {
    if (error instanceof TypeError) throw error;
    verdicts.push('refuse');
  }
}
console.log(JSON.stringify(verdicts));
"""
    raw = subprocess.check_output(
        ["node", "--input-type=module", "-e", script, json.dumps([str(n) for n in counts])],
        cwd=ROOT,
    )
    verdicts = json.loads(raw)
    expected = ["accept" if 0 < n <= codec.MAX_INT else "refuse" for n in counts]
    if verdicts != expected:
        raise ValueError("unexpected Snap handoff boundary")
    return dict(zip(counts, verdicts, strict=True))


def case(amount, decimals, snap):
    expected_native = "accept" if amount <= codec.MAX_INT else "refuse"
    expected_wide = "accept" if amount <= UINT256_MAX else "refuse"
    native = {
        "canonical_round_trip": exact_result(lambda: codec.loads(codec.canonical({"atoms": amount}))["atoms"], amount),
        "raw_decode": exact_result(lambda: codec.loads('{"atoms":' + str(amount) + '}')["atoms"], amount),
        "ledger_integer": exact_result(lambda: ledger._integer(amount, label="amount"), amount),
        "wallet_sdk": exact_result(lambda: wallet_sdk.parse_amount(str(amount)), amount),
    }
    wide = {
        "evm_rpc_quantity": exact_result(lambda: prague_rpc.quantity(hex(amount)), amount),
        "versioned_candidate": exact_result(lambda: Amount.decode(Amount(FIXTURE, decimals, amount).encode()).atoms, amount),
    }
    if set(native.values()) != {expected_native} or set(wide.values()) != {expected_wide}:
        raise ValueError(f"unexpected amount boundary at {amount}")
    return {
        "decimals": decimals, "atoms": str(amount), "bits": amount.bit_length(),
        **native, **wide, "metamask_preview": snap[amount],
    }


def run():
    pins = source_pins()
    workload = [
        (name, value, multiplier, decimals)
        for name, value in SCENARIOS
        for multiplier in (1, 10, 100, 1000)
        for decimals in PRECISIONS
    ]
    counts = tuple(dict.fromkeys((*BOUNDARIES, *(value * multiplier * 10**decimals
                                                for _, value, multiplier, decimals in workload))))
    snap = snap_results(counts)
    for amount in (1, 2**63, 2**128, UINT256_MAX):
        if prague_rpc.convert_amount(True, amount, 18, "fixture") != (amount, amount):
            raise ValueError("unexpected Ethereum-shaped 18-decimal display conversion")
    for args in ((True, UINT256_MAX, 0, "fixture"), (False, 1, 9, "fixture")):
        if exact_result(lambda: prague_rpc.convert_amount(*args), None) != "refuse":
            raise ValueError("expected overflow or fractional-atom refusal")
    if exact_mul_div(UINT256_MAX, UINT256_MAX, UINT256_MAX) != UINT256_MAX:
        raise ValueError("incorrect wide intermediate")
    return {
        "schema": "sovereign.qualification.monetary-boundaries.v1",
        "release_source": SOURCE,
        "source_sha256": pins,
        "scope": "Exact RC.11 codec, ledger scalar admission, wallet SDK, MetaMask preview and EVM-shaped RPC helpers. Separate qualification amount type. Source review of Wasm, EVM effects and storage.",
        "claims": [
            {"claim": "Legacy canonical amounts, ledger scalar admission and wallet stay within RC.11 bounds", "verdict": "PASS",
             "negative_control": "Native magnitudes of 2^63 or greater and zero-transfer previews were refused"},
            {"claim": "EVM-shaped RPC quantity accepts unsigned 256-bit quantities", "verdict": "PASS",
             "negative_control": "2^256 was refused. Display conversion refused overflow and a fractional atom"},
            {"claim": "Versioned decimal-string amount round-trips through the existing canonical codec", "verdict": "PASS",
             "negative_control": "2^256 was refused. Tests cover mixed assets, invalid encodings, overflow, underflow and lossy rescaling"},
            {"claim": "The wider profile settles, certifies and replays on the native chain", "verdict": "NOT RUN",
             "limit": "Existing signed amounts, Wasm host pay ABI, Prague and sparse state effects keep RC.11 bounds"},
            {"claim": "Complete economic service is superior to matched Ethereum L1 and L2", "verdict": "NOT RUN",
             "limit": "The native successor requires terminal reconciliation and both services require matching finality and cost evidence"},
        ],
        "scenarios": [
            {"scenario": name, "headroom": multiplier, **case(value * multiplier * 10**decimals, decimals, snap)}
            for name, value, multiplier, decimals in workload
        ],
        "boundaries": [case(amount, 18, snap) for amount in BOUNDARIES],
        "activation": "qualification only",
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    observed = json.dumps(run(), ensure_ascii=True, indent=2, sort_keys=True) + "\n"
    if args.verify is None:
        print(observed, end="")
    elif args.verify.read_bytes() != observed.encode("ascii"):
        parser.exit(1, "Recorded boundary evidence differs.\n")
    else:
        print("PASS: exact RC.11 monetary-boundary evidence reproduced")


if __name__ == "__main__":
    main()
