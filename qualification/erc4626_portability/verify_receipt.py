"""Check a pinned ERC-4626 comparison receipt and explain the recorded balances."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

from oracle import expectations


MAX_RECEIPT_BYTES = 1024 * 1024


def verified_summary(path, expected_sha256):
    if not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("expected a lowercase SHA-256 digest")
    with path.open("rb") as stream:
        raw = stream.read(MAX_RECEIPT_BYTES + 1)
    if len(raw) > MAX_RECEIPT_BYTES or sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("receipt exceeds the limit or differs from the retained SHA-256")

    receipt = json.loads(raw)
    protocol_bytes = Path(__file__).with_name("protocol.json").read_bytes()
    plan = json.loads(protocol_bytes)
    bindings = {"protocol_sha256": sha256(protocol_bytes).hexdigest(), "rc9_source": plan["native_source"],
                "rc9_wheel_sha256": plan["native_wheel_sha256"], "geth_commit": plan["geth_commit"],
                "geth_sha256": plan["geth_sha256"]}
    if any(receipt[key] != expected for key, expected in bindings.items()) or receipt["decision"] != "PASS":
        raise ValueError("receipt differs from the registered engines, protocol or outcome")

    operations = expectations(plan)
    final = operations["redeem-alice"]
    expected_balances = {f"asset/balanceOf(address)/{role}": amount for role, amount in final["asset"].items()}
    expected_balances.update({f"vault/balanceOf(address)/{role}": amount for role, amount in final["shares"].items()})
    expected_balances.update({"asset/totalSupply()": plan["initial_asset_supply"],
                              "vault/totalSupply()": final["share_supply"], "vault/totalAssets()": final["asset"]["vault"]})
    if any(receipt["terminal"][key] != expected for key, expected in expected_balances.items()):
        raise ValueError("terminal accounting differs from the registered integer oracle")
    counts = {"transactions": len(operations), "successes": sum(row["status"] for row in operations.values()),
              "ordered_events": sum(len(row["logs"]) for row in operations.values()),
              "preview_quotes": sum(row["quote"] is not None for row in operations.values()),
              "restored_receipts_per_engine": len(operations)}
    if any(receipt[key] != expected for key, expected in counts.items()):
        raise ValueError("receipt counts differ from the registered outcomes")
    return {"status": "PASS", **counts, "expected_refusals": counts["transactions"] - counts["successes"],
            "conserved_test_assets": plan["initial_asset_supply"], "vault_shares_remaining": final["share_supply"],
            "vault_test_assets_remaining": final["asset"]["vault"],
            "scope": "pinned local valueless comparison receipt", "receipt_sha256": expected_sha256}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--sha256", required=True, help="digest from the retained qualification record")
    parser.add_argument("--lang", choices=("en", "fr"), default="en")
    parser.add_argument("--json", action="store_true", help="emit a machine-readable result")
    args = parser.parse_args()
    try:
        result = verified_summary(args.receipt, args.sha256)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{'Échec' if args.lang == 'fr' else 'Verification failed'} — {error}\n")
    if args.json:
        print(json.dumps(result, sort_keys=True))
    elif args.lang == "fr":
        assets = f"{result['conserved_test_assets']:,}".replace(",", "\u202f")
        print("Reçu d’essai vérifié. {successes} opérations réussies, {expected_refusals} refus attendu.\n"
              "{assets} unités d’essai conservées, {vault_shares_remaining} part restante "
              "et {vault_test_assets_remaining} unité d’arrondi dans le coffre.".format(**result, assets=assets))
    else:
        print("Test receipt verified. {successes} successful operations and {expected_refusals} expected refusal.\n"
              "{conserved_test_assets:,} test asset units conserved, with {vault_shares_remaining} shares and "
              "{vault_test_assets_remaining} rounding unit remaining in the vault.".format(**result))


if __name__ == "__main__":
    main()
