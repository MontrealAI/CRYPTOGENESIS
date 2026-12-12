"""Signed offline TEST controls using ephemeral keys and no sockets or peer processes."""

import atexit
from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


sys.path.insert(0, str(Path(__file__).resolve().parent))
if __name__ == "__main__":
    from contract import pilot, sovereign

    wheel, provider = map(Path, sys.argv[1:])
    if (not sys.flags.isolated or sha256(wheel.read_bytes()).hexdigest() != sovereign.WHEEL
            or sha256(provider.read_bytes()).hexdigest() != pilot.PROVIDER):
        raise ValueError("isolated interpreter and pinned U2 wheel and OpenSSL provider required")
    runtime = TemporaryDirectory()
    atexit.register(runtime.cleanup)
    with ZipFile(wheel) as archive:
        archive.extractall(runtime.name)
    sys.path.insert(0, runtime.name)
    os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(provider.resolve())
elif find_spec("cryptogenesis") is None or "CRYPTOGENESIS_BUNDLED_LIBCRYPTO" not in os.environ:
    raise unittest.SkipTest("run test_cross_pool.py under -I with the pinned wheel and provider")

from cryptogenesis import codec, ledger, native_federation as fed, wallet
from cryptogenesis import native_committee_handoff as election
from cryptogenesis import validator_registry_governance as members
from cryptogenesis.peer_tls import Endpoint
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from cryptogenesis.validator_registry import committee_ordinals, member_commitment
from qualification import committee_rotation_campaign as campaign, proof_components as parts
from qualification.committee_test_transport import CommitteeTestTransport
from qualification.component_consensus import ComponentCrypto
from qualification.consensus_scale_ramp import checkpoint
from qualification.distributed_peer import leader, signed_message
from qualification.unified_network import SUSTAINED_SEAL_FORMAT, verify_certified
from qualification.unified_rules import Routes, StandardNativeLedger

from cross_pool import replay


def seal(chain, keys, item):
    """Sign one real dual-family round using only the certified parent committee."""
    body = chain.prepare_block([item])
    routes = Routes(chain, [body], prepared_timeouts=True)
    proposal = ledger.block_id(body)
    active = sorted(chain._state["validators"])
    quorum = active[:chain.quorum]

    def packet(role, kind):
        value = dict(validator=role, round=0, proposal=proposal, kind=kind)
        if kind == "proposal":
            value["prior"] = -1
        value["signatures"] = routes.sign_packet(keys[role], value, signed_message(routes, value))
        return value

    def phase(kind):
        return dict(round=0, proposal=proposal, phase=kind,
                    signatures={r: packet(r, kind)["signatures"] for r in quorum})

    votes = {r: wallet.sign_message(chain.crypto, keys[r], chain.finality_message(body)) for r in quorum}
    return dict(format=SUSTAINED_SEAL_FORMAT, anchor=routes.anchor, candidates=[body], lock_observations=[],
                proposal=packet(leader(active, 0, body["height"]), "proposal"), prevotes=phase("prevote"),
                precommits=phase("precommit"), prior_prevotes=None, timeouts=[],
                native_block=dict(body=body, certificate=votes))


