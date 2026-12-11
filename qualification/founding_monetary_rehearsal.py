"""Verify genesis allocations and an atomic payment on an isolated TEST chain."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

from cryptogenesis import codec, genesis_ceremony, ledger, multihost, sdk, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from qualification import native_history
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture


RC13_SOURCE = "8aa36391db8cadd0fc80e74527261f6de66e31f9"
RC13_WHEEL = "546d503338fc85fbc708fac860fb5c3200ec84e320d9cd40a20f8e56439eb5de"
PROFILE = "sovereign.founding-monetary-proposal.v1"
FIELDS = {"schema", "status", "symbol", "decimals", "genesis_supply_whole_units",
          "post_genesis_issuance_atoms", "allocation_basis_points"}
ROLES = {"frontier-reserve", "network-security", "ecosystem", "treasury", "founder"}


def exact_allocations(proposal):
    if (type(proposal) is not dict or set(proposal) != FIELDS
            or proposal["schema"] != PROFILE or proposal["status"] != "owner-review"
            or proposal["symbol"] != "SOV"):
        raise ValueError("A pending SOV monetary proposal is required")
    scale = ledger._integer(proposal["decimals"], 0, 18, "proposed denomination")
    whole = ledger._integer(proposal["genesis_supply_whole_units"], 1, label="proposed opening supply")
    if ledger._integer(proposal["post_genesis_issuance_atoms"], label="post-genesis issuance") != 0:
        raise ValueError("The proposed supply permits no new issuance")
    ceiling = ledger._integer(whole * 10**scale, 1, label="opening supply in native atoms")
    shares = ledger._object(proposal["allocation_basis_points"], ROLES, "allocation shares")
    allocations = {}
    for name, points in sorted(shares.items()):
        points = ledger._integer(points, 1, 10_000, "allocation share")
        amount, remainder = divmod(ceiling * points, 10_000)
        if remainder:
            raise ValueError("An allocation would require fractional native atoms")
        allocations[name] = amount
    if sum(shares.values()) != 10_000 or sum(allocations.values()) != ceiling:
        raise ValueError("The proposed allocations do not reconcile")
    return ceiling, allocations


class VerifyOnlyCrypto(OpenSSLCrypto):
    def generate(self, algorithm):
        raise RuntimeError("The keyless reader cannot generate keys")

    def sign(self, key, message):
        raise RuntimeError("The keyless reader cannot sign")


def authenticate_runtime(release):
    if sha256(release.read_bytes()).hexdigest() != RC13_WHEEL:
        raise ValueError("The downloaded wheel differs from the pinned RC.13 build")
    with ZipFile(release) as wheel:
        for module in (ledger, genesis_ceremony, native_history):
            installed = Path(module.__file__).resolve()
            if (not installed.is_relative_to(Path(sys.prefix).resolve())
                    or installed.read_bytes() != wheel.read(module.__name__.replace(".", "/") + ".py")):
                raise ValueError("The ceremony or ledger verifier did not load from the authenticated wheel")


def certify_test_allocations(proposal, output):
    """Produce fresh TEST certificates without attributing them to a historical wheel."""
    ceiling, allocations = exact_allocations(proposal)
    output.mkdir(mode=0o700)
    crypto = OpenSSLCrypto()
    validators = tuple(f"validator-{i}" for i in range(4))
    governors = tuple(f"governor-{i}" for i in range(4))
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*validators, *governors, *allocations)}
    policies = {k: ledger.make_policy(v.values()) for k, v in keys.items()}
    spec = {
        "network": "SOVEREIGN founding allocation TEST rehearsal",
        "profile": "pq-only",
        "native_asset": {"symbol": "TEST", "decimals": proposal["decimals"]},
        "native_rounds": True, "sustained_rounds": True, "validator_replacement": True,
        "governors": {name: policies[name] for name in governors},
        "accounts": {name: {"balance": amount, "policy": policies[name]} for name, amount in allocations.items()},
    }
    with tempfile.TemporaryDirectory() as private:
        registrations = []
        for index, name in enumerate(validators):
            body = {"schema": multihost.REGISTRATION_SCHEMA, "validator": name,
                    "port": 8100 + index, "policy": policies[name]}
            signatures = wallet.sign_message(crypto, keys[name], multihost.REGISTRATION_DOMAIN + codec.canonical(body))
            path = Path(private) / f"{name}.json"
            wallet.write_json(path, {**body, "signatures": signatures})
            registrations.append(path)
        candidate = genesis_ceremony.prepare(spec, registrations)
        pin = candidate["chain_id"]
        approvals = [genesis_ceremony.approve(candidate, pin, kind, name, keys[name])
                     for kind, roster in (("validator", validators), ("governor", governors),
                                          ("owner", sorted(allocations))) for name in roster]
        sealed = genesis_ceremony.seal(candidate, pin, approvals, output / "sealed-test")
    genesis = candidate["genesis"]
    chain = StandardNativeLedger(genesis, crypto)
    retained = wallet.read_json(output / "sealed-test/consents.json")
    genesis_ceremony.verify_native_consents(chain, retained)
    if sdk.native_supply(chain)["total"] != str(ceiling):
        raise ValueError("The actual ledger differs from the opening allocations")
    draft = SealingFixture(chain, validators, keys)
    body = chain.transaction("transfer", "treasury", {"to": "ecosystem", "amount": 1})
    draft.include(ledger.envelope(body, wallet.sign_message(crypto, keys["treasury"], ledger.tx_message(body))))
    tip = draft.ledger.tip
    wallet.write_json(output / "seal.json", draft.seals[0])
    with closing(native_history.NativeHistory(genesis, pin, lambda height: wallet.read_json(output / "seal.json"),
                                              backend=VerifyOnlyCrypto())) as reader:
        reader.advance(1, tip)
        ending = {name: data["balance"] for name, data in reader.ledger.state["accounts"].items()}
        if (sum(ending.values()) != ceiling or ending["treasury"] + 1 != allocations["treasury"]
                or ending["ecosystem"] - 1 != allocations["ecosystem"]
                or reader.ledger.state_commitment() != draft.ledger.state_commitment()):
            raise ValueError("Keyless replay differs from the one-atom conservation check")
    substituted = dict(genesis, native_asset={"symbol": "SOV", "decimals": proposal["decimals"]})
    production_symbol = StandardNativeLedger(substituted, crypto)
    try:
        genesis_ceremony.verify_native_consents(production_symbol, retained)
    except ValueError:
        pass
    else:
        raise ValueError("Changing the asset symbol failed to invalidate TEST consent")
    result = {
        "schema": "sovereign.founding-allocations-test-rehearsal.v1",
        "scope": "Disposable TEST ceremony. No financial authority or live network.",
        "proposal": codec.digest(PROFILE, proposal),
        "opening_supply_atoms": str(ceiling), "allocated_atoms": {k: str(v) for k, v in allocations.items()},
        "decimals": proposal["decimals"], "asset": "TEST",
        "test_chain_id": pin, "qualified_roles": sealed["approved_roles"],
        "certified_height": 1, "certified_tip": tip, "keyless": True,
        "symbol_substitution_refused": True,
    }
    return result


def rehearse(proposal, output):
    result = certify_test_allocations(proposal, output)
    result.update(source=RC13_SOURCE, wheel_sha256=RC13_WHEEL)
    wallet.write_json(output / "receipt.json", result)
    print(json.dumps(result, indent=2, sort_keys=True))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--proposal", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    authenticate_runtime(args.wheel)
    rehearse(json.loads(args.proposal.read_bytes()), args.output)


if __name__ == "__main__":
    main()
