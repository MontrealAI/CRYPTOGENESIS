"""Certify native account growth beyond 1,024 and verify a late wallet against a detached head."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

from cryptogenesis import ledger, sdk, state_pages, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.delayed_settlement import pins
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


OPENING = 704
TOTAL = 1_027
NEW = tuple(f"wallet-{n:04d}" for n in range(OPENING + 1, TOTAL + 1))
SEATS = tuple(f"validator-{n}" for n in range(4))
GOVERNORS = tuple(f"governor-{n}" for n in range(4))
OPENING_NAMES = ("fees", "sponsor", *(f"member-{n:04d}" for n in range(OPENING - 2)))
FUNDING, REGISTRATION_FEE, TRANSFER_FEE, SPEND = 5, 3, 1, 2


def certify(directory, head_file):
    if head_file.exists() or directory.exists():
        raise ValueError("use a fresh history directory and a new detached head file")
    blocks = directory / "blocks"
    blocks.mkdir(parents=True)
    crypto = StandardCrypto()
    names = (*OPENING_NAMES, *SEATS, *GOVERNORS, *NEW)
    with ThreadPoolExecutor(max_workers=4) as workers:
        generated = workers.map(lambda _: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS), names)
        keys = dict(zip(names, generated, strict=True))
    policies = {name: ledger.make_policy(pair.values()) for name, pair in keys.items()}
    initial = {name: 1 for name in OPENING_NAMES}
    initial.update(fees=0, sponsor=len(NEW) * (FUNDING + REGISTRATION_FEE))
    genesis = ledger.make_genesis(
        {name: {"balance": units, "policy": policies[name]} for name, units in initial.items()},
        {name: policies[name] for name in SEATS}, "Disposable native account capacity qualification",
        native_asset={"symbol": "TEST", "decimals": 0}, pq_only=True, native_rounds=True,
        sustained_rounds=True, validator_replacement=True, governors={name: policies[name] for name in GOVERNORS},
        native_fees={"collector": "fees", "transfer": TRANSFER_FEE, "registration": REGISTRATION_FEE})
    chain = StandardNativeLedger(genesis, crypto)
    wallet.write_json(directory / "genesis.json", genesis)

    def include(kind, actor, payload, new_owner=None):
        tx = chain.transaction(kind, actor, payload, valid_for=1)
        proof = wallet.sign_message(crypto, keys[new_owner], ledger.proof_message(tx)) if new_owner else None
        packet = ledger.envelope(tx, wallet.sign_message(crypto, keys[actor], ledger.tx_message(tx)), proof=proof)
        body = chain.prepare_block([packet])
        votes = {v: wallet.sign_message(crypto, keys[v], chain.finality_message(body)) for v in SEATS[:chain.quorum]}
        block = {"body": body, "certificate": votes}
        chain.commit(block)
        wallet.write_json(blocks / f"{chain.height:05d}.json", block)

    for name in NEW:
        include("sponsor_account", "sponsor", {"account": name, "amount": FUNDING, "policy": policies[name]}, name)
    include("transfer", NEW[-1], {"to": "sponsor", "amount": SPEND})
    wallet.write_json(directory / "wallet-proof.json", sdk.balance_proof(chain, NEW[-1]))
    wallet.write_json(head_file, pins(chain))
    return pins(chain)


def verify(directory, trusted):
    genesis = wallet.read_json(directory / "genesis.json")
    chain = StandardNativeLedger(genesis, StandardCrypto())
    if (chain.chain_id != trusted["chain_id"] or trusted["height"] != len(NEW) + 1
            or set(genesis["accounts"]) != set(OPENING_NAMES) or "financial_authority" in genesis):
        raise ValueError("unexpected qualification genesis or independently supplied head")
    for height in range(1, trusted["height"] + 1):
        block = wallet.read_json(directory / "blocks" / f"{height:05d}.json")
        chain.commit(block)
        rows = block["body"]["transactions"]
        if len(rows) != 1:
            raise ValueError("expected one signed operation per certified block")
        body = rows[0]["body"]
        payload = body["payload"]
        if height <= len(NEW):
            if ((body["kind"], body["actor"], payload["account"], payload["amount"], payload["fee"]) !=
                    ("sponsor_account", "sponsor", NEW[height - 1], FUNDING, REGISTRATION_FEE)):
                raise ValueError("certified registration differs from the qualification workload")
        elif ((body["kind"], body["actor"], payload["to"], payload["amount"], payload["fee"]) !=
              ("transfer", NEW[-1], "sponsor", SPEND, TRANSFER_FEE)):
            raise ValueError("late owner expenditure differs from the workload")
    if pins(chain) != trusted:
        raise ValueError("certified replay differs from the supplied terminal head")
    state = chain.state
    accounts = state["accounts"]
    fees = REGISTRATION_FEE * len(NEW) + TRANSFER_FEE
    if (len(accounts) != TOTAL or accounts["fees"]["balance"] != fees or accounts["sponsor"]["balance"] != SPEND
            or any(accounts[k]["balance"] != FUNDING or accounts[k]["nonce"] for k in NEW[:-1])):
        raise ValueError("registered balances, nonces or fees differ")
    proof = wallet.read_json(directory / "wallet-proof.json")
    arguments = dict(chain_id=chain.chain_id, height=chain.height, tip=chain.tip,
                     state_root=chain.state_commitment(), account=NEW[-1])
    balance = sdk.verify_balance_proof(proof, **arguments)
    position = proof["record"]["position"]
    if (balance != str(FUNDING - TRANSFER_FEE - SPEND) or accounts[NEW[-1]]["nonce"] != 1
            or position != (TOTAL - 1) // state_pages.PAGE_SIZE):
        raise ValueError("late owner proof differs from the final certified account")
    modified = deepcopy(proof)
    next(row[1] for row in modified["record"]["page"] if row[0] == NEW[-1])["balance"] += 1
    try:
        sdk.verify_balance_proof(modified, **arguments)
    except ValueError:
        pass
    else:
        raise ValueError("changed wallet balance was accepted")
    manifest = state_pages.index(state)
    pages = {state_pages.page_digest(page): page for page in state_pages.contents(state)}
    if state_pages.restore(manifest, pages.__getitem__) != state:
        raise ValueError("restored native account pages differ")
    return {"opening_accounts": OPENING, "registered_with_owner_proof": len(NEW), "terminal_accounts": TOTAL,
            "certified_blocks": chain.height, "validator_quorum": chain.quorum, "validators": chain.validator_count,
            "wallet": NEW[-1], "one_based_wallet_page": position + 1, "wallet_balance": balance,
            "wallet_nonce": accounts[NEW[-1]]["nonce"], "native_fees": fees, "supply": sdk.native_supply(chain)["total"],
            "modified_balance_rejected": True, "restored_pages": len(manifest["pages"]), "trusted_head": trusted,
            "protocol_capacity": chain.account_capacity,
            "scope": "Valueless, single-host native certificate and page qualification. Network throughput and maximum population remain unmeasured."}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--head", type=Path, required=True, help="write a detached head or verify against an independently retained copy")
    args = parser.parse_args()
    result = (certify(args.directory, args.head) if args.action == "certify"
              else verify(args.directory, wallet.read_json(args.head)))
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
