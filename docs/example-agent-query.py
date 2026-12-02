"""Verify a page of stock-count capabilities in the public valueless commerce example."""
import argparse
import json
from pathlib import Path

from cryptogenesis.wallet import read_json
from qualification.public_commerce import BUYER, DOCUMENT
from sovereign_compute import graph_catalogue, omega_assets, proof_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("--pins", type=Path, required=True, help="retained public_commerce pin file")
    args = parser.parse_args()
    pins = read_json(args.pins)["primary"]
    ledger = proof_bundle.load_history(args.history, pins)
    # Contract 1 is the stock-count instrument in this particular public example.
    # No description is fabricated for any other asset.
    documents = {1: DOCUMENT}
    query = {"goal": "recount", "account": BUYER, "unit": "asset"}
    cursor = None
    seen = set()
    matches = []
    pages = 0
    while True:
        page = graph_catalogue.page(ledger, documents.__getitem__, after=cursor, **query)
        cursor = graph_catalogue.verify_page(ledger, page, expected_after=cursor, **query)
        pages += 1
        matches.extend(row["contract"] for row in page["entries"] if row["matches"])
        if cursor is None:
            break
        encoded = json.dumps(cursor, sort_keys=True)
        if encoded in seen:
            raise ValueError("repeated discovery cursor")
        seen.add(encoded)
    asset = omega_assets.inspect(ledger, 1, DOCUMENT, account=BUYER)
    if matches != [1]:
        raise ValueError("unexpected stock-count fixture catalogue")
    print(json.dumps({"verified": True, "height": ledger.height, "contract": asset["contract"],
                      "query": query, "pages": pages, "matches": matches, "next": cursor, "rights": asset["principal"],
                      "authority": "read-only"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
