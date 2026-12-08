"""Continue a native TEST federation transfer across certified coordinator succession."""

from contextlib import ExitStack, closing
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import monotonic, time
import unittest

from cryptogenesis import ledger, native_federation as federation, wallet
from cryptogenesis.codec import digest
from qualification import native_federation_campaign as campaign, operational_control as protocol
from qualification import operational_store as store, operational_tasks as tasks
from qualification.consensus_scale_ramp import checkpoint
from qualification.remote_component_consensus import RemoteComponentNetwork
from qualification.unified_rules import StandardNativeLedger
from tests.test_operational_tasks import config_for


class FederatedContinuity(unittest.TestCase):
    def test_outstanding_entitlement_survives_coordinator_replacement_and_peer_restart(self):
        libcrypto = Path(os.getenv("SOVEREIGN_TEST_LIBCRYPTO", "/lib/x86_64-linux-gnu/libcrypto.so.3"))
        if not libcrypto.is_file():
            self.skipTest("provide SOVEREIGN_TEST_LIBCRYPTO for live component peers")
        fixtures = campaign.material(2, libcrypto)
        registry, geneses = federation.partition([fixture[-1] for fixture in fixtures])
        started = monotonic()
        with TemporaryDirectory() as temporary, ExitStack() as stack:
            root = Path(temporary)
            public = root / "federation"
            domains, cuts = [], {}
            for slot, (genesis, (crypto, seats, keys, _)) in enumerate(zip(geneses, fixtures, strict=True)):
                folder = public / f"domain-{slot:04d}"
                wallet.write_json(folder / "genesis.json", genesis)
                net = stack.enter_context(RemoteComponentNetwork(
                    root / str(slot), StandardNativeLedger(genesis, crypto), {role: keys[role] for role in seats},
                    memory_library=libcrypto, governed=True, coalesced_poll=True))
                domain = campaign.Domain(net, seats, keys, folder)
                domain.start()
                domains.append(domain)
            origin, receiver = domains

            def cut(name):
                chains = [domain.chain for domain in domains]
                amounts = federation.reconcile(chains, registry)
                self.assertEqual(sum(amounts[key] for key in ("spendable", "in_transit", "application_escrow")),
                                 campaign.SUPPLY)
                cuts[name] = {"checkpoints": [checkpoint(chain) for chain in chains], "conservation": amounts}
                return amounts

            cut("genesis")
            amount = campaign.FUNDING
            terms, = origin.reserve(({"to": 1, "recipient": campaign.SPONSOR, "amount": amount},))
            self.assertEqual(cut("reserved")["in_transit"], amount)
            task, keys = config_for(origin.chain.crypto, origin.chain, "incumbent", "successor")
            config = {"schema": protocol.CONFIG, "task": task.config, "domain": "origin-test", "lease_seconds": 60}
            pin = digest(protocol.CONFIG, config)
            control = protocol.Control(config, pin)
            journal = root / "control.sqlite"
            view = store.initialize(journal, control, pin)
            current = {role: keys[role] for role in sorted(task.coordinators)[:3]}
            incoming = {f"successor-{i}": wallet.new_keys(origin.chain.crypto, ledger.PQ_ONLY_ALGORITHMS)
                        for i in range(4)}
            for role, credential in (*current.items(), *incoming.items()):
                protocol.initialize_votes(root / f"{role}.db", control, role, credential)

            def approve(roles, request, purpose, proof, archive):
                signatures = {}
                for role, credential in list(roles.items())[:3]:
                    with closing(tasks.database(root / f"{role}.db", write=True)) as database:
                        signatures[role] = control.reserve_vote(database, view, request, proof, purpose, role,
                                                                credential, archive=archive)
                return signatures

            def append(request, roles, *, successor=None, proof=None, archive=None):
                entry = {"statement": request, "worker": proof or {},
                         "current": approve(roles, request, "current", proof or {}, archive),
                         "incoming": approve(successor, request, "incoming", {}, None) if successor else {}}
                with closing(tasks.database(journal, write=True)) as database:
                    advanced, written = store.commit(database, control, view.head, entry)
                self.assertTrue(written)
                return advanced

            view = append(control.schedule(view, int(time())), current)
            self.assertEqual(view.worker, "incumbent")
            destination = receiver.network
            for role in receiver.seats[2:]:
                destination.stop(role, graceful=True)
            claim = receiver.intent("domain_claim", campaign.SPONSOR, terms)
            self.assertTrue(receiver.offer(claim)["accepted"])
            self.assertEqual(cut("destination_pending")["in_transit"], amount)

            policies = {role: {algorithm: key.public_key for algorithm, key in credential.items()}
                        for role, credential in incoming.items()}
            now = int(time())
            transition = control.proposal(view, "rotate", {"coordinators": policies, "workers": ["successor"],
                                          "catalog": {}, "valid_until": now + 600}, now)
            view = append(transition, current, successor=incoming)
            self.assertIsNone(view.lease)
            self.assertEqual(view.epoch, 1)
            self.assertEqual(cut("after_control_transition")["in_transit"], amount)
            destination.start(receiver.seats[2:])
            claim_block = receiver.seal(claim)
            self.assertEqual(cut("claimed")["in_transit"], 0)
            origin.execute("domain_settle", campaign.SPONSOR, {"entitlement": terms["entitlement"],
                           "receipt": federation.receipt(receiver.chain, claim_block)})
            terminal = cut("terminal")
            self.assertEqual(terminal["entitlements"]["settled"], 1)
            self.assertEqual(terminal["spendable"], campaign.SUPPLY)

            view = append(control.schedule(view, int(time())), incoming)
            self.assertEqual(view.worker, "successor")
            with self.assertRaisesRegex(ledger.LedgerError, "archive genesis differs"):
                control.verify_archive(view, receiver.public)
            result = control.verify_archive(view, origin.public)["result"]
            done = control.proposal(view, "complete", {"lease": view.lease, "result": result}, int(time()))
            proof = control.prove_worker(view, done, "successor", keys["successor"], int(time()), archive=origin.public)
            view = append(done, incoming, proof=proof, archive=origin.public)
            self.assertEqual(view.result, result)
            anchor = {"registry": registry, "cuts": cuts}
            wallet.write_json(public / "public-pins.json", anchor)
            public_pin = digest("test-federation-checkpoints-v1", anchor)
            replay = campaign.replay(public, libcrypto, public_pin)
            self.assertEqual(replay["cuts"]["terminal"], terminal)
            with closing(tasks.database(journal)) as database:
                archive = store.export(database, control, view.head, root / "control-archive")

            if folder := os.getenv("SOVEREIGN_FEDERATED_CONTINUITY_EVIDENCE"):
                out = Path(folder)
                out.mkdir(mode=0o700)
                shutil.copytree(public, out / "federation")
                shutil.copytree(root / "control-archive", out / "control-archive")
                wallet.write_json(out / "receipt.json", {
                    "schema": "sovereign.operational-federation-test.v1", "operator_administrations": 1,
                    "control_pin": pin, "control_head": archive["head"], "coordinator_generation": view.epoch,
                    "native_role_processes": 8, "native_domains": 2, "replay": replay,
                    "local_wall_ms": round(1000 * (monotonic() - started)),
                })
