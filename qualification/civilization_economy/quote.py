"""Authenticate the offered right and the prospective buyer's unspent balance from native public seals."""

import argparse
from pathlib import Path

from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import observe_history
from sovereign_compute import omega_assets, omega_commerce

from .customer import HERE, encode, load, require, sha


def read_quote(
    folder, head_file, expected_head, expected_registration, expected_transaction
):
    require(
        sha(head_file.read_bytes()) == expected_head,
        "wrong external native offer checkpoint",
    )
    pin = load(head_file)
    registration_file = folder / "registered-asset-receipt.json"
    require(
        sha(registration_file.read_bytes()) == expected_registration,
        "wrong registered asset",
    )
    reg = load(registration_file)
    terms = load(folder / "prospective-mission.json")["terms"]["commerce"]
    tender = load(HERE / "terms.json")
    quote = None

    def observe(chain, block):
        nonlocal quote
        if block is None:
            return
        if chain.height == reg["head"]["height"]:
            require(
                state_head(chain) == reg["head"], "registered asset is on another chain"
            )
        for packet in block["body"]["transactions"]:
            tx = transaction_id(packet)
            if tx != expected_transaction:
                continue
            body = packet["body"]
            payload = body["payload"]
            data = payload["input"]
            require(
                body["actor"] == terms["owner"]
                and payload["action"] == omega_commerce.OFFER
                and data["contract"] == terms["asset_contract"],
                "wrong offer owner, contract or operation",
            )
            view = omega_assets.inspect(
                chain,
                data["contract"],
                load(folder / "asset.json"),
                account=terms["customer"],
            )
            rights = omega_assets.decode_terms(data["terms"])
            require(
                rights
                == {
                    "rights": ["operate"],
                    "exclusive": False,
                    "revocable": False,
                    "expires": terms["until"],
                }
                and view["qualification"] == "exact-settled-job"
                and view["principal"]["can_operate"] is False
                and view["principal"]["paid_quote"]["amount"]
                == data["amount"]
                == terms["licence_price"]
                == tender["native_offer"]["price_test"]
                and data["buyer"]
                == chain._state["accounts"][terms["customer"]]["compute_id"]
                and chain._state["accounts"][terms["customer"]]["balance"]
                == tender["buyer"]["endowment_test"],
                "the modeled buyer already has rights or its quote differs",
            )
            quote = {
                "schema": "sovereign.civilization.prospective-certified-quote.v1",
                "native_transaction": tx,
                "offer_height": chain.height,
                "source_head": state_head(chain),
                "source_checkpoint_sha256": expected_head,
                "asset_registration_sha256": expected_registration,
                "technical_instrument_sha256": reg["implementation_sha256"],
                "seller": terms["owner"],
                "buyer": terms["customer"],
                "amount_test": data["amount"],
                "rights": rights,
                "eligible_qualification": view["qualification"],
                "valid_through_height": data["deadline"],
                "buyer_preexisting_operation_right": False,
                "buyer_balance_before_purchase_test": chain._state["accounts"][
                    terms["customer"]
                ]["balance"],
            }

    ledger = observe_history(folder / "genesis.json", folder / "seals", pin, observe)
    require(
        state_head(ledger) == pin and quote and quote["offer_height"] == pin["height"],
        "expected original prospective quote not at selected state",
    )
    return quote


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--head", type=Path, required=True)
    p.add_argument("--head-sha256", required=True)
    p.add_argument("--registration-sha256", required=True)
    p.add_argument("--transaction", required=True)
    a = p.parse_args()
    print(
        encode(
            read_quote(
                a.folder, a.head, a.head_sha256, a.registration_sha256, a.transaction
            )
        ).decode(),
        end="",
    )


if __name__ == "__main__":
    main()
