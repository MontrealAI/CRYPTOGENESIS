"""Evidence-bound productive work and retained-instrument reuse, native TEST only.

The existing stock compute/Job rules are exercised on a disposable 1B TEST
fixture with actual public historical meter data and independent SQL checking.
No autonomous model, physical device, commercial transaction, financial
authority, external payment or operational key is involved.
"""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

STOCK = "f7cd5edd2b927041df41a9d539f809f12424e3ea"


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def exercise(stock):
    sys.path.insert(0, str(stock))
    from cryptogenesis import codec, ledger, sdk, submission, wallet
    from qualification.checkpoint_sync import state_head
    from qualification.native_history import NativeHistory
    from qualification.productive_frontier import raw_day, conventional
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from qualification.wallet_journey import SealingFixture
    from sovereign_compute import frontier_capture as capture, native, productive_meter
    from importlib.metadata import version

    require(version("wasmtime") == "51.0.0", "native Compute dependency differs")
    for mod in (ledger, capture, productive_meter):
        require(Path(mod.__file__).resolve().is_relative_to(stock), "unexpected source module")

    class Keyless(StandardCrypto):
        def generate(self, *a, **k):
            raise RuntimeError("observer generated a key")
        def sign(self, *a, **k):
            raise RuntimeError("observer signed")

    crypto = StandardCrypto()
    allocations = {"frontier-reserve": 500_000_000_000_000_000,
                   "network-security": 200_000_000_000_000_000,
                   "ecosystem": 150_000_000_000_000_000,
                   "treasury": 97_800_000_000_000_000,
                   "founder": 52_200_000_000_000_000}
    roles = tuple("seat-" + str(i) for i in range(4))
    governors = tuple("governor-" + str(i) for i in range(4))
    accounts = (*allocations, "worker", "successor-worker", "reviewer", "arbiter", "collector")
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*accounts, *roles, *governors)}
    def policy(name):
        return ledger.make_policy(keys[name].values())
    genesis = ledger.make_genesis(
        {name: {"balance": allocations.get(name, 0), "policy": policy(name)} for name in accounts},
        {name: policy(name) for name in roles}, "Disposable constitutional productive TEST",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={name: policy(name) for name in governors},
        native_asset={"symbol": "TEST", "decimals": 9},
        native_fees={"collector": "collector", "registration": 14, "transfer": 9})
    genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
    initial = StandardNativeLedger(genesis, crypto)
    require("financial_authority" not in genesis and "founder_authority" not in genesis,
            "fixture must not carry financial authority")
    fixture = SealingFixture(initial, roles, keys)
    supply = str(sum(allocations.values()))
    def conserved():
        require(sdk.native_supply(fixture.ledger)["total"] == supply, "native supply changed")
    def sign(body):
        return ledger.envelope(body, wallet.sign_message(crypto, keys[body["actor"]],
                               ledger.tx_message(body)))
    def include(kind, actor, payload):
        body = fixture.ledger.transaction(kind, actor, payload, valid_for=1)
        packet = sign(body)
        fixture.include(packet)
        conserved()
        return {"height": fixture.ledger.height, "transaction": submission.transaction_id(packet)}
    # Initial fixture roles get exactly their own operational fees, not reward principal.
    for name, amount in (("worker", 6), ("successor-worker", 6), ("reviewer", 6), ("arbiter", 3)):
        include("transfer", "frontier-reserve", {"to": name, "amount": amount, "fee": 9})

    def pin(value):
        return codec.digest("constitutional-productive-test-v1", value)
    instrument = sha256(Path(productive_meter.__file__).read_bytes()).hexdigest()
    policy_doc = {"schema": capture.POLICY, "classes": ["A", "B"],
                  "criterion": pin("complete 1440-minute day and exact 96 quarter totals"),
                  "baseline": pin("independent SQLite group-by sum"),
                  "method": pin("exact Decimal computation and independent SQL comparison"),
                  "trust": pin("public pinned historical input; synthetic role custody"),
                  "disputes": pin("negative review before separate arbiter approval"),
                  "limits": {"evidence_bytes": 50000, "verification_cpu_ms": 1000}}
    rights = {"schema": capture.RIGHTS, "mode": "controlled", "asset": pin(instrument),
              **{name: pin({"field": name, "scope": "fixture instrument; no legal or financial rights granted"})
                 for name in ("attribution", "licence", "operations", "ownership", "revenue")}}
    opportunity = capture.opportunity_id("constitutional-test", "public-meter", pin("historical-meter"))
    def terms(stage, sponsor, worker, reward, dependencies):
        revision = capture.revision_id(opportunity, None, pin(stage))
        return {"schema": capture.AGREEMENT, "route": capture.ROUTE,
                "chain_id": initial.chain_id, "source": STOCK,
                "opportunity": opportunity, "revision": revision,
                "reward_class": "FC-D" if stage == "meter" else "FC-S",
                "milestone": stage, "sponsor": sponsor, "worker": worker,
                "reviewer": "reviewer", "arbiter": "arbiter",
                "amount": reward, "expires": 100,
                "policy": capture.policy_id(policy_doc), "rights": capture.rights_id(rights),
                "dependencies": sorted(dependencies)}

    def evidence(stage, agreement, previous=None):
        date, data = raw_day(stage)
        output = productive_meter.measure(data, date)
        quarters, _ = conventional(data)
        require(output["quarters_watt_minutes"] == quarters
                and output["daily_watt_minutes"] == sum(quarters), "independent comparator disagreed")
        document = {"schema": capture.EVIDENCE, "agreement": capture.agreement_id(agreement),
            "artifact": pin(instrument), "inputs": pin(sha256(data).hexdigest()),
            "outputs": pin(output), "measurements": pin({"quarters": quarters, "minutes": 1440}),
            "costs": pin({"native_fee": "certified receipt", "external_complete_cost": "not measured"}),
            "adverse": pin("incomplete input is rejected by the stock meter"),
            "attribution": pin("pinned public historical meter input"),
            "availability": pin({"stock_source": STOCK, "retained_instrument": instrument}),
            "retention": None if previous is None else pin({"instrument": instrument, "predecessor": previous})}
        return document, output["daily_watt_minutes"]

    def refuse(call, label):
        before = fixture.ledger.state_commitment()
        try:
            call()
        except ValueError:
            require(fixture.ledger.state_commitment() == before, "refusal changed certified state")
            return
        raise RuntimeError("missing refusal: " + label)

    def command(agreement, phase, **kw):
        proposed = capture.prepare(fixture.ledger, agreement, phase, **kw)
        return include("compute", proposed["actor"], proposed["payload"])

    def verdict(agreement, doc, salt, signer, approve):
        return {"schema": capture.VERDICT, "agreement": capture.agreement_id(agreement),
                "evidence": capture.evidence_id(agreement, doc, salt), "policy": agreement["policy"],
                "reviewer": signer, "approve": approve,
                "review": pin({"signer": signer, "approve": approve, "criterion": policy_doc["criterion"]})}

    first = terms("meter", "frontier-reserve", "worker", 25, [])
    first_doc, first_total = evidence("meter", first)
    first_salt = capture.new_salt()
    approved_later = verdict(first, first_doc, first_salt, "arbiter", True)
    denied = verdict(first, first_doc, first_salt, "reviewer", False)
    challenge = pin("independent comparator retest in disposable fixture")
    first_refs = {}
    first_refs["commission"] = command(first, "commission")
    first_refs["submit"] = command(first, "submit", evidence=first_doc, salt=first_salt)
    first_refs["earlier_review"] = command(first, "review", evidence=first_doc, salt=first_salt, verdict=denied)
    refuse(lambda: command(first, "accept", evidence=first_doc, salt=first_salt, verdict=denied),
           "negative verdict")
    first_refs["dispute"] = command(first, "dispute", challenge=challenge)
    first_refs["review"] = command(first, "review", evidence=first_doc, salt=first_salt,
                                    verdict=approved_later)
    first_refs["accept"] = command(first, "accept", evidence=first_doc, salt=first_salt,
                                    verdict=approved_later)
    parent = capture.agreement_id(first)
    second = terms("peak", "worker", "successor-worker", 10, [parent, pin(instrument)])
    # No additional funding is supplied: the successor cannot be commissioned before settlement.
    require(fixture.ledger.state["accounts"]["worker"]["balance"] == 3,
            "unexpected worker balance before earned settlement")
    refuse(lambda: command(second, "commission"), "successor before settlement")
    first_refs["settle"] = command(first, "settle", actor="worker")
    require(fixture.ledger.state["accounts"]["worker"]["balance"] == 25, "earned TEST balance")
    second_doc, second_total = evidence("peak", second, parent)
    require(first_doc["inputs"] != second_doc["inputs"] and first_total != second_total,
            "second public input not distinct")
    second_salt = capture.new_salt()
    second_verdict = verdict(second, second_doc, second_salt, "reviewer", True)
    second_refs = {"commission": command(second, "commission")}
    for phase, detail in (("submit", {"evidence": second_doc, "salt": second_salt}),
                          ("review", {"evidence": second_doc, "salt": second_salt, "verdict": second_verdict}),
                          ("accept", {"evidence": second_doc, "salt": second_salt, "verdict": second_verdict}),
                          ("settle", {"actor": "successor-worker"})):
        second_refs[phase] = command(second, phase, **detail)
    refuse(lambda: command(second, "settle", actor="successor-worker"), "duplicate settlement")
    refuse(lambda: command(second, "commission"), "duplicate entitlement")
    require(fixture.ledger.state["accounts"]["worker"]["balance"] == 9,
            "first earnings did not fund second principal and fees")
    require(fixture.ledger.state["accounts"]["successor-worker"]["balance"] == 10,
            "successor paid incorrectly")
    head = state_head(fixture.ledger)
    with closing(NativeHistory(genesis, initial.chain_id, lambda h: fixture.seals[h-1],
                               backend=Keyless())) as observer:
        observer.advance(head["height"], head["block_id"])
        require(state_head(observer.ledger) == head, "independent replay mismatch")
        require(sdk.native_supply(observer.ledger)["total"] == supply, "replayed supply differs")
        for agreement, doc, salt, decision, refs, dispute, reward in (
            (first, first_doc, first_salt, approved_later, first_refs, challenge, 25),
            (second, second_doc, second_salt, second_verdict, second_refs, None, 10),
        ):
            certificate = capture.certificate(observer, agreement, doc, salt, decision, refs,
                                              challenge=dispute)
            result = capture.verify(observer, head, STOCK, certificate, policy=policy_doc, rights=rights)
            require(result["accounting"]["paid"] == reward and result["accounting"]["reserved"] == 0,
                    "certified TEST entitlement accounting")
            altered = dict(certificate)
            altered["evidence"] = {**doc, "outputs": pin("incorrect result")}
            refuse(lambda: capture.verify(observer, head, STOCK, altered, policy=policy_doc, rights=rights),
                   "changed evidence")
        require(evidence("meter", first)[0] == first_doc and evidence("peak", second, parent)[0] == second_doc,
                "cold computation evidence differs")
    return {"schema": "sovereign.constitutional-testnet.productive-fixture.v1",
            "source_revision": STOCK, "scope": "disposable native TEST, public historical data, synthetic separately keyed roles",
            "native_finality": "3-of-4", "native_height": head["height"], "conserved_supply_atoms": supply,
            "actual_meter_inputs": 2, "independent_sql_comparisons": 2,
            "verified_native_job_settlements": 2, "first_award_atoms": 25, "successor_award_atoms": 10,
            "successor_funded_from_prior_test_award": True, "negative_or_invalid_attempts_refused": 6,
            "retained_instrument_source_digest": instrument, "historical_daily_watt_minutes": [first_total, second_total],
            "external_customers": 0, "external_revenue": 0, "realized_profit": None,
            "independent_custodians": False, "constitutional_authority": "HOLD",
            "financial_activation": False, "public_deployment": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    with TemporaryDirectory(prefix="constitutional-productive-") as tmp:
        root = Path(tmp)
        stock = root / "stock"
        stock.mkdir()
        archive = root / "stock.tar"
        with archive.open("wb") as stream:
            subprocess.run(["git", "-C", str(args.repo.resolve()), "archive", STOCK,
                            "cryptogenesis", "qualification", "sovereign_compute"], stdout=stream, check=True)
        with tarfile.open(archive) as bundle:
            bundle.extractall(stock, filter="data")
        result = exercise(stock)
        with archive.open("rb") as stream:
            result["stock_archive_sha256"] = file_digest(stream, "sha256").hexdigest()
        print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
