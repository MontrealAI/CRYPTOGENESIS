"""Fresh-process readback of a restored disposable native TEST observer.

Invoked only by the isolated stack on its own extracted stock source and
temporary directory. Pins arrive over stdin independently of IPFS. No wallet
backup, validator key, new account, signing operation or network connection.
"""
from contextlib import closing
from pathlib import Path
import sys


def require(value, message):
    if not value:
        raise ValueError(message)


def inspect(store, wallet_sdk, pins):
    chain = store.ledger
    require(store.validator is None and chain.height == pins["height"], "observer role or height")
    require(chain.chain_id == pins["chain"] and chain.tip == pins["tip"], "observer history")
    require(chain.state_commitment() == pins["state"], "observer state")
    require(store.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "observer integrity")
    balances = chain.state["accounts"]
    require(sum(row["balance"] for row in balances.values()) == pins["supply"], "observer supply")
    block = store.block(pins["receipt_height"])
    receipt = wallet_sdk.certify([block], pins["transaction"])
    require(receipt == {"chain_id": pins["chain"], "block_id": pins["receipt_block"],
                        "id": pins["transaction"], "height": pins["receipt_height"],
                        "state": "verified"}, "observer settled receipt")
    return receipt


def main():
    stock, directory = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    sys.path.insert(0, str(stock))
    from cryptogenesis import codec, wallet_sdk
    from cryptogenesis.node import Store
    from qualification.unified_network import StandardCrypto

    class Keyless(StandardCrypto):
        def generate(self, *args, **kwargs):
            raise RuntimeError("no observer key generation")

        def sign(self, *args, **kwargs):
            raise RuntimeError("no observer signing")

    request = codec.loads(sys.stdin.buffer.read(codec.MAX_BYTES + 1))
    genesis = request["genesis"]
    require(genesis["native_asset"]["symbol"] == "TEST" and "financial_authority" not in genesis,
            "expected a disposable TEST observer")
    with closing(Store(directory, genesis, crypto=Keyless())) as observer:
        receipt = inspect(observer, wallet_sdk, request["pins"])
    sys.stdout.buffer.write(codec.canonical(receipt))


if __name__ == "__main__":
    main()