def signed_archives(root, library):
    crypto = ComponentCrypto(library)
    archives = [root / "origin", root / "receiver"]
    founders = ledger.VALIDATORS
    groups, transports = [], []
    for slot in range(len(archives)):
        size = 2 * founders + 1 if slot == 0 else founders
        roles = [f"p{slot}-s{i}" for i in range(size)]
        endpoints = {r: Endpoint("127.0.0.1", 8800 + i, r, sha256(r.encode()).hexdigest())
                     for i, r in enumerate(roles)}
        transport = CommitteeTestTransport(endpoints, [e.pin for e in endpoints.values()])
        transports.append(transport)
        groups.append(campaign.fixture(crypto, transport, roles[:founders], committee_size=founders + 1,
                                       eligibility_rules=election.COVERAGE_RULE))
    registry, bound = fed.partition([g[0] for g in groups], rotating=True)
    chains = [StandardNativeLedger(g, crypto) for g in bound]
    history = RotatingFederationHistory(chains[0], receipt_budget=3)
    for archive, chain in zip(archives, chains, strict=True):
        history.bind(chain)
        history.add_source(chain.genesis)
        wallet.write_json(archive / "genesis.json", chain.genesis)
    order = []

    def certify(slot, item):
        parent = chains[slot]
        transports[slot].check_intent(parent, item)
        record = seal(parent, groups[slot][1], item)
        advanced = verify_certified(parent, record)
        block = record["native_block"]
        history.append(slot, block)
        path = archives[slot] / "seals" / f"{advanced.height:08}"
        parts.publish(path, parts.prepare(dict(source="peer-sync", seal=record), "seal", parts.anchor(parent)))
        order.append((slot, sha256((path / "manifest.json").read_bytes()).hexdigest()))
        chains[slot] = advanced
        return block

    def transaction(slot, kind, payload):
        body = chains[slot].transaction(kind, "alice", payload)
        item = ledger.envelope(body, wallet.sign_message(crypto, groups[slot][1]["alice"], ledger.tx_message(body)))
        return certify(slot, item)

    def cut():
        return dict(archives=archives, registry=registry, checkpoints=[checkpoint(c) for c in chains],
                    manifest_order=order.copy(), receipt_budget=3, library=library)

    _, keys, policies, evidence, records, population = groups[0]

    def govern(change, selected=None, replacement=None):
        role_keys = keys if replacement is None else {**keys, change["role"]: replacement}
        item = campaign.envelope(chains[0], change, selected or chains[0]._state["validators"],
                                 evidence, role_keys, transports[0],
                                 prior_keys=keys[change["role"]] if replacement else None)
        certify(0, item)

    for role in sorted(set(records) - set(chains[0]._state["validators"])):
        govern(dict(kind=members.REGISTER, role=role, prior_registry=population.summary,
                    proof=population.prove_role(role), signing_policy=policies[role],
                    operator=records[role]["operator"], operator_evidence=evidence[role], payee=campaign.payee(role)))
        population = population.add(records[role])
    for epoch, size in enumerate((founders + 1, founders), 1):
        if epoch == 2:
            outputs = [dict(to=1, recipient="alice", amount=value) for value in (17, 3, 5)]
            reserve = transaction(0, "domain_reserve", fed.reservation_payload(outputs))
            reference = fed.receipt(chains[0], reserve)
            ids = [fed.entitlement(reserve["body"]["transactions"][0]["body"], i) for i in range(len(outputs))]
        govern(dict(kind=election.COMMIT, selection_epoch=epoch, committee_size=size,
                    seed=sha256(str(epoch).encode()).hexdigest(), sizing_evidence=codec.digest("TEST-size", size)))
        seed = chains[0]._state[election.FIELD]["pending_entropy"]
        ranks = committee_ordinals(population.summary, size, chain_id=chains[0].chain_id,
                                   parent=seed["parent"], policy=seed["policy"], epoch=epoch, seed=seed["seed"],
                                   excluded=election.exclusions(chains[0], chains[0]._state, epoch))
        proofs = [population.prove(rank) for rank in ranks]
        choice = {p["member"]["role"] for p in proofs}
        govern(dict(kind=election.ROTATE, selection_epoch=epoch, proofs=proofs,
                    members={r: dict(policy=policies[r], payee=campaign.payee(r)) for r in choice}), choice)

    retired = min(reserve["certificate"])
    govern(dict(kind=members.EXIT, role=retired, prior_registry=population.summary,
                proof=population.prove_role(retired), signing_policy=policies[retired]))
    population = population.retire(retired, member_commitment(records[retired]))
    role = min(choice)
    replacement = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
    govern(dict(kind=members.ROTATE_TEST_KEYS, role=role, prior_registry=population.summary,
                proof=population.prove_role(role), signing_policy=ledger.make_policy(replacement.values(), version=2)),
           replacement=replacement)
    previous, keys[role] = keys[role], replacement
    for patch in (dict(validators=bound[0]["validators"]), dict(epoch=reference["epoch"] + 1),
                  dict(action=reference["checkpoint"])):
        try:
            history.resolve(chains[1], {**reference, **patch}, "domain_reserve")
        except ledger.LedgerError:
            continue
        raise AssertionError("substituted historical receipt accepted")
    decisions = []
    for index, kind in enumerate(("domain_claim", "domain_cancel")):
        block = transaction(1, kind, dict(entitlement=ids[index], output=index, receipt=reference))
        decisions.append(fed.receipt(chains[1], block))
    pending = cut()
    first = transaction(0, "domain_settle", dict(entitlement=ids[0], receipt=decisions[0]))
    stale = wallet.sign_message(crypto, previous, chains[0].finality_message(first["body"]))
    transaction(0, "domain_refund", dict(entitlement=ids[1], receipt=decisions[1]))
    return pending, cut(), (role, stale)


