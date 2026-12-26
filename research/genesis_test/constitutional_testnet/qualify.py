"""Reproduce the monetary TEST acceptance and exact stock governance boundary.

The entry point creates only disposable, in-memory TEST custody. It exports
no private or public keys, genesis bytes, transactions, or operational state.
It never runs a gateway, opens a socket or requests financial authority.
"""
from argparse import ArgumentParser
from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

STOCK = "f7cd5edd2b927041df41a9d539f809f12424e3ea"
HERE = Path(__file__).resolve().parent
BPS = {"frontier-reserve": 5000, "network-security": 2000, "ecosystem": 1500,
       "treasury": 978, "founder": 522}
ATOMS = 10**18


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON property")
        result[key] = value
    return result


def validate_profile(p):
    expected = dict(schema="sovereign.constitutional-testnet.intent.v1",
        name="SOVEREIGN Ω v3.3.3 | THE LAST GENESIS — CONSTITUTIONAL TESTNET ∞",
        status="isolated-qualification-only", source_revision=STOCK,
        native_asset={"symbol": "TEST", "decimals": 9}, supply_whole_units="1000000000",
        supply_atoms=str(ATOMS), post_opening_issuance_atoms="0", allocation_basis_points=BPS,
        validator_seats=4, finality_quorum=3, separate_from_community_test_00001=True,
        financial_activation=False, deployment_authorized=False)
    if json.dumps(p, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Profile differs from the isolated qualification intent")
    return p


def profile():
    return validate_profile(json.loads((HERE / "profile.json").read_text(encoding="utf-8"),
                                       object_pairs_hook=unique))


def run_stock(root):
    profile()
    sys.path.insert(0, str(root))
    from cryptogenesis import ledger, wallet, sdk, codec, founder_authority, sov_constitution
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from qualification.native_history import NativeHistory
    from qualification.wallet_journey import SealingFixture
    for mod in (ledger, wallet, sdk, codec, founder_authority, sov_constitution):
        if not Path(mod.__file__).resolve().is_relative_to(root):
            raise RuntimeError("Wrong runtime source")
    if sov_constitution.OPENING_ATOMS != ATOMS or dict(sov_constitution.ALLOCATION_BPS) != BPS:
        raise RuntimeError("Stock monetary terms differ")
    crypto = StandardCrypto()
    seats = tuple(f"test-validator-{n}" for n in range(4))
    governors = tuple(f"test-governor-{n}" for n in range(4))
    payees = tuple(f"test-payee-{n}" for n in range(4))
    allocation = {name: ATOMS * points // 10_000 for name, points in BPS.items()}
    names = (*allocation, *payees, "fees", *seats, *governors, "test-office")
    # Wallet material stays in process and never appears in an archive or receipt.
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in names}
    pol = {name: ledger.make_policy(k.values()) for name, k in keys.items()}
    genesis = ledger.make_genesis(
        {n: {"balance": allocation.get(n, 0), "policy": pol[n]}
         for n in (*allocation, *payees, "fees")},
        {n: pol[n] for n in seats}, name="Disposable constitutional monetary TEST qualification",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={n: pol[n] for n in governors}, native_asset={"symbol": "TEST", "decimals": 9},
        native_fees={"collector": "fees", "transfer": 9, "registration": 14},
        validator_economics={"share_bps": 3333, "payees": dict(zip(seats, payees, strict=True))})
    chain = StandardNativeLedger(genesis, crypto)
    if chain.quorum != 3 or sdk.native_supply(chain)["total"] != str(ATOMS):
        raise RuntimeError("Native monetary initialization differs")
    if set(n for n, row in chain.state["accounts"].items() if row["balance"]) != set(allocation):
        raise RuntimeError("Unexpected funded role")
    for name, balance in allocation.items():
        if chain.state["accounts"][name]["balance"] != balance:
            raise RuntimeError("Native allocation differs")
    fixture = SealingFixture(chain, seats, keys)
    payment = chain.transaction("transfer", "founder", {"to": "ecosystem", "amount": 1})
    envelope = ledger.envelope(payment, wallet.sign_message(crypto, keys["founder"], ledger.tx_message(payment)))
    fixture.include(envelope)
    after = fixture.ledger
    class Keyless(StandardCrypto):
        def generate(self, *args, **kwargs):
            raise RuntimeError("Keyless verifier cannot generate")
        def sign(self, *args, **kwargs):
            raise RuntimeError("Keyless verifier cannot sign")
    with closing(NativeHistory(genesis, chain.chain_id, lambda height: fixture.seals[height - 1],
                               backend=Keyless())) as reader:
        reader.advance(1, after.tip)
        ending = reader.ledger.state["accounts"]
        if (reader.ledger.state_commitment() != after.state_commitment()
                or sum(a["balance"] for a in ending.values()) != ATOMS
                or ending["founder"]["balance"] != allocation["founder"] - 10
                or ending["ecosystem"]["balance"] != allocation["ecosystem"] + 1):
            raise RuntimeError("Independent native monetary replay failed")
    def refusal(operation, expected):
        try:
            operation()
        except ledger.LedgerError as exc:
            if expected not in str(exc):
                raise RuntimeError("Unexpected refusal: " + str(exc)) from exc
        else:
            raise RuntimeError("Required refusal did not occur")
    before = after.state_commitment()
    refusal(lambda: after.prepare_block([envelope]), "stale account nonce")
    if after.state_commitment() != before:
        raise RuntimeError("Duplicate request changed state")
    other = deepcopy(genesis)
    other["name"] = "Separate disposable identity comparison"
    otherchain = StandardNativeLedger(other, Keyless())
    if otherchain.chain_id == chain.chain_id:
        raise RuntimeError("Distinct synthetic origins have the same identity")
    refusal(lambda: otherchain.prepare_block([envelope]), "transaction belongs to another chain")
    # No financial authority may be added to the real TEST profile. This probes
    # the stock rejection of a TEST-only enrollment, not a production ceremony.
    proposed = deepcopy(genesis)
    proposed["founder_authority"] = {"schema": founder_authority.SCHEMA,
        "identity": "test-office", "policy": pol["test-office"],
        "allocation_accounts": {name: name for name in BPS}}
    refusal(lambda: StandardNativeLedger(proposed, Keyless()), "requires the governed financial profile")
    # A synthetic pin in a refused in-memory fixture demonstrates the second
    # denomination boundary. Do not create a SOV ledger, activate or export it.
    proposed["financial_authority"] = codec.digest("disposable-qualification", "not-authority")
    refusal(lambda: StandardNativeLedger(proposed, Keyless()), "requires the constitutional SOV denomination")
    return {"schema": "sovereign.constitutional-testnet.qualification.v1", "source_revision": STOCK,
            "scope": "disposable in-memory TEST monetary fixture only; not deployment authority",
            "asset": "TEST", "decimals": 9, "supply_atoms": str(ATOMS),
            "allocation_atoms": {name: str(value) for name, value in allocation.items()},
            "native_finality": "3-of-4", "certified_fixture_height": 1,
            "keyless_replay": "PASS", "native_supply_conservation": "PASS",
            "duplicate_transaction": "REFUSED", "cross_chain_transaction": "REFUSED",
            "test_founder_without_financial_authority": "REFUSED",
            "test_founder_with_disposable_pin": "REFUSED",
            "full_constitutional_test_profile": "HOLD: stock founder authority requires financial SOV denomination",
            "public_launch": False, "financial_activation": False, "private_keys_exported": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="local Git checkout with exact stock revision")
    args = parser.parse_args()
    repo = args.repo.resolve()
    profile()
    revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", STOCK + "^{commit}"], text=True).strip()
    if revision != STOCK:
        raise RuntimeError("Stock revision is not present")
    with tempfile.TemporaryDirectory(prefix="constitutional-test-fixture-") as tmp:
        root = Path(tmp).resolve()
        archive = root / "source.tar"
        with archive.open("wb") as out:
            subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", STOCK,
                            "cryptogenesis", "qualification", "sovereign_compute"], stdout=out, check=True)
        stock = root / "source"
        stock.mkdir()
        with tarfile.open(archive) as bundle:
            bundle.extractall(stock, filter="data")
        # Record the exact archived bytes, independent of a working checkout.
        with archive.open("rb") as stream:
            sha = hashlib.file_digest(stream, "sha256").hexdigest()
        result = run_stock(stock)
        result["stock_archive_sha256"] = sha
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
