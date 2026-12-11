"""Verify real dual-family native blocks, including a governed committee handoff."""

from copy import deepcopy
from hashlib import sha256
from time import monotonic_ns, process_time_ns
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis import codec, ledger, native_federation as federation, wallet
from cryptogenesis import native_committee_handoff as election
from cryptogenesis import validator_registry_governance as registry_governance
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from cryptogenesis.validator_registry import committee_ordinals, member_commitment
from qualification import committee_rotation_campaign as campaign
from qualification.unified_rules import StandardNativeLedger


class FixtureTransport:
    def __init__(self, label):
        self.endpoints = {
            name: SimpleNamespace(pin=sha256(f"{label}/{name}".encode()).hexdigest()) for name in campaign.SEATS
        }

    def topology_sha256(self, chain_id, members):
        return sha256(codec.canonical([chain_id, sorted(members)])).hexdigest()


class RotatingFederationHistoryTests(TestCase):
    def test_join_rotate_retire_and_resolve_a_historical_payment(self):
        fixtures = [campaign.fixture(ledger.OpenSSLCrypto(), FixtureTransport(slot)) for slot in range(2)]
        raw_geneses = [fixture[0] for fixture in fixtures]
        for genesis in raw_geneses:
            genesis["accounts"]["alice"]["balance"] = 500
        registry, geneses = federation.partition(raw_geneses, rotating=True)
        chains = [StandardNativeLedger(genesis) for genesis in geneses]
        history = RotatingFederationHistory(chains[0], receipt_budget=8)
        history.bind(chains[1])
        for genesis in geneses:
            history.add_source(genesis)
        events = []

        def sign_block(slot, intent, roles=None):
            chain = chains[slot]
            body = chain.prepare_block([intent])
            if roles is None:
                roles = sorted(chain.state["validators"])[:chain.quorum]
            keys = fixtures[slot][1]
            return {"body": body, "certificate": {
                name: wallet.sign_message(chain.crypto, keys[name], chain.finality_message(body)) for name in roles
            }}

        def commit(slot, intent, *, share=True):
            block = sign_block(slot, intent)
            chains[slot].commit(block)
            events.append((slot, block))
            if share:
                history.append(slot, block)
            return block

        def governance(slot, change, members=None, *, share=True):
            chain = chains[slot]
            _, keys, _, evidence, _, _ = fixtures[slot]
            if members is None:
                members = sorted(chain.state["validators"])
            item = campaign.envelope(chain, change, members, evidence, keys, FixtureTransport(slot))
            return commit(slot, item, share=share)

        def payment(slot, kind, payload):
            chain = chains[slot]
            body = chain.transaction(kind, "alice", payload)
            return ledger.envelope(body, wallet.sign_message(
                chain.crypto, fixtures[slot][1]["alice"], ledger.tx_message(body)))

        registries = []
        for slot, fixture in enumerate(fixtures):
            _, _, policies, evidence, records, eligible = fixture
            for role in campaign.SEATS[4:6 + slot]:
                governance(slot, {"kind": registry_governance.REGISTER, "role": role,
                                  "prior_registry": eligible.summary, "proof": eligible.prove_role(role),
                                  "signing_policy": policies[role], "operator": records[role]["operator"],
                                  "operator_evidence": evidence[role], "payee": campaign.PAYEES[role]})
                eligible = eligible.add(records[role])
            registries.append(eligible)
        self.assertEqual([r.summary["count"] for r in registries], [6, 7])
        original = payment(0, "domain_reserve", federation.reservation_payload(
            [{"to": 1, "recipient": "alice", "amount": 17}]))
        reserved = commit(0, original, share=False)
        reserve_ref = federation.receipt(chains[0], reserved)
        entitlement = federation.entitlement(original["body"], 0)
        claim = {"entitlement": entitlement, "output": 0, "receipt": reserve_ref}
        with self.assertRaisesRegex(ledger.LedgerError, "awaits its verified source checkpoint"):
            chains[1].prepare_block([payment(1, "domain_claim", claim)])
        # A partitioned receiver still certifies an unrelated local payment.
        commit(1, payment(1, "transfer", {"to": "bob", "amount": 1}))
        before = len(events)
        governance(0, {"kind": election.COMMIT, "selection_epoch": 1, "seed": "17" * 32,
                       "committee_size": 5, "sizing_evidence": codec.digest("TEST-size-evidence", 5)}, share=False)
        source = chains[0]
        seed = source.state[election.FIELD]["pending_entropy"]
        ranks = committee_ordinals(registries[0].summary, 5, chain_id=source.chain_id, parent=seed["parent"],
                                   policy=seed["policy"], epoch=1, seed=seed["seed"])
        proofs = [registries[0].prove(rank) for rank in ranks]
        members = {p["member"]["role"]: {"policy": fixtures[0][2][p["member"]["role"]],
                                        "payee": campaign.PAYEES[p["member"]["role"]]} for p in proofs}
        governance(0, {"kind": election.ROTATE, "selection_epoch": 1, "proofs": proofs, "members": members},
                   members, share=False)
        retired = next(role for role in campaign.SEATS[:6] if role not in members)
        governance(0, {"kind": registry_governance.EXIT, "role": retired, "prior_registry": registries[0].summary,
                       "proof": registries[0].prove_role(retired),
                       "signing_policy": fixtures[0][2][retired]}, share=False)
        self.assertEqual(source.state[election.FIELD]["registry"]["count"], 5)
        self.assertEqual(source.state[election.FIELD]["selection_epoch"], 1)
        self.assertEqual(source.validator_count, 5)

        short_quorum = deepcopy(reserved)
        short_quorum["certificate"].pop(next(iter(short_quorum["certificate"])))
        with self.assertRaises(ledger.LedgerError):
            history.append(0, short_quorum)
        wrong_committee = deepcopy(reserved)
        wrong_committee["certificate"].pop(next(iter(wrong_committee["certificate"])))
        wrong_committee["certificate"]["seat-6"] = wallet.sign_message(
            source.crypto, fixtures[0][1]["seat-6"], ledger.block_message(reserved["body"]))
        with self.assertRaises(ledger.LedgerError):
            history.append(0, wrong_committee)
        wrong_epoch = deepcopy(reserved)
        wrong_epoch["body"]["epoch"] += 1
        with self.assertRaisesRegex(ledger.LedgerError, "stale block epoch"):
            history.append(0, wrong_epoch)
        single_family = deepcopy(reserved)
        next(iter(single_family["certificate"].values())).pop(ledger.PQ_ONLY_ALGORITHMS[0])
        with self.assertRaisesRegex(ledger.LedgerError, "both signing families"):
            history.append(0, single_family)

        catchup_wall_started = monotonic_ns()
        catchup_started = process_time_ns()
        history.append(0, reserved)
        for slot, block in events[before:]:
            history.append(slot, block)
        catchup_ms = (process_time_ns() - catchup_started) / 1_000_000
        catchup_wall_ms = (monotonic_ns() - catchup_wall_started) / 1_000_000
        for field, value in [("source", 1), ("epoch", reserve_ref["epoch"] + 1),
                             ("chain_id", chains[1].chain_id), ("action", "wrong")]:
            with self.subTest(field=field), self.assertRaises(ledger.LedgerError):
                altered = {**claim, "receipt": {**reserve_ref, field: value}}
                chains[1].prepare_block([payment(1, "domain_claim", altered)])
        lookup_started = process_time_ns()
        self.assertEqual(history.resolve(chains[1], reserve_ref, "domain_reserve"), (0, original["body"]))
        lookup_us = (process_time_ns() - lookup_started) / 1_000
        claim_started = process_time_ns()
        accepted = commit(1, payment(1, "domain_claim", claim))
        claim_ms = (process_time_ns() - claim_started) / 1_000_000
        with self.assertRaisesRegex(ledger.LedgerError, "already has a certified decision"):
            chains[1].prepare_block([payment(1, "domain_claim", claim)])
        commit(0, payment(0, "domain_settle", {"entitlement": entitlement,
                                               "receipt": federation.receipt(chains[1], accepted)}))
        balance = federation.reconcile(chains, registry)
        self.assertEqual((balance["supply"], balance["spendable"], balance["in_transit"]), (1000, 1000, 0))
        self.assertEqual(balance["entitlements"]["settled"], 1)

        replay = RotatingFederationHistory(StandardNativeLedger(geneses[0]), receipt_budget=8)
        for genesis in geneses:
            replay.add_source(genesis)
        terminal = {}
        for slot, block in events:
            terminal[slot] = replay.append(slot, block)
        self.assertEqual([terminal[slot]["checkpoint"] for slot in range(2)], [c.tip for c in chains])
        print(codec.canonical({"rotating_TEST_fixture": "keyless, in-process native block verification",
                               "receipt_bytes": len(codec.canonical(reserve_ref)),
                               "source_catchup_cpu_ms": round(catchup_ms, 3),
                               "source_catchup_wall_ms": round(catchup_wall_ms, 3),
                               "receipt_lookup_cpu_us": round(lookup_us, 3),
                               "claim_and_index_cpu_ms": round(claim_ms, 3),
                               "pool_sizes_before_retirement": [6, 7], "settled": 1}).decode("ascii"))