class CrossPool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        provider = os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]
        cls.pending, cls.closed, cls.stale = signed_archives(Path(tmp.name), provider)

    @patch.object(ComponentCrypto, "generate", side_effect=AssertionError("replay generated keys"))
    @patch.object(ComponentCrypto, "sign", side_effect=AssertionError("replay attempted signing"))
    def test_cold_cut_across_handoffs(self, sign, generate):
        before = replay(**self.pending)
        self.assertEqual(before["totals"]["entitlements"],
                         dict(pending=1, claimed=1, cancelled=1, refunded=0, settled=0))
        self.assertEqual(before["totals"]["in_transit"], 8)
        self.assertEqual(before["totals"]["spendable"], 1992)
        self.assertEqual(before["totals"]["application_escrow"], 0)
        self.assertEqual({p["decision"]: p["amount"] for p in before["unresolved"]},
                         dict(claimed=17, cancelled=3, pending=5))
        changes = before["changes"]
        self.assertEqual([c["kind"] for c in changes], [members.REGISTER] * 5 + [
            election.COMMIT, election.ROTATE, election.COMMIT, election.ROTATE, members.EXIT, members.ROTATE_TEST_KEYS])
        cutover = changes[-3]
        self.assertTrue(set(cutover["before"]["committee"]).isdisjoint(cutover["after"]["committee"]))
        self.assertEqual(cutover["after"]["eligible"]["count"], 9)
        self.assertEqual(changes[-1]["after"]["eligible"]["count"], 8)
        self.assertEqual([c["after"]["quorum"] for c in changes if c["kind"] == election.ROTATE], [4, 3])
        self.assertNotEqual(changes[-1]["before"]["roster"], changes[-1]["after"]["roster"])
        after = replay(**self.closed)
        self.assertEqual(after["totals"]["entitlements"],
                         dict(pending=1, claimed=0, cancelled=0, refunded=1, settled=1))
        self.assertEqual(after["totals"]["in_transit"], 5)
        self.assertEqual(after["totals"]["spendable"], 1995)
        self.assertEqual(len(after["unresolved"]), 1)
        sign.assert_not_called()
        generate.assert_not_called()

    def test_independent_pins_and_gaps(self):
        order = self.pending["manifest_order"]
        for patch in (dict(registry={**self.pending["registry"], "root": self.pending["checkpoints"][0]["tip"]}),
                      dict(manifest_order=order[:-1]), dict(manifest_order=order[-2:] + order[:-2]),
                      dict(manifest_order=[(0, "a"*64)] + order[1:]), dict(receipt_budget=2),
                      dict(checkpoints=self.pending["checkpoints"][::-1]), dict(archives=self.pending["archives"][:1])):
            with self.subTest(fields=list(patch)), self.assertRaises(ValueError):
                replay(**{**self.pending, **patch})

    def test_revoked_voter_or_missing_quorum_even_with_recomputed_pins(self):
        # Repack the first post-rotation source certificate with new page and
        # manifest hashes. Each case must fail at the native authorization check.
        directory = self.closed["archives"][0] / "seals" / f"{self.pending['checkpoints'][0]['height'] + 1:08}"
        anchor = codec.loads((directory / "manifest.json").read_bytes())["anchor"]
        original = parts.load(directory, "seal", anchor)
        role, stale = self.stale
        for case, error in (("old keys", "invalid cryptographic signature"),
                            ("quorum", "distinct validator approvals"),
                            ("one family", "insufficient distinct active signature families")):
            with self.subTest(case=case):
                record = deepcopy(original)
                certificate = record["seal"]["native_block"]["certificate"]
                if case == "old keys":
                    certificate[role] = stale
                elif case == "quorum":
                    del certificate[role]
                else:
                    certificate[role].popitem()
                saved = directory.rename(directory.with_name("saved"))
                try:
                    parts.publish(directory, parts.prepare(record, "seal", anchor))
                    pins = self.closed["manifest_order"].copy()
                    pins[-2] = (0, sha256((directory / "manifest.json").read_bytes()).hexdigest())
                    with self.assertRaisesRegex(ValueError, error):
                        replay(**{**self.closed, "manifest_order": pins})
                finally:
                    if directory.exists():
                        directory.rename(directory.with_name(case))
                    saved.rename(directory)

    def test_cold_reader_requires_every_referenced_page(self):
        folder = self.pending["archives"][0] / "seals" / "00000001" / "parts"
        page = next(folder.glob("*.bin"))
        saved = page.rename(page.with_suffix(".saved"))
        try:
            with self.assertRaises(FileNotFoundError):
                replay(**self.pending)
        finally:
            saved.rename(page)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
