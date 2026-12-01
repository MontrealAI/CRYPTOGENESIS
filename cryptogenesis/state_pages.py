"""Canonical state pages committed by the sustained native genesis profile."""

from .codec import canonical, digest


SCHEMA = "cryptogenesis.paged-state.v1"
PAGE_SIZE = 16
MAX_ACCOUNTS = 32_768
MAX_PAGES = MAX_ACCOUNTS // PAGE_SIZE


def batches(accounts):
    names = sorted(accounts)
    for offset in range(0, len(names), PAGE_SIZE):
        yield [[name, accounts[name]] for name in names[offset:offset + PAGE_SIZE]]


def page_digest(page):
    return digest("ledger-account-page", page)


def index(state):
    return {"schema": SCHEMA, "count": len(state["accounts"]),
            "metadata": {key: value for key, value in state.items() if key != "accounts"},
            "pages": [page_digest(page) for page in batches(state["accounts"])]}


def root(manifest):
    return digest("ledger-paged-state", manifest)


def restore(manifest, fetch):
    if (type(manifest) is not dict or set(manifest) != {"schema", "count", "metadata", "pages"}
            or manifest["schema"] != SCHEMA or type(manifest["count"]) is not int
            or not 1 <= manifest["count"] <= MAX_ACCOUNTS
            or type(manifest["metadata"]) is not dict or "accounts" in manifest["metadata"]
            or type(manifest["pages"]) is not list
            or len(manifest["pages"]) != (manifest["count"] + PAGE_SIZE - 1) // PAGE_SIZE):
        raise ValueError("invalid authenticated state page index")
    accounts = {}
    previous = ""
    for number, commitment in enumerate(manifest["pages"]):
        page = fetch(commitment)
        expected = min(PAGE_SIZE, manifest["count"] - number * PAGE_SIZE)
        if type(page) is not list or len(page) != expected or page_digest(page) != commitment:
            raise ValueError("state page does not match the authenticated index")
        for entry in page:
            if type(entry) is not list or len(entry) != 2 or type(entry[0]) is not str or entry[0] <= previous:
                raise ValueError("state accounts must be unique and in canonical order")
            previous, account = entry
            accounts[previous] = account
    canonical(manifest["metadata"])
    return {"accounts": accounts, **manifest["metadata"]}
