"""Sign and independently restore a fresh TEST history for one settlement transcript."""

from argparse import ArgumentParser
from contextlib import closing
from json import dumps
from pathlib import Path

from cryptogenesis import ledger, wallet
from cryptogenesis.node import Store
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture

from .cli import read_freeze
from .model import SEATS
from .proposal import NATIVE_FEE_RESERVATION, NATIVE_TRANSFER_FEE
from .study import settlement_fixture


SCOPE = "tokenogenesis-local-test-only-v1"
PAYER = "test-payer"
ESCROW = "test-escrow"
COLLECTOR = "network-fees"
DEMO_FUNDING = 500


class KeylessCrypto(StandardCrypto):
    def generate(self, algorithm):
        raise PermissionError("the recovery verifier has no key generation authority")

    def sign(self, key, message):
        raise PermissionError("the recovery verifier has no signing authority")


def balances(chain):
    return {account: row["balance"] for account, row in chain.state["accounts"].items()}


def create(root, frozen):
    case, family, events, receipt = settlement_fixture(frozen)
    used = receipt["disposition"]
    payments = list(used["seats_paid"].items()) + [
        (case.checker, used["verification_paid"]["checker"]),
        (case.reviewer, used["verification_paid"]["reviewer"]),
        (PAYER, used["unused_reservation_returned"])]
    payments = [(payee, units) for payee, units in payments if units]
    # Provision even an otherwise unnecessary refund and every possible payee at opening time.
    maximum = used["committed_credits"] + NATIVE_FEE_RESERVATION
    fee_total = (len(payments) + 1) * NATIVE_TRANSFER_FEE
    if maximum > DEMO_FUNDING or fee_total > NATIVE_FEE_RESERVATION:
        raise ValueError("the fresh TEST payer did not fully fund the contract and all native fees")
    if fee_total != NATIVE_FEE_RESERVATION:
        raise ValueError("the registered fixture changed its payment count; requalify its refund path")

    backend = StandardCrypto()
    validators = tuple(f"validator-{i}" for i in range(len(SEATS)))
    governors = tuple(f"governor-{i}" for i in range(len(SEATS)))
    accounts = (PAYER, ESCROW, COLLECTOR, *SEATS, case.checker, case.reviewer)
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*accounts, *validators, *governors)}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis = ledger.make_genesis(
        {name: {"balance": DEMO_FUNDING if name == PAYER else 0, "policy": policy(name)} for name in accounts},
        {name: policy(name) for name in validators}, SCOPE, pq_only=True, validator_replacement=True,
        native_rounds=True, sustained_rounds=True, governors={name: policy(name) for name in governors},
        native_asset={"symbol": "TEST", "decimals": 0},
        native_fees={"collector": COLLECTOR, "registration": 5, "transfer": NATIVE_TRANSFER_FEE},
    )
    initial = StandardNativeLedger(genesis, backend)
    fixture = SealingFixture(initial, validators, keys)
    root.mkdir()
    seals = root / "seals"
    seals.mkdir()

    def transfer(actor, payee, value):
        body = fixture.ledger.transaction("transfer", actor, {"to": payee, "amount": value})
        signature = wallet.sign_message(backend, keys[actor], ledger.tx_message(body))
        fixture.include(ledger.envelope(body, signature))
        wallet.write_json(seals / f"{fixture.ledger.height:08d}.json", fixture.seals[-1])

    # Fund the complete synthetic contract plus the actual maximum number of ledger fees.
    transfer(PAYER, ESCROW, maximum - NATIVE_TRANSFER_FEE)
    for payee, units in payments:
        transfer(ESCROW, payee, units)

    closing_balances = balances(fixture.ledger)
    expected = {**used["seats_paid"], case.checker: used["verification_paid"]["checker"],
                case.reviewer: used["verification_paid"]["reviewer"], ESCROW: 0, COLLECTOR: fee_total,
                PAYER: DEMO_FUNDING - (used["committed_credits"] - used["unused_reservation_returned"]) - fee_total}
    if closing_balances != expected or sum(closing_balances.values()) != sum(balances(initial).values()):
        raise ValueError("native settlement does not match the exact funded accounting")
    checkpoint = {"scope": SCOPE, "chain_id": initial.chain_id, "height": fixture.ledger.height,
                  "tip": fixture.ledger.tip, "state_root": fixture.ledger.state_commitment(),
                  "balances": closing_balances, "test_supply": DEMO_FUNDING}
    wallet.write_json(root / "genesis.json", genesis)
    wallet.write_json(root / "checkpoint.json", checkpoint)
    wallet.write_json(root / "simulation-inputs.json", {"events": events, "receipt": receipt})
    wallet.write_json(root / "native-settlement.json", {"scope": SCOPE, "simulated_contract_family": family,
        "original_research_envelope": case.budget, "contract_reservation": used["committed_credits"],
        "native_rail_fees": fee_total, "fully_costed_reservation": maximum,
        "passes_original_envelope_with_native_fees": maximum <= case.budget, "fresh_TEST_demo_funding": DEMO_FUNDING,
        "network_fee_credits": closing_balances[COLLECTOR], "new_money_created": 0, "enrolled_fixture_validators": len(validators),
        "quorum": initial.quorum, "network_exposure": "same-process isolated test fixture",
        "on_chain_adjudication": False, "financial_activation": False})
    return checkpoint


def verify(root, pin, destination):
    if pin.get("scope") != SCOPE or pin.get("test_supply") != DEMO_FUNDING:
        raise ValueError("the verifier needs the retained checkpoint for this TEST fixture")
    genesis = wallet.read_json(root / "genesis.json")
    if genesis.get("name") != SCOPE or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}:
        raise ValueError("the archive is outside the TEST fixture scope")
    backend = KeylessCrypto()
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(root / "seals"), backend=backend)) as history:
        restore(history, pin["height"], pin["tip"], destination)
    with closing(Store(destination, genesis, crypto=backend)) as observer:
        observed = balances(observer.ledger)
        if (observer.ledger.state_commitment() != pin["state_root"] or observed != pin["balances"]
                or sum(observed.values()) != pin["test_supply"] or observer._pinned_validator is not None):
            raise ValueError("keyless recovery differs from the retained certified state")
    return {"scope": SCOPE, "verified": True, "keyless": True, "height": pin["height"],
            "state_root": pin["state_root"], "test_supply": pin["test_supply"]}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("create")
    make.add_argument("output", type=Path)
    make.add_argument("--freeze", type=Path)
    check = sub.add_parser("verify")
    check.add_argument("archive", type=Path)
    check.add_argument("--pin", type=Path, required=True)
    check.add_argument("--restore", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.action == "create":
        print(dumps(create(args.output, read_freeze(args.freeze)), sort_keys=True))
    else:
        print(dumps(verify(args.archive, wallet.read_json(args.pin), args.restore), sort_keys=True))


if __name__ == "__main__":
    main()
